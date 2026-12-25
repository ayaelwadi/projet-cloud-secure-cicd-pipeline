# 3. Architecture

This document describes the components of the pipeline, the path a commit follows to production and the reasoning behind each technical choice. It ends with how to rebuild the environment and the planned improvements.

## 3.1 Overview

The pipeline relies on four building blocks, each with a clear role.

- `Developer workstation.` [`pre-commit`](../.pre-commit-config.yaml) hooks run Gitleaks, Ruff and Hadolint before each commit, and commits are signed with an SSH key.
- `GitHub.` The public repository is protected by rulesets, `CODEOWNERS` and push protection. Check and build jobs run on ephemeral hosted runners. Their SARIF results feed the Security tab, and images, with their signatures and attestations, are published to GHCR.
- `Public Sigstore.` Fulcio issues the signing certificate from the workflow's OIDC token, and Rekor keeps a public record of every signature.
- `Lab VM.` A Kali Linux 2026.2 VM (VMware Workstation, 2 vCPU, 4 GB of RAM, `192.168.17.136`) hosts the self-hosted runner, running as the `gh-runner` user with the `ci-deployer` service account, the OWASP ZAP container, a k3d cluster with Kyverno, Argo CD and the `staging` and `production` namespaces, and DefectDojo on demand.

The flow is as follows. A commit pushed to GitHub goes through the static checks, then the image is built, signed through OIDC with Fulcio and recorded in Rekor. On `main`, the VM runner deploys the image to staging with Helm, then ZAP attacks it. If the quality gate is green and production is approved, the CI pushes a commit to `env/production`. Argo CD pulls that commit and updates production. Each time a pod is created, Kyverno verifies the image's signature and SBOM attestation on GHCR.

## 3.2 Delivery flow

| Stage | Trigger | Where | Blocks when |
|---|---|---|---|
| pre-commit | `git commit` | Workstation | a secret, a lint or Dockerfile error |
| Secrets, Gitleaks | Pull request and push | Hosted | a secret, anywhere in the history |
| Lint and tests | Pull request and push | Hosted | Ruff, a failing test, coverage below 85% |
| SAST, Semgrep | Pull request and push | Hosted | an `ERROR` severity finding |
| SCA, Trivy fs | Pull request and push | Hosted | a `CRITICAL` or `HIGH` CVE with a fix |
| IaC, Checkov, Hadolint, Trivy config | Pull request and push | Hosted | any unjustified failure |
| Image | Pull request and push | Hosted | a fixable `CRITICAL` or `HIGH` CVE in the image, a forbidden licence |
| Publishing, SBOM, signing | push to `main` | Hosted, with OIDC | does not block |
| Staging | push to `main` | VM runner | an invalid signature, a failed rollout with automatic rollback, a failed smoke test |
| DAST, ZAP | push to `main` | VM runner | a `FAIL` rule in [`rules.tsv`](../security/zap/rules.tsv) |
| Quality gate | always | Hosted | any failing control, with a block and a notification |
| Approval | `production` environment | GitHub | the reviewer rejects it |
| GitOps promotion | after approval | Hosted | does not block, it is a commit on `env/production` |
| Production | Argo CD | Cluster | a Kyverno rejection, an application that is not *Healthy* |

## 3.3 Technical choices

### Application and image

The application, TaskFlow, is a Kanban task board: tasks with a status (`todo`, `in_progress`, `done`), a priority and an optional due date, a REST API and a French web interface. It uses Flask, SQLAlchemy Core and PostgreSQL. This stack keeps a small attack surface and allows fully parameterised queries. Inputs are strictly validated, errors are returned as generic JSON and security headers are set on every response, including a `default-src 'none'` CSP and `X-Frame-Options`. The interface only inserts user content with `textContent`, never with `innerHTML`, which removes client-side XSS and allows a CSP without `unsafe-inline`. Secrets are read from mounted files, referenced by the `*_FILE` variables, and never from environment variables.

The [`Dockerfile`](../Dockerfile) is multi-stage. Its Alpine base, pinned by digest, had 0 `CRITICAL` or `HIGH` CVEs when it was chosen, against 56 for `python:3.12-slim`. A base digest does not stay clean: when this repository was set up, Trivy blocked the image on new fixable `HIGH` CVEs in busybox, krb5 and sqlite, so the digest was bumped and the runtime stage now runs `apk upgrade` before dropping `apk`. Dependencies are installed with `--require-hashes`, the image runs as the non-root user `10001`, `pip` and `apk` are removed from the final image, and a `HEALTHCHECK` is declared. Gunicorn runs with `--no-control-socket`: its runtime management socket is not needed and could not be created on the read-only root filesystem anyway.

