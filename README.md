## Secure CI/CD Pipeline

> `secure-cicd-pipeline`: an end-to-end secure CI/CD pipeline that detects vulnerabilities on every commit, blocks non-compliant releases and protects itself, without slowing developers down.

This project answers topic 2 of the final-year project, *Building a secure CI/CD pipeline (DevSecOps)*, whose full brief is in [`docs/00-subject.md`](docs/00-subject.md). It delivers a demonstration application, [`SecureNotes`](app/securenotes/routes.py), made of a web interface, a REST API and a PostgreSQL database, through a [`GitHub Actions`](.github/workflows/devsecops.yml) pipeline that chains static checks, image analysis, staging deployment, dynamic testing and GitOps promotion to production.

## Table of Contents

- [How It Works](#how-it-works)
- [Security Controls](#security-controls)
- [Quick Start](#quick-start)
- [Application API](#application-api)
- [Repository Layout](#repository-layout)
- [Documentation](#documentation)
- [License](#license)

## How It Works

Every commit first goes through local guardrails declared in [`.pre-commit-config.yaml`](.pre-commit-config.yaml): Gitleaks, Ruff and Hadolint stop a secret or an obvious mistake before the first push. A pull request then runs, in parallel on ephemeral hosted runners, secret scanning over the full history, linting and tests, static code analysis, dependency analysis, infrastructure checks and the image build. The pull request can only be merged when the seven required checks are green and its commits are signed.

Once the code is merged into `main`, the image is published to GHCR by digest, together with an attested CycloneDX SBOM, SLSA provenance and a keyless Cosign signature bound to the workflow identity. The self-hosted runner on the lab VM verifies that signature, deploys the image to staging with [`Helm --atomic`](deploy/helm/securenotes), then runs OWASP ZAP against the live application.

The `Quality gate` job then collects every result. If a single control fails, the release stops and the run summary names the failing control. Otherwise, production waits for a reviewer's approval in the `production` GitHub environment. After approval, the CI never touches production directly: it appends a commit to the `env/production` branch, and [`Argo CD`](deploy/argocd) pulls that commit and reconciles the cluster. At admission time, [`Kyverno`](deploy/policies) rejects any image that was not signed by the `main` workflow or that has no SBOM attestation.

## Security Controls

Blocking thresholds, exceptions and false-positive handling are described in the [security policy](docs/04-security-policy.md). Tool policies are versioned in [`security/`](security).

| Stage | Tools | Blocks when |
|---|---|---|
| Secrets | `Gitleaks` in pre-commit then over the full history in CI, GitHub push protection | a secret is found |
| Quality and tests | `Ruff` with the Bandit `S` rules, `pytest` on SQLite and PostgreSQL 17 | a test fails or coverage drops below 85% |
| SAST | `Semgrep`, public rules and [project rules](security/semgrep/securenotes.yml) | an `ERROR` severity finding |
| SCA and licences | `Trivy`, `Dependabot` with a 7-day cooldown | a fixable `CRITICAL` or `HIGH` CVE, a [forbidden licence](security/trivy-license.yaml) |
| Image | `Trivy`, `Syft`, keyless `Cosign`, SLSA provenance | a fixable `CRITICAL` or `HIGH` CVE in the image |
| Infrastructure | `Checkov`, `Hadolint`, `Trivy config` | an unjustified misconfiguration |
| DAST | `OWASP ZAP` baseline and [OpenAPI](security/zap/openapi.yaml) driven API scan | a rule set to `FAIL` in [`rules.tsv`](security/zap/rules.tsv) |
| Admission | `Kyverno`, Pod Security Standards `restricted` | an unsigned image, a missing digest or an untrusted registry |
| CIS benchmarks | `kube-bench` k3s profile, `Docker Bench` | checks rerun and documented in [`docs/evidence`](docs/evidence) |
| Centralisation | `DefectDojo`, GitHub Security tab, [`scripts/metrics.py`](scripts/metrics.py) | not applicable |

The pipeline itself is protected: actions pinned by SHA and restricted to an allow-list, least-privilege permissions per job, OIDC instead of any static key, `CODEOWNERS` on sensitive files, rulesets on `main` and `env/production`, mandatory signed commits and a protected production environment. The full mapping to the OWASP Top 10 CI/CD risks is in [`docs/05-cicd-controls.md`](docs/05-cicd-controls.md).

## Quick Start

### 1. Developer workstation

Install the local guardrails then the application, with hash-verified dependencies:

```bash
git clone https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline.git
cd secure-cicd-pipeline
pip install pre-commit && pre-commit install
cd app
python3.12 -m venv .venv && . .venv/bin/activate
pip install --require-hashes --no-deps -r requirements.txt -r requirements-dev.txt
pytest
```

Run the application locally on an in-memory SQLite database:

```bash
flask --app securenotes.wsgi run
```

Commit signing, required on `main`, is explained in the [developer guide](docs/06-developer-guide.md).

### 2. Lab environment

On a Linux VM with Docker, the cluster and its baseline are rebuilt entirely from code, using [`infra/k3d/cluster.yaml`](infra/k3d/cluster.yaml) and [`infra/terraform`](infra/terraform):

```bash
k3d cluster create --config infra/k3d/cluster.yaml
terraform -chdir=infra/terraform init -backend-config="path=$HOME/.tfstate/devsecops.tfstate"
terraform -chdir=infra/terraform apply
```

The self-hosted runner is then installed with [`infra/runner/setup-runner.sh`](infra/runner/setup-runner.sh), under a dedicated user without sudo. The [architecture document](docs/03-architecture.md) details every component.

## Application API

Routes are defined in [`app/securenotes/routes.py`](app/securenotes/routes.py). Every input is validated for type and length, SQL queries are parameterised and errors are returned as generic JSON.

| Method | Route | Description |
|---|---|---|
| GET | `/` | Web interface |
| GET | `/healthz` | Liveness probe |
| GET | `/readyz` | Readiness probe, checks the database |
| GET | `/api/notes?q=` | List notes, with an optional search |
| POST | `/api/notes` | Create a note (`title` up to 120 characters, `body` up to 4000) |
| GET | `/api/notes/{id}` | Read a note |
| DELETE | `/api/notes/{id}` | Delete a note, requires the `X-API-Key` header |

On the VM, staging listens on port `30080` and production on port `30081`.

## Repository Layout

```
.
├── app/                  SecureNotes application and its tests
├── Dockerfile            Hardened image: Alpine by digest, non-root
├── .github/              Pipeline, Scorecard, Dependabot, CODEOWNERS
├── security/             Tool policies and declared exceptions
├── deploy/
│   ├── helm/             Application chart
│   ├── policies/         Kyverno admission policies
│   ├── argocd/           Production Argo CD application
│   └── envs/             Production state promoted by the pipeline
├── infra/
│   ├── terraform/        Cluster baseline: namespaces, quotas, RBAC
│   ├── k3d/              Lab cluster
│   ├── runner/           Self-hosted runner setup
│   └── host/             Docker host CIS hardening
├── tools/defectdojo/     Vulnerability dashboard, on demand
├── scripts/              Demo, metrics, DefectDojo import
└── docs/                 Design, policy, reports and evidence
```

## Documentation

| Document | Content |
|---|---|
| [Subject](docs/00-subject.md) | Project brief |
| [Requirements](docs/01-requirements.md) | Goals, scope, requirements and deliverables |
| [State of the art](docs/02-state-of-the-art.md) | DevSecOps, frameworks, supply chain attacks, tool choices |
| [Architecture](docs/03-architecture.md) | Components, delivery flow and technical choices |
| [Security policy](docs/04-security-policy.md) | Blocking thresholds, exceptions, false positives and remediation times |
| [Pipeline controls](docs/05-cicd-controls.md) | OWASP Top 10 CI/CD, applied controls and evidence |
| [Developer guide](docs/06-developer-guide.md) | Working with the pipeline and fixing a block |
| [Test report](docs/07-test-report.md) | Before and after comparison, metrics, CIS benchmarks |
| [Demo](docs/08-demo.md) | Defense scenario |

Vulnerabilities are reported privately, as explained in [`SECURITY.md`](SECURITY.md).

## License

This project is released under the [MIT](LICENSE) license.
