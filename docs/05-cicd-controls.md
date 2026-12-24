# 5. Securing the pipeline: controls and evidence

This document maps each OWASP Top 10 CI/CD risk to the project's controls. Each control points to its evidence, which can be a file in the repository, a GitHub setting checked with `gh api`, or a command.

## 5.1 Mapping to the OWASP Top 10 CI/CD

| Risk | Applied controls | Evidence |
|---|---|---|
| CICD-SEC-1, insufficient flow control | The `main-protection` ruleset requires a pull request, seven up-to-date required checks, a linear history and signed commits (`required_signatures`). It forbids force-pushes and deletion, and requires resolved conversations. The `production` environment requires a reviewer and only accepts `main`. The `env/production` branch is append-only. | `gh api repos/ayaelwadi/projet-cloud-secure-cicd-pipeline/rulesets`, then `environments/production` |
| CICD-SEC-2, inadequate identity and access management | A single admin account for a solo project, a short-lived CI token, a limited `ci-deployer` service account and a restricted Argo CD project | [`ci-rbac.tf`](../infra/terraform/ci-rbac.tf), [`project.yaml`](../deploy/argocd/templates/project.yaml) |
| CICD-SEC-3, dependency chain abuse | Python dependencies pinned with hashes and `--require-hashes`, images pinned by digest, Dependabot with a 7-day cooldown, SCA with Trivy | [`requirements.txt`](../app/requirements.txt), [`Dockerfile`](../Dockerfile), [`dependabot.yml`](../.github/dependabot.yml) |
| CICD-SEC-4, poisoned pipeline execution | No `pull_request_target`, self-hosted jobs only on a `push` to `main`, mandatory approval of workflows from any external contributor, no untrusted event data interpolated into a `run:` step | [`devsecops.yml`](../.github/workflows/devsecops.yml), `actions/permissions/fork-pr-contributor-approval` |
| CICD-SEC-5, insufficient pipeline-based access controls | `contents: read` by default with per-job elevation, a repository-level `GITHUB_TOKEN` that is read-only and cannot approve pull requests, `persist-credentials: false` except for the promotion | The workflow, and `actions/permissions/workflow` |
| CICD-SEC-6, insufficient credential hygiene | No static secret: OIDC for Sigstore and a short-lived `GITHUB_TOKEN` for GHCR. Secret scanning and push protection, Gitleaks over the full history, application secrets generated in the cluster | `gh api repos/ayaelwadi/projet-cloud-secure-cicd-pipeline --jq .security_and_analysis` |
| CICD-SEC-7, insecure system configuration | Hardened runner (dedicated user without sudo, binary verified by SHA-256, workspace wiped on every job), k3s API bound to `127.0.0.1`, secrets encrypted at rest, Pod Security `restricted`, default-deny networking | [`setup-runner.sh`](../infra/runner/setup-runner.sh), [`cluster.yaml`](../infra/k3d/cluster.yaml), [`main.tf`](../infra/terraform/main.tf) |
| CICD-SEC-8, ungoverned usage of third-party services | Repository-level allow-list of actions with `allowed_actions: selected`, mandatory SHA pinning, tools in containers pinned by digest | `actions/permissions` and `actions/permissions/selected-actions` |
| CICD-SEC-9, improper artifact integrity validation | Attested CycloneDX SBOM, keyless Cosign signature recorded in Rekor, SLSA provenance, verification before staging with `cosign verify` then at admission with Kyverno, deployment by digest only | `image` job, [`deploy/policies/`](../deploy/policies) |
| CICD-SEC-10, insufficient logging and visibility | SARIF results in the Security tab, reports kept for 30 to 90 days, quality gate summary, GitHub deployment history, Git history of `env/production`, Rekor log, OpenSSF Scorecard | Security, Actions and Deployments tabs |

## 5.2 GitHub settings applied

These commands read each setting straight from the GitHub API:

```bash
R=ayaelwadi/projet-cloud-secure-cicd-pipeline
gh api repos/$R --jq '.security_and_analysis'
gh api repos/$R/actions/permissions
gh api repos/$R/actions/permissions/selected-actions
gh api repos/$R/actions/permissions/workflow
gh api repos/$R/actions/permissions/fork-pr-contributor-approval
gh api repos/$R/rulesets
gh api repos/$R/environments --jq '.environments[] | {name, protection_rules}'
```

| Setting | Value |
|---|---|
| Secret scanning and push protection | Enabled |
| Dependabot alerts and security updates | Enabled |
| Private vulnerability reporting | Enabled, see [`SECURITY.md`](../SECURITY.md) |
| Allowed actions | GitHub actions and an explicit allow-list, with mandatory SHA pinning |
| Default `GITHUB_TOKEN` permissions | Read-only, cannot approve a pull request |
| Workflows from external pull requests | Approval required for every external contributor |
| Merging | *Squash* only, branch deleted after merge |
| Signed commits | Required on `main`. Developer commits are signed with an SSH key registered as a signing key on the account, and merges are signed by GitHub. |

## 5.3 Self-hosted runner

| Measure | Detail |
|---|---|
| Triggers | Only the `deploy-staging`, `dast` and `verify-production` jobs use the `vm-k3d` label, and only on a `push` to `main`, so on code that is already reviewed and merged. |
| User | `gh-runner`, a system account with no password and no sudo, and the `nologin` shell. |
| Kubernetes | A kubeconfig dedicated to the `ci-deployer` service account, with the `edit` role in `staging` only, `get` and `patch` on the production Argo CD Application to refresh it, and no rights on `production`. Checked with `kubectl auth can-i`. |
| Integrity | The runner binary is verified against the SHA-256 checksum published by GitHub before installation. |
| Hygiene | The workspace is wiped at the start of every job, through `ACTIONS_RUNNER_HOOK_JOB_STARTED`. |
| Accepted risk | The `docker` group, needed for the ZAP container, is equivalent to root on the VM. Triggers limited to `main` reduce this risk, and ephemeral runners or rootless Docker would remove it. |

Here is the least-privilege check, exactly as it prints:

```text
can-i create deploy -n staging                             yes
can-i create deploy -n production                          no
can-i get secrets -n production                            no
can-i create clusterrole                                   no
can-i patch application/securenotes-production -n argocd   yes
can-i delete application/securenotes-production -n argocd  no
```

## 5.4 Known gaps and future work

| Gap | Reason | Next step |
|---|---|---|
| Pull request review with 0 approvals | The project is solo, and GitHub does not let you approve your own pull request | One or two approvals and mandatory `CODEOWNERS` review in a team |
| Persistent runner | The VM has limited RAM | Ephemeral runners, one pod per job |
| SLSA Build level 2 | Build and signing happen in the same workflow | An isolated reusable workflow for level 3, and provenance verification at admission |
