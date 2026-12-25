# Centralisation of findings

Every scanner of the pipeline uploads its results as SARIF to the GitHub Security tab (code scanning), which is the centralisation point used for this repository. [DefectDojo](../../tools/defectdojo/README.md) remains available on demand for triage across runs, with [`defectdojo-import.sh`](../../scripts/defectdojo-import.sh).

## GitHub Security tab, 25 December 2026

Open alerts on `main`, after the TaskFlow release:

| Tool | Rule | Severity | Status |
|---|---|---|---|
| Gitleaks, Semgrep, Trivy fs, Trivy image | none | none | No open alert |
| Checkov | `CKV_K8S_40`, UID 70 of the official PostgreSQL image | Warning | Accepted risk, documented in the [security policy](../04-security-policy.md) and annotated on the StatefulSet |
| OpenSSF Scorecard | `Maintained`, `CodeReview`, `BranchProtection`, `PinnedDependencies`, `Fuzzing`, `CIIBestPractices` | Repository posture | Expected for a repository created in December 2026 and maintained by a single author (no second reviewer); branch protection is enforced through rulesets, which Scorecard cannot read without an admin token |

Alerts raised by the trapped pull request [#6](https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline/pull/6), on its merge ref only, so they never reached `main`:

| Tool | Rule | Severity | Location |
|---|---|---|---|
| Gitleaks | `generic-api-key` | Warning | `app/taskflow/routes.py:14` |
| Semgrep | `security.semgrep.hardcoded-credential-assignment` (project rule) | Error | `app/taskflow/routes.py:14` |
| Semgrep | `security.semgrep.sqlalchemy-text-with-formatting` (project rule) | Error | `app/taskflow/db.py:110` |
| Semgrep | `avoid-sqlalchemy-text` | Error | `app/taskflow/db.py:110` |
| Semgrep | `dockerfile.security.missing-user` | Error | `Dockerfile:39` |
| Trivy fs | `CVE-2018-18074` in `requests` 2.19.1 | High | `app/requirements.txt` |
| Trivy fs | `CVE-2023-32681`, `CVE-2024-35195`, `CVE-2024-47081`, `CVE-2026-25645` | Medium | `app/requirements.txt` |

Each `High` or `Error` finding matches a control that blocked the merge, as section 7.4 of the [test report](../07-test-report.md) shows.

## DefectDojo

DefectDojo was not started on the lab VM for this release: it needs about 2 GB of RAM, and the VM's 4 GB already host the k3d cluster, Argo CD, Kyverno and the ZAP scans. To use it on a larger host:

```bash
tools/defectdojo/start.sh
DD_URL=http://192.168.17.136:8080 DD_PASSWORD='<see .env>' ./scripts/defectdojo-import.sh <run-id>
```

The import uses `reimport-scan`: one `TaskFlow` product, one CI/CD engagement per branch and one test per tool, so importing a blocked run then the fixed run moves the findings to *Mitigated* and gives the time to fix.
