# DefectDojo: summary of imported findings

This summary covers the `SecureNotes` product findings imported into DefectDojo 3.6.1, started on demand on the VM with [`start.sh`](../../tools/defectdojo/start.sh). The import ran on 12 December 2026 with [`defectdojo-import.sh`](../../scripts/defectdojo-import.sh), in reimport mode, which deduplicates findings and closes the ones that were fixed. It covers two runs: the trapped pull request on the `demo/vulnerable-20261212-1920` branch, which was blocked, and a `main` run, green and deployed to production.

## Findings by test

The table counts every imported finding, active or not.

| Engagement | Test | Critical | High | Medium | Low | Info | Total |
|---|---|---|---|---|---|---|---|
| CI/CD demo/vulnerable-20261212-1920 | Gitleaks, secrets | 0 | 0 | 1 | 0 | 0 | 1 |
| CI/CD demo/vulnerable-20261212-1920 | Semgrep, SAST | 0 | 4 | 0 | 0 | 0 | 4 |
| CI/CD demo/vulnerable-20261212-1920 | Trivy fs, SCA | 0 | 1 | 4 | 0 | 0 | 5 |
| CI/CD main | Checkov, IaC | 0 | 0 | 1, accepted risk | 0 | 0 | 1 |
| CI/CD main | Gitleaks, secrets | 0 | 0 | 0 | 0 | 0 | 0 |
| CI/CD main | Semgrep, SAST | 0 | 0 | 0 | 0 | 0 | 0 |
| CI/CD main | Trivy fs, SCA | 0 | 0 | 0 | 0 | 0 | 0 |
| CI/CD main | Trivy image | 0 | 0 | 0 | 0 | 0 | 0 |
| CI/CD main | ZAP, API scan | 0 | 0 | 0 | 1 | 2 | 3 |
| CI/CD main | ZAP, baseline | 0 | 0 | 0 | 0 | 3 | 3 |

In total, 17 findings were imported, of which 16 are active. The Checkov finding `CKV_K8S_40`, caused by UID 70 in the official PostgreSQL image, is the exception documented in [the security policy](../04-security-policy.md). It is set to *risk accepted* in DefectDojo, with a note.

## High and Critical findings

All of them come from the trapped pull request, and none concerns `main`.

| Test | Finding |
|---|---|
| Semgrep, SAST | Dockerfile without `USER`: the container program may run as root |
| Semgrep, SAST | `sqlalchemy.text` receives the constructed query almost unchanged |
| Semgrep, SAST | SQL built with string formatting and passed to `sqlalchemy.text()`, SQL injection risk |
| Semgrep, SAST | Credential-like variable assigned a string literal instead of a mounted secret |
| Trivy fs, SCA | `requests` 2.19.1, `CVE-2018-18074`, `HIGH` severity, fixed in 2.20.0 |

On `main`, only ZAP `Low` and `Info` alerts remain, already documented in [`rules.tsv`](../../security/zap/rules.tsv), plus the accepted exception. Each `High` finding of the trapped pull request matches a control that blocked the merge, as section 7.4 of the [test report](../07-test-report.md) shows.
