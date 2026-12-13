# Subject: building a secure CI/CD pipeline (DevSecOps)

> Final-year project, CIR track, academic year 2026-2027.

This document is an English translation of the brief as it was handed out. The mapping between each requirement and its implementation is in the [requirements](01-requirements.md).

## 1. Context and problem statement

Development teams now ship several times a day thanks to continuous integration and delivery (CI/CD) pipelines. When security only comes in at the end of the cycle, vulnerabilities are found late, cost a lot to fix and reach production.

The **DevSecOps** approach builds security into every stage of the cycle (*shift left*) and automates it. The CI/CD pipeline is also a target in its own right: secrets exposed in repositories, compromised dependencies (software supply chain attacks), misconfigured runners and unverified container images.

**Problem statement:** *How can we design and build a CI/CD pipeline that automatically detects vulnerabilities, blocks non-compliant releases and protects itself, without slowing development teams down?*

## 2. Project goals

- Understand the culture and principles of DevOps and DevSecOps.
- Build a complete CI/CD pipeline for a demonstration application.
- Add security controls at every stage: secrets, SAST, SCA, container analysis, IaC and DAST.
- Define *quality gates* (blocking criteria) and a vulnerability management policy.
- Secure the pipeline itself: runners, secrets, artifact signing and SBOM.
- Centralise the results and measure effectiveness (DevSecOps metrics).

## 3. Target pipeline architecture

The target pipeline chains the following stages: code and commit, pre-commit (secrets, lint), build, then SAST, SCA and secret scanning, image build with scanning and signing, staging deployment through IaC, DAST and tests, and finally a *quality gate*. If the gate passes, the release goes to production, followed by monitoring and lessons learned. Otherwise, the release is blocked and a notification is sent.

**Components:**

1. **Code repository**: GitLab or GitHub (branch protection, mandatory code review, signed commits).
2. **CI/CD orchestrator**: GitLab CI, GitHub Actions or Jenkins.
3. **Image registry**: Harbor, GitLab Registry or a private Docker Hub.
4. **Deployment target**: Docker Compose, Kubernetes (k3s, minikube or a cloud cluster) or a VM.
5. **Secret management**: HashiCorp Vault or the platform's encrypted secrets.
6. **Security dashboard**: DefectDojo, SonarQube or Grafana.

## 4. Expected deliverables

1. Requirements and a DevSecOps state of the art.
2. A demonstration application (web, API and database) with a Dockerfile.
3. A CI/CD pipeline as code (versioned file) with every security stage.
4. Infrastructure deployed as code (Terraform, Ansible or Helm).
5. A pipeline security policy: thresholds, exceptions and false-positive handling.
6. A test report: before and after DevSecOps comparison (vulnerabilities found, time to fix, pipeline run time).
7. Documentation (README, diagrams, developer guide).
8. A final report, a presentation and a live demo.

## 5. Prerequisites

- Linux, Git and networking basics.
- Docker and containerisation basics.
- A programming language (Python, Java, Node.js or other) and a simple web application.
- Application security basics (OWASP Top 10).
- YAML and scripting (Bash or Python).

## 6. Detailed roadmap

### Phase 0: scoping and DevSecOps culture

**What to do:** define the scope, choose the CI/CD tool, create the repository and plan the project.

**What to research:**

- DevOps versus DevSecOps, the *shift left* principle, the secure SDLC.
- Models and frameworks: OWASP SAMM, OWASP DevSecOps Guideline, NIST SSDF (SP 800-218), SLSA.
- Types of security testing: SAST, DAST, IAST, SCA, secret scanning, container scanning, IaC scanning.
- Supply chain threats (SolarWinds, Codecov, event-stream, Log4Shell).

**Tools:** GitLab or GitHub, Trello or Notion, draw.io.

**Outcome:** requirements and a state of the art (5 to 10 pages).

### Phase 1: application and basic CI pipeline

**What to do:** pick or write an application that is deliberately vulnerable or simple, containerise it and build a classic CI pipeline (build, unit tests, lint).

**What to research:**

- Pipeline-as-code syntax (`.gitlab-ci.yml`, GitHub Actions workflows or a Jenkinsfile).
- Dockerfile best practices (multi-stage, non-root user, minimal images).
- Branching strategies (GitFlow, trunk-based).

**Tools:** training applications (OWASP Juice Shop, DVWA, WebGoat, NodeGoat) or an in-house application, Docker, self-hosted runners.

**Outcome:** a pipeline that builds, tests and produces an image.

### Phase 2: source code security

**What to do:** add static checks and dependency checks.

**What to research:**

- The difference between SAST and SCA, CVEs, the CVSS score, EPSS, the NVD database.
- Secret detection (patterns, entropy), *pre-commit* hooks.
- Handling false positives and exception files.

**Tools:**

- Secrets: Gitleaks, TruffleHog, pre-commit.
- SAST: SonarQube Community, Semgrep, Bandit (Python), SpotBugs (Java).
- SCA: OWASP Dependency-Check, Trivy, Snyk (free tier), Dependabot or Renovate.
- Licences: ScanCode, Trivy license scanning.

