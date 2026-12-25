# 1. Requirements

This document sets out what the project must deliver: the context, measurable goals, scope, requirements and constraints. It is the reference used at the end to check that every request in the [subject](00-subject.md) has an implementation in the [`ayaelwadi/projet-cloud-secure-cicd-pipeline`](https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline) repository.

`Project.` Building a secure CI/CD pipeline (DevSecOps), final-year project, CIR track, 2026-2027.

## 1.1 Context

Teams ship several times a day thanks to CI/CD. When security only comes in at the end of the cycle, vulnerabilities are found late, cost a lot to fix and end up in production. The pipeline itself has also become a target: secrets left in repositories, compromised dependencies, misconfigured runners and images nobody verifies.

## 1.2 Problem statement

> How can we design and build a CI/CD pipeline that automatically detects vulnerabilities, blocks non-compliant releases and protects itself, without slowing development teams down?

## 1.3 Goals

Each goal has an acceptance criterion that can be checked on the repository or on a pipeline run.

| # | Goal | Acceptance criterion |
|---|---|---|
| G1 | Complete CI/CD pipeline for a demonstration application | A commit on `main` is built, tested, deployed to staging then to production, with approval as the only manual step |
| G2 | Security controls at every stage | Secrets, SAST, SCA, licences, image, IaC and DAST run on every pull request or release |
| G3 | Quality gates and vulnerability policy | A fixable `CRITICAL` or `HIGH` CVE, a secret, an `ERROR` SAST finding, a Checkov failure or a ZAP `FAIL` alert blocks the release |
| G4 | Secure the pipeline itself | Actions pinned by SHA, least-privilege permissions, OIDC with no static key, hardened runner, protected branches, signed commits, SBOM, images signed and verified at admission |
| G5 | Centralise and measure | Results in the GitHub Security tab and in DefectDojo, with vulnerabilities by severity, MTTR, pipeline duration, false positives and coverage |
| G6 | Do not slow developers down | Feedback on a pull request in under 10 minutes, local guardrails with pre-commit |

## 1.4 Scope

The project includes the `TaskFlow` demonstration application, a Kanban task board (web interface, REST API, PostgreSQL and [`Dockerfile`](../Dockerfile)), the [`devsecops.yml`](../.github/workflows/devsecops.yml) pipeline as code, infrastructure as code with Terraform for the cluster baseline, Helm for the application and k3d for the lab cluster, two environments (a staging environment deployed by the CI and a production environment managed through GitOps with Argo CD), the pipeline security policy, the before and after test report, the documentation and the demo.

It excludes a paid public cloud: the lab runs on a local VM, and the architecture maps directly to EKS or AKS with ECR or ACR. High availability of the platform, end-to-end TLS and identity management for application users are described as future work.

## 1.5 Requirements

### Functional

- `FR1.` Every pull request triggers secret scanning, linting and tests, SAST, SCA, IaC checks, then the image build and scan.
- `FR2.` Every merge into `main` also produces a published and signed image, with an attested SBOM, deployed to staging, tested with DAST, then promoted to production after approval.
- `FR3.` A failing blocking control stops the release and reports it in the job summary, with an optional Telegram notification.
- `FR4.` Exceptions, whether false positives or accepted risks, are declared in the repository, justified, reviewed through `CODEOWNERS` and dated. For Trivy, they expire automatically.

### Non-functional

- `Security.` Least privilege everywhere: jobs, runner, Kubernetes service account, Argo CD project.
- `Traceability.` Everything is versioned, from the code to the exceptions. Each image is tied to its commit by the Sigstore signature, SLSA provenance and the Rekor transparency log.
- `Reproducibility.` The environment is rebuilt from code, with `k3d cluster create` then `terraform apply`.
- `Performance.` A pull request pipeline takes under 10 minutes, the full pipeline with DAST under 25 minutes.
- `Cost.` Zero: public GitHub repository, GHCR, open source tools and a local VM.

## 1.6 Constraints

The lab VM runs Ubuntu 24.04 with 2 vCPUs and 3.8 GB of RAM. This sizing calls for slimmed-down components: Kyverno without background controllers, Argo CD without Dex or ApplicationSet, and DefectDojo started only on demand. The GitHub account is free, which requires a public repository to get rulesets, Code Scanning and protected environments. A weekly progress meeting with the supervisor is also planned.

## 1.7 Deliverables

| # | Deliverable from the subject | Location |
|---|---|---|
| 1 | Requirements and state of the art | [`01-requirements.md`](01-requirements.md), [`02-state-of-the-art.md`](02-state-of-the-art.md) |
| 2 | Demonstration application and Dockerfile | [`app/`](../app), [`Dockerfile`](../Dockerfile) |
| 3 | CI/CD pipeline as code | [`devsecops.yml`](../.github/workflows/devsecops.yml), [`scorecard.yml`](../.github/workflows/scorecard.yml) |
| 4 | Infrastructure as code | [`infra/terraform/`](../infra/terraform), [`infra/k3d/`](../infra/k3d), [`deploy/`](../deploy) |
| 5 | Pipeline security policy | [`04-security-policy.md`](04-security-policy.md) and the files in [`security/`](../security) |
| 6 | Before and after test report | [`07-test-report.md`](07-test-report.md) |
| 7 | Documentation | [`README.md`](../README.md), [`03-architecture.md`](03-architecture.md), [`06-developer-guide.md`](06-developer-guide.md) |
| 8 | Final report, presentation, demo | [`08-demo.md`](08-demo.md) for the scenario |

## 1.8 Schedule

The project follows the seven phases of the subject's roadmap.

| Phase | Content | Outcome |
|---|---|---|
| 0 | Scoping, DevSecOps culture, tool choices | This document and the state of the art |
| 1 | Application, containerisation, basic CI | A pipeline that builds, tests and produces an image |
| 2 | Source code security: secrets, SAST, SCA, licences | Reports on every commit and the first blocking thresholds |
| 3 | Containers and infrastructure: scanning, SBOM, signing, IaC | Only signed and compliant images can be deployed |
| 4 | Secure continuous deployment and DAST | Automatic staging, built-in ZAP report, GitOps production |
| 5 | Securing the pipeline | The list of CI/CD controls and their evidence in [`05-cicd-controls.md`](05-cicd-controls.md) |
| 6 | Centralisation, metrics, wrap-up | DefectDojo, metrics, report and demo |

## 1.9 Risks

| Risk | Impact | Response |
|---|---|---|
| A pipeline so slow that people bypass it | High | Parallel jobs, Buildx cache, DAST only on `main` |
| Too many false positives, eroding trust in alerts | High | Start in audit mode, thresholds limited to fixable high severities, justified exceptions |
| A self-hosted runner compromised through a pull request | Critical | Self-hosted jobs only on `push` to `main`, approval of external pull requests, dedicated user, limited RBAC |
| Not enough RAM on the VM | Medium | Minimal components, DefectDojo on demand |
| A secret leaking into the history | Critical | pre-commit, Gitleaks over the full history and GitHub push protection |
