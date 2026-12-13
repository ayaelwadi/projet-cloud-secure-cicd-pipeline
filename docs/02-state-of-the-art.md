# 2. DevSecOps state of the art

This document presents the concepts, frameworks and tools the project relies on. It explains where the DevSecOps approach comes from, what the main frameworks ask for, which attacks made the software supply chain so sensitive, and why each pipeline tool was chosen over another.

## 2.1 From DevOps to DevSecOps

DevOps brings development and operations together to ship more often and more reliably, through automation, infrastructure as code and fast feedback. DevSecOps adds security to that loop as a shared and automated responsibility, rather than a one-off audit at the end of the cycle.

Three principles shape the approach.

- `Shift left.` Controls move to the start of the cycle, on the developer's machine and in the pull request, where a fix takes minutes instead of days in production.
- `Security as code.` Controls, thresholds, exceptions and policies are versioned, reviewed and tested code like everything else.
- `Fast and actionable feedback.` A slow or noisy control ends up bypassed. It needs realistic thresholds that block the critical first, results shown where the developer works, and explicit handling of false positives.

The secure development lifecycle ties an activity to each phase: requirements and threat modelling at design time, code review and SAST during development, SCA and image scanning at build time, DAST during validation, hardening and admission control at deployment, and monitoring and vulnerability management in operations.

## 2.2 Frameworks

### OWASP SAMM v2

The Software Assurance Maturity Model is organised into 5 business functions (governance, design, implementation, verification, operations), 15 practices and 3 maturity levels. It helps an organisation see where it stands and plan its progress. This project mainly covers implementation, with secure build, secure deployment and defect management, and verification, with security testing.

### OWASP DevSecOps Guideline

This practical guide describes, step by step, the controls to build into a pipeline: pre-commit, secret detection, SAST, SCA, IaC scanning, container scanning, DAST, policy and monitoring. The project's pipeline follows that order.

### NIST SSDF, SP 800-218 v1.1

The Secure Software Development Framework groups its practices into four families.

- `PO, prepare the organisation.` Roles, requirements and tooling. Here, the security policy and `CODEOWNERS`.
- `PS, protect the software.` Protect the code and the integrity of releases. Here, rulesets, Cosign signing, the SBOM and provenance.
- `PW, produce well-secured software.` Design, review, testing and secure defaults. Here, SAST, SCA, DAST, and the hardened Dockerfile and chart.
- `RV, respond to vulnerabilities.` Identify, analyse and fix. Here, Dependabot, triage and [`SECURITY.md`](../SECURITY.md).

### SLSA v1.0

The OpenSSF's Supply-chain Levels for Software Artifacts framework focuses on artifact integrity. Its Build track defines three levels: at level 1, provenance records who built what from which sources; at level 2, the build runs on a hosted platform that signs that provenance; at level 3, the platform is hardened, builds are isolated from one another and signing secrets stay out of reach of user-defined steps.

The project produces provenance with Buildx `provenance: mode=max` and a keyless signature bound to the workflow identity, on a GitHub-hosted runner. It therefore targets level 2, with level 3 possible through isolated reusable workflows.

### OWASP Top 10 CI/CD Security Risks

This framework lists the ten risks specific to CI/CD pipelines. Their mapping to the project's controls is detailed in [`05-cicd-controls.md`](05-cicd-controls.md).

| ID | Risk |
|---|---|
| CICD-SEC-1 | Insufficient Flow Control Mechanisms, pushing to production without review |
| CICD-SEC-2 | Inadequate Identity and Access Management |
| CICD-SEC-3 | Dependency Chain Abuse, typosquatting and dependency confusion |
| CICD-SEC-4 | Poisoned Pipeline Execution, malicious code run by the pipeline |
| CICD-SEC-5 | Insufficient Pipeline-Based Access Controls |
| CICD-SEC-6 | Insufficient Credential Hygiene |
| CICD-SEC-7 | Insecure System Configuration |
| CICD-SEC-8 | Ungoverned Usage of 3rd Party Services |
| CICD-SEC-9 | Improper Artifact Integrity Validation |
| CICD-SEC-10 | Insufficient Logging and Visibility |

## 2.3 Types of security testing