**Outcome:** security reports on every commit, first blocking thresholds.

### Phase 3: container and infrastructure security

**What to do:** scan the image, sign the artifacts, produce an SBOM and analyse the infrastructure code.

**What to research:**

- Base image vulnerabilities, choosing *distroless* or Alpine images.
- SBOM (CycloneDX and SPDX formats), image signing, provenance (SLSA).
- Common IaC misconfigurations: open ports, public storage, excessive privileges.
- CIS Docker Benchmark, CIS Kubernetes Benchmark.

**Tools:** Trivy, Grype, Syft (SBOM), Hadolint (Dockerfile lint), Cosign and Sigstore (signing), Checkov, tfsec, KICS (IaC), Docker Bench, kube-bench, Harbor (registry with built-in scanning).

**Outcome:** only signed and compliant images can be deployed.

### Phase 4: secure continuous deployment and DAST

**What to do:** deploy automatically to pre-production and attack the running application.

**What to research:**

- Deployment strategies: blue/green, canary, automatic rollback.
- GitOps (Argo CD, Flux) and declarative deployment.
- Kubernetes admission policies (Pod Security Standards, OPA policies).
- DAST testing: injections, XSS, authentication, security headers.

**Tools:** Terraform, Ansible, Helm, Argo CD, OWASP ZAP (automated mode), Nuclei, OPA Gatekeeper or Kyverno, Kubernetes (k3s or minikube).

**Outcome:** automatic deployment to staging, DAST report built into the pipeline.

### Phase 5: securing the pipeline itself

**What to do:** harden the repository, the runners and secret management.

**What to research:**

- Secret management: rotation, dynamic secrets, OIDC authentication between the CI and the cloud (no static keys).
- Runner hardening (isolated, ephemeral, least privilege).
- Branch protection, approvals, signed commits, CODEOWNERS.
- The OWASP Top 10 CI/CD Security Risks.
- Pinning action and image versions (pin by digest).

**Tools:** HashiCorp Vault, SOPS, GitLab or GitHub OIDC, OpenSSF Scorecard, Legitify.

**Outcome:** a list of applied CI/CD controls with evidence (screenshots, configuration).

### Phase 6: centralisation, metrics and wrap-up

**What to do:** aggregate the results, measure, compare, write up and prepare the defense.

**What to research:**

- DevSecOps metrics: vulnerabilities by severity, mean time to remediate (MTTR), pipeline duration, false-positive rate, test coverage.
- Vulnerability triage and remediation process.

**Tools:** DefectDojo, SonarQube, Grafana, Prometheus, Slack, Telegram or e-mail notifications.

**Outcome:** a dashboard, a final report and a demo (vulnerable commit, blocked pipeline, fix, then successful deployment).

## 7. Recommended stack (summary)

- **Code and CI/CD:** GitLab CI or GitHub Actions (Jenkins as an alternative)
- **Containers:** Docker, Harbor, Kubernetes (k3s)
- **Secrets:** Gitleaks, TruffleHog, HashiCorp Vault
- **SAST:** SonarQube, Semgrep, Bandit
- **SCA and SBOM:** Trivy, Grype, Syft, Dependency-Check
- **IaC:** Terraform, Ansible, Helm, Checkov, tfsec
- **Signing:** Cosign (Sigstore)
- **DAST:** OWASP ZAP, Nuclei
- **Policies:** OPA Gatekeeper, Kyverno
- **GitOps:** Argo CD
- **Vulnerability management and dashboards:** DefectDojo, Grafana

## 8. Research keywords

`DevSecOps pipeline`, `shift left security`, `GitLab CI security scanning`, `GitHub Actions security hardening`, `SAST vs DAST vs SCA`, `SBOM CycloneDX`, `Sigstore Cosign`, `software supply chain security`, `SLSA framework`, `OWASP Top 10 CI/CD`, `Trivy container scanning`, `GitOps Argo CD security`, `policy as code OPA`.

## 9. Recommended resources

- OWASP DevSecOps Guideline, OWASP Top 10 CI/CD Security Risks, OWASP SAMM.
- NIST SP 800-218 (SSDF), SLSA (slsa.dev), OpenSSF.
- Official documentation: GitLab CI/CD, GitHub Actions, Trivy, SonarQube, Semgrep, OWASP ZAP, Sigstore, Argo CD.
- CIS Benchmarks (Docker, Kubernetes).
- Labs and training applications: OWASP Juice Shop, WebGoat, TryHackMe, Kubernetes Goat.

## 10. Advice

- Start with a simple pipeline that works, then add one security building block at a time.
- Do not block everything from day one: start in *audit* mode (alerts), then switch to *blocking* mode for critical and high severities.
- Measure the pipeline duration: a pipeline that is too slow will be bypassed by developers.
- Never put secrets in the repository, not even for a test: they stay in the Git history.
- Keep evidence (screenshots, logs, reports) for every control you put in place.
- A weekly progress meeting with the supervisor is mandatory.
