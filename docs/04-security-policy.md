# 4. Pipeline security policy

This policy sets what blocks a release, how false positives and accepted risks are handled, and how the policy itself evolves. It is enforced by the pipeline code, and every change goes through a pull request reviewed by the owners declared in [`CODEOWNERS`](../.github/CODEOWNERS).

## 4.1 Blocking thresholds

| Control | Tool | Blocks when | Visible without blocking |
|---|---|---|---|
| Secrets | Gitleaks over the full history, GitHub push protection | any secret | nothing, everything blocks |
| Quality and tests | Ruff, pytest | a lint or format error, a failing test, coverage below 85% | nothing, everything blocks |
| SAST | Semgrep, public rules and [project rules](../security/semgrep/securenotes.yml) | an `ERROR` severity finding | `WARNING` and `INFO`, as pull request annotations and SARIF |
| SCA | Trivy fs | a `CRITICAL` or `HIGH` CVE with a fix | every other severity, as SARIF |
| Image | Trivy image | a `CRITICAL` or `HIGH` CVE with a fix | every other severity |
| Licences | Trivy with [`trivy-license.yaml`](../security/trivy-license.yaml) | a forbidden licence: AGPL, SSPL, BUSL, Commons Clause, CC-BY-NC | restricted licences, GPL and LGPL |
| Dockerfile | Hadolint | a rule at `warning` level or above | `info` and `style` |
| Dockerfile | Trivy config, including `DS-0002` | a `CRITICAL` or `HIGH` finding, including a missing non-root `USER` | `MEDIUM` and `LOW` |
| IaC | Checkov | any failure without a declared exception | nothing, everything blocks |
| DAST | OWASP ZAP | a rule set to `FAIL` in [`rules.tsv`](../security/zap/rules.tsv): injections, XSS, missing headers, error disclosure | `WARN` rules |
| Admission | Kyverno | an image not signed by the `main` pipeline, without an SBOM attestation, referenced by tag, from an unapproved registry, or a pod without resources or with a writable root filesystem | nothing, everything blocks |
| Pod Security | `restricted` profile | a privileged or root container, added capabilities or a `hostPath` | nothing, everything blocks |

The threshold only applies to CVEs that have a fix. Blocking on a CVE nobody can fix freezes releases without reducing risk. Those CVEs stay visible in the Security tab, and they are reviewed with every base image update proposed by Dependabot.

## 4.2 Prioritisation and remediation times

Priority combines three criteria: severity, measured by CVSS, exploitability, estimated by EPSS and by presence in CISA's KEV catalogue, and exposure, depending on whether the component is reachable from the network.

| Priority | Criterion | Time to fix in production |
|---|---|---|
| P0 | In the KEV catalogue, or `CRITICAL` with an EPSS of at least 0.1 and exposed | 48 hours |
| P1 | `CRITICAL` or `HIGH` with a fix | 7 days, and every new release is blocked immediately |
| P2 | `MEDIUM` | 30 days |
| P3 | `LOW`, or no fix available | Monthly review, or with the next base image update |

MTTR, the mean time between detection and the delivery of the fix, is tracked in the [test report](07-test-report.md).

## 4.3 Exceptions and false positives

An exception is code. It lives in the repository, next to what it covers, with a justification, an owner and, where the tool allows it, an expiry date. It goes through a pull request reviewed by `CODEOWNERS`. A rule is never disabled globally to get a build through.

| Tool | Mechanism | Requirement |
|---|---|---|
| Trivy | [`trivy-ignore.yaml`](../security/trivy-ignore.yaml), with `id`, `paths`, `statement` and `expired_at` | An expiry of at most 90 days is mandatory. Once it passes, the CVE blocks again. |
| Semgrep | A `# nosemgrep: <rule-id>` comment on the line, with a justification | The rule is always named, never a bare `nosemgrep` |
| Checkov | A `checkov.io/skipN: CKV_<id>=reason` annotation for Kubernetes, `#checkov:skip=CKV_<id>:reason` for Terraform | Next to the resource, never a global `skip-check` |
| Gitleaks | `.gitleaksignore`, with the finding's fingerprint | Only for a proven false positive. A real secret is revoked, then removed from the history. |
| ZAP | [`rules.tsv`](../security/zap/rules.tsv), with `IGNORE` and a reason | The justification sits on the line |

### Exceptions in force, reviewed on 12 December 2026

| Tool | Item | Justification |
|---|---|---|
| Checkov | `CKV_K8S_40` on the PostgreSQL StatefulSet | The official `postgres:alpine` image uses UID 70 for its data directory. The container stays non-root, unprivileged and with a read-only root filesystem. |
| ZAP | `10202`, missing anti-CSRF tokens | The JSON API uses neither cookies nor sessions, so there is no CSRF vector. |
| ZAP | `10035`, Strict-Transport-Security | The lab is served over HTTP. In real production, TLS and HSTS are terminated upstream, by the Ingress or the load balancer. |
| ZAP | `10049` and `10096` | Informational alerts: cacheable content and the `created_at` business timestamp. |
| Licences | GPL and LGPL, restricted category | Alpine components are used unmodified, and `psycopg`, under LGPL-3.0, is loaded dynamically by the application. This use is compliant. |

## 4.4 Licences

| Trivy category | Examples | Policy |
|---|---|---|
| Forbidden, `CRITICAL` | AGPL, SSPL, BUSL, Commons Clause, CC-BY-NC | Blocking |
| Restricted, `HIGH` | GPL, LGPL | Allowed unmodified or dynamically linked, reviewed when a dependency is added |
| Reciprocal, notice, permissive | MPL, Apache-2.0, MIT, BSD | Allowed |
| Unknown | No typical example | Manual review when added |

## 4.5 Secret management

No secret goes into Git, not even for a test, because it would stay in the history. pre-commit hooks, Gitleaks and GitHub push protection enforce this. The CI uses no static key: it publishes to GHCR with the short-lived `GITHUB_TOKEN` and signs with Sigstore through OIDC.

Application secrets are generated in the cluster on first install, mounted as read-only files and encrypted at rest by k3s. The CI never sees them. The only possible GitHub secrets are `TELEGRAM_TOKEN` and `TELEGRAM_CHAT_ID`, for notifications, and the pipeline works without them.

If a secret leaks, the order never changes: revoke first, clean the history next, analyse last with the audit logs.

## 4.6 Audit mode, then blocking mode

A control introduced straight in blocking mode turns builds red because of existing debt and pushes people to bypass the pipeline. Every new control therefore goes through three steps.

- `Audit.` The control runs and publishes its results as SARIF and annotations, without failing the build. For example Kyverno with `failureAction: Audit`, or Trivy without `exit-code`.
- `Block the critical.` Existing findings are fixed or justified, then fixable `CRITICAL` and `HIGH` findings become blocking. This is the project's current state.
- `Harden.` The threshold moves down to `MEDIUM`, exceptions shrink and remediation times get shorter.

These modes are parameters: `BLOCKING_SEVERITIES` in the workflow, `policy_failure_action` in Terraform, with the values `Audit` or `Enforce`, and `failureAction` in the policy chart.

## 4.7 Policy review

The policy is reviewed whenever its files change, with the mandatory `CODEOWNERS` review. Each month, the review covers exceptions about to expire and the metrics: false positives, MTTR and pipeline duration. It is also reviewed after every incident or after a major vulnerability is published, as a lessons-learned exercise.