| Type | Principle | When | Strengths | Limits |
|---|---|---|---|---|
| Secret scanning | Patterns and entropy over the code and the full Git history | pre-commit, CI | Fast and very effective | False positives on random test values |
| SAST | Analyses source code without running it | Pull request | Runs early and points to the faulty line | False positives, blind to runtime configuration |
| SCA | Inventories dependencies against vulnerability databases, with licences | Pull request, daily | Covers the code you did not write, often over 80% of an application | Does not say whether the vulnerable code is actually called |
| Container scanning | Image packages and libraries against vulnerability databases | Build | Covers the base image | Noise from CVEs with no fix |
| IaC scanning | Rules over Terraform, Kubernetes manifests and the Dockerfile | Pull request | Catches misconfigurations before deployment | Generic rules that need tuning |
| DAST | Attacks the running application, black box | Staging | Finds what is actually exploitable | Slow, coverage depends on crawling |
| IAST | Agent inside the application during tests | Tests | Precise, few false positives | Language dependent, intrusive |

These approaches complement each other, and the pipeline chains them for defense in depth.

### Vulnerability management

A CVE is the public identifier of a vulnerability, enriched by NIST's NVD database. The CVSS score, version 3.1 or 4.0, rates its severity from 0 to 10: *Critical* from 9, *High* from 7 to 8.9. FIRST's EPSS score estimates the probability that it will be exploited within 30 days, and complements CVSS for prioritisation. CISA's KEV catalogue lists actively exploited vulnerabilities, which take top priority. A good policy combines severity, exploitability, fix availability and exposure, as the [project policy](04-security-policy.md) does.

## 2.4 Software supply chain threats

| Incident | What happened | Lesson learned |
|---|---|---|
| SolarWinds, 2020 | The Orion build system was compromised. A backdoor, SUNBURST, was inserted during compilation and shipped, signed, to around 18,000 customers. | The build is a target: it needs an isolated platform, verifiable provenance and reproducible builds. |
| Codecov, 2021 | An attacker modified the Bash Uploader script, which exfiltrated the environment variables of its users' pipelines for about two months. | Never run a remote script without verifying it, pin by hash or signature, prefer short-lived secrets with minimal scope. |
| event-stream, 2018 | An npm maintainer handed over a popular package, and the new maintainer added a malicious dependency targeting a bitcoin wallet. | Lock dependencies with a lockfile and hashes, wait before adopting a new version, run SCA. |
| Log4Shell, CVE-2021-44228, 2021 | Remote code execution rated 10 in Log4j 2, and organisations unable to tell where the library was used. | An SBOM gives the exact inventory of each artifact and turns weeks of searching into hours. |
| xz-utils, CVE-2024-3094, 2024 | A backdoor inserted into a compression library after years of social engineering. | Even a trusted dependency can fall: defense in depth and minimal images. |

## 2.5 Artifact integrity: SBOM, signing and provenance

An SBOM, or *Software Bill of Materials*, lists the components of an artifact. Two formats dominate: CycloneDX, from OWASP, security oriented and standardised as ECMA-424, and SPDX, from the Linux Foundation, licence oriented and standardised as ISO/IEC 5962:2021. The project uses Syft to produce a CycloneDX SBOM, attested and attached to the image.

Sigstore makes signing possible without managing a key. The CI job gets an OIDC token, Fulcio issues a short-lived certificate bound to the workflow identity, and the signature is recorded in Rekor, a public transparency log. Since there is no signing secret, none can leak.

A signature is only worth something if it is verified. In the cluster, Kyverno rejects any image whose signature or attestation does not match the expected identity. Sigstore policy-controller and Connaisseur fill the same role.

## 2.6 Secure continuous deployment

### Deployment strategies

A rolling update replaces pods one at a time and relies on readiness probes; it is the strategy used here. A blue/green deployment keeps two environments and switches between them, with an instant rollback. A canary sends a fraction of the traffic to the new version and widens it while the indicators stay healthy, with Argo Rollouts or Flagger. Automatic rollback comes from `helm upgrade --atomic`, which reverts the release if pods do not become ready, and from Argo CD, which reapplies the Git state.

### GitOps

Under the OpenGitOps principles, the desired state is declarative, versioned and immutable in Git, pulled automatically by an agent in the cluster and continuously reconciled. For security, the CI no longer needs any credentials for production, every change becomes an auditable Git revision, and manual drift is corrected automatically. Argo CD and Flux are the two reference tools. Argo CD was chosen: the subject recommends it, and its interface makes the demo easy to follow.

### Policy as code in Kubernetes