### Pipeline

Default permissions are limited to `contents: read`, and each job explicitly asks for what it needs: `packages: write`, `id-token: write`, `security-events: write`, or `contents: write` for the promotion only. Actions are pinned by SHA, limited to an allow-list at repository level, and GitHub enforces SHA pinning. Gitleaks, Semgrep, Checkov and ZAP run in containers pinned by digest. Trivy runs twice: a SARIF pass that shows every severity and a blocking pass that applies the threshold. Finally, self-hosted jobs only run on a `push` to `main`, so a pull request, even from a fork, never runs on the VM.

### Kubernetes

k3d runs k3s inside Docker. The cluster is created in seconds and can be rebuilt at will. Its API only listens on `127.0.0.1`, its secrets are encrypted at rest with `--secrets-encryption`, and Traefik and metrics-server are disabled to save RAM.

[Terraform](../infra/terraform) manages the cluster baseline: namespaces with Pod Security `restricted` in enforce, audit and warn modes, quotas and LimitRanges, a default-deny NetworkPolicy, Kyverno, Argo CD and the CI's RBAC.

The [Helm chart](../deploy/helm/taskflow) is hardened: read-only root filesystem, `drop: [ALL]`, `seccompProfile: RuntimeDefault`, `automountServiceAccountToken: false`, declared resources and probes, NetworkPolicies between the application and the database. It only accepts an image by digest and fails otherwise. The database password is generated in the cluster on first install and then kept, thanks to `lookup` on the Helm side and `ignoreDifferences` on the Argo CD side.

The [Kyverno policies](../deploy/policies) are written in CEL.

- `verify-image-signature.` This ImageValidatingPolicy requires a keyless signature from the `devsecops.yml@refs/heads/main` identity and a CycloneDX SBOM attestation, both verified against Rekor.
- `pod-supply-chain-and-hardening.` This ValidatingPolicy requires a trusted registry, a digest, requests and limits, and a read-only root filesystem.
- `Autogen.` The rules also apply to Deployments, StatefulSets and ReplicaSets, so a rejection shows up as early as the `helm upgrade`.

### Staging pushed, production pulled

Staging is deployed by the CI, because DAST needs fast feedback. The runner uses a service account limited to the `staging` namespace for this.

The CI never touches production. It appends a commit to the `env/production` branch, protected as append-only, which holds the tested tree and the signed digest. Argo CD pulls that commit and reconciles it. The `taskflow` Argo CD project only allows this repository, this namespace and a closed list of resource kinds.

## 3.4 Environments

| | Staging | Production |
|---|---|---|
| Namespace | `staging` | `production` |
| Access | NodePort `30080` | NodePort `30081` |
| Deployment | Helm by the CI, with `--atomic` | Argo CD, with automatic sync, prune and self-heal |
| Application replicas | 1 | 2 |
| Quotas | 2 CPU and 1.5 Gi | 3 CPU and 2 Gi |
| Approval | none | one reviewer, in the GitHub environment |

## 3.5 Rebuilding the environment

```bash
k3d cluster create --config infra/k3d/cluster.yaml
cd infra/terraform
terraform init -backend-config="path=$HOME/.tfstate/devsecops.tfstate"
terraform apply
sudo bash infra/host/harden-docker.sh && sudo bash infra/host/tune-lab-vm.sh
sudo infra/runner/setup-runner.sh "$(gh api -X POST repos/ayaelwadi/projet-cloud-secure-cicd-pipeline/actions/runners/registration-token --jq .token)"
```

## 3.6 Future work

- `Managed cloud.` EKS or AKS, with OIDC federation between GitHub and the cloud for zero static keys, and a private registry.
- `Ephemeral runners.` Actions Runner Controller, with one pod per job instead of a persistent runner.
- `SLSA Build L3.` An isolated reusable workflow for build and signing, and provenance verification at admission.
- `Canary deployment.` Argo Rollouts, with automatic metric analysis.
- `Exposure and monitoring.` TLS with cert-manager, Ingress, WAF, then Prometheus, Grafana and alerting.