The Pod Security Standards define three profiles, *privileged*, *baseline* and *restricted*, enforced natively by Pod Security admission through namespace labels. OPA Gatekeeper writes its policies in Rego, a very expressive but harder to learn language. Kyverno writes Kubernetes-native policies, in YAML or in CEL since version 1.14, and verifies Sigstore signatures without any extra component. That is why it was chosen. The policies use the CEL API `policies.kyverno.io/v1`, since `ClusterPolicy` is now deprecated.

## 2.7 Securing the pipeline itself

- `Secrets.` A vault such as HashiCorp Vault, encryption in Git with SOPS, or the platform's encrypted secrets. The safest option is to have no secret at all, thanks to OIDC federation between the CI and the cloud, the registry or Sigstore, with tokens valid for a few minutes.
- `Runners.` Hosted runners are ephemeral and isolated. A self-hosted runner must be isolated, stripped down to the minimum and never run unreviewed code, such as code from a fork's pull request.
- `Repository.` Rulesets, mandatory review, signed commits and `CODEOWNERS`.
- `CI dependencies.` Pin actions and images by SHA or digest, since a tag can be moved, restrict the list of allowed actions and let Dependabot keep them up to date.
- `Automated auditing.` OpenSSF Scorecard for the repository, Legitify for GitHub or GitLab configuration.

## 2.8 Branching strategies

GitFlow relies on long-lived branches, `develop`, `release/*` and `hotfix/*`, and suits scheduled releases with several maintained versions. Trunk-based development relies on short branches merged often into a protected `main` branch that is always deployable. It fits continuous delivery, and it is the project's choice.

## 2.9 Tool comparison and choices

| Need | Chosen | Alternatives considered | Rationale |
|---|---|---|---|
| CI/CD | GitHub Actions | GitLab CI, Jenkins | Hosted, native OIDC, Code Scanning, protected environments, free for public repositories |
| Secrets | Gitleaks | TruffleHog | Fast, SARIF output, official pre-commit hook, backed by GitHub push protection |
| SAST | Semgrep and Ruff with the Bandit `S` rules | SonarQube Community, Bandit | Custom rules in YAML, multi-language, no server to host on a small VM |
| SCA and image | Trivy | Grype, OWASP Dependency-Check, Snyk | One tool for dependencies, OS packages, licences and IaC, with expiring exceptions |
| SBOM | Syft, in CycloneDX | Trivy SBOM | Reference tool, integrated with Cosign for attestation |
| Signing | Keyless Cosign | Notation, Cosign with a key | No key to protect, verifiable workflow identity |
| Dockerfile | Hadolint | Checkov | Specialised, with ShellCheck built in |
| IaC | Checkov | tfsec, KICS | Covers Terraform, Kubernetes and Dockerfile, exceptions by annotation |
| DAST | OWASP ZAP, baseline and API | Nuclei | OWASP standard, OpenAPI-driven API scan, configurable `FAIL` or `WARN` rules |
| Admission | Kyverno and Pod Security Standards | OPA Gatekeeper | Built-in Sigstore verification, CEL policies |
| GitOps | Argo CD | Flux | Projects with RBAC, an interface that helps the demo |
| Registry | GHCR | Harbor, Docker Hub | Free and tied to repository permissions, while Harbor would be too heavy for the VM |
| Runtime secrets | Kubernetes secrets encrypted at rest and generated in the cluster | Vault, SOPS | The subject allows the platform's encrypted secrets, and no application secret goes through Git or the CI |
| Centralisation | GitHub Security tab and DefectDojo | SonarQube, Grafana | Serverless Code Scanning, DefectDojo for triage and metrics |

## 2.10 Sources

- OWASP DevSecOps Guideline, OWASP Top 10 CI/CD Security Risks, OWASP SAMM v2.
- NIST SP 800-218, *Secure Software Development Framework*, version 1.1.
- SLSA v1.0 at <https://slsa.dev>, OpenSSF Scorecard.
- Sigstore (Cosign, Fulcio, Rekor), CycloneDX, SPDX.
- CIS Docker Benchmark, CIS Kubernetes Benchmark, Kubernetes Pod Security Standards.
- FIRST EPSS, CISA Known Exploited Vulnerabilities catalogue, NVD.
- Official documentation for GitHub Actions, Trivy, Semgrep, Checkov, OWASP ZAP, Kyverno and Argo CD.
