# 7. Test report: before and after DevSecOps

This report measures what the pipeline detects, blocks and fixes, as phase 6 of the subject asks. Every figure comes from a real run, either a GitHub Actions run of the repository or a command executed on the `vm-k3d` VM. The Evidence column says where to find it.

## 7.1 Summary

| Indicator | Before | After | Evidence |
|---|---|---|---|
| `CRITICAL` and `HIGH` CVEs in the image | 56, of which 9 fixable, with the `python:3.12-slim` base | 0 across all severities, with an Alpine base pinned by digest | Trivy image, `Image` job |
| Image size | 261 MB | 154 MB | `docker images` |
| 500 errors and XSS found by DAST | 3 errors 500 and 1 stored XSS | 0, only `Low` and `Info` alerts remain | ZAP and application fix, section 7.3 |
| Trapped pull request flaws blocked before merge | Not applicable | 4 out of 4, by 5 controls | [PR #1](https://github.com/zak-li/secure-cicd-pipeline/pull/1), section 7.4 |
| Checkov on Terraform, rendered manifests and the Dockerfile | Not applicable | 184 passed, 0 failed, 1 justified exception | `IaC` job |
| CIS benchmarks, kube-bench and Docker Bench | Not applicable | 63 passed and 1 not applicable for kube-bench, Docker score up from 3 to 30 | [`evidence/`](evidence) |
| Centralisation in DefectDojo | Not applicable | 17 findings imported from 2 runs, no `High` or `Critical` on `main` | [`evidence/defectdojo.md`](evidence/defectdojo.md) |
| Median pipeline duration on a pull request | Not applicable | 1.0 minute, 2.0 at most | [`metrics.py`](../scripts/metrics.py) |
| Median pipeline duration on `main`, up to staging and DAST | Not applicable | 9.1 minutes, 18.8 at most | [`metrics.py`](../scripts/metrics.py) |
| MTTR, from block to green run on the same branch | Not applicable | 6.3 minutes median, over 2 fixes | [`metrics.py`](../scripts/metrics.py) |

## 7.2 Container base image

The measurement was taken with Trivy on the built image, with the same Python dependencies in both cases.

| | `python:3.12-slim`, Debian | `python:3.12-alpine`, pinned by digest |
|---|---|---|
| `CRITICAL` and `HIGH` CVEs | 56, of which 9 with a fix | 0 |
| All severities, final image | Not measured | 0 |
| Size | 261 MB | 154 MB |

The final image is also hardened: it runs as the non-root user `10001`, `pip` and `apk` are removed, dependencies are installed with `--require-hashes` and `--no-deps`, and a `HEALTHCHECK` is declared.

The blocking threshold, which covers fixable `CRITICAL` and `HIGH` CVEs, would have stopped the Debian base because of its 9 fixable CVEs. Rather than piling up exceptions, we changed the base.

## 7.3 DAST and regression tests

ZAP's first run, a baseline followed by an OpenAPI-driven API scan, blocked a `main` run on staging.

| ZAP finding | Cause | Fix |
|---|---|---|
| 500 error on an input containing a NUL byte | `psycopg` rejects `\x00` and raises `DataError` | C0 control characters are rejected with a 400 error, except tab, line feed and carriage return |
| 500 error on an identifier outside the `int4` range | Overflow on the PostgreSQL side | The identifier is bounded by `ID_MAX = 2**31 - 1`, and the route returns 404 beyond it |
| Stored XSS echoed in the JSON | `<`, `>`, `&` and `'` were not escaped | An `HtmlSafeJSONProvider` escapes these characters as Unicode sequences |

The unit tests had missed this, because they only ran on SQLite, which accepts these inputs. The fix was therefore moved as early as possible: the `Lint & unit tests` job also runs pytest against a PostgreSQL 17 service. On the previous code, the 9 new tests fail with PostgreSQL, and they pass after the fix. The project now has 25 test cases, with at least 85% coverage enforced.

After the fix, ZAP only reports `Low` and `Info` alerts, documented in [`rules.tsv`](../security/zap/rules.tsv).

## 7.4 Trapped pull request

The [`demo-vulnerable.sh`](../scripts/demo-vulnerable.sh) script opens a pull request that introduces four classic flaws. The result can be seen on [PR #1](https://github.com/zak-li/secure-cicd-pipeline/pull/1), closed without merging.

| Flaw introduced | Finding and rule | Red control |
|---|---|---|
| SQL injection through an f-string in `text()`, at `db.py:68` | `sqlalchemy-text-with-formatting`, a project rule, `avoid-sqlalchemy-text` and Ruff `S608` | SAST with Semgrep, Lint and tests |
| Hard-coded API key, at `routes.py:13` | Gitleaks `generic-api-key` and `hardcoded-credential-assignment`, a project rule | Secrets with Gitleaks, SAST |
| Vulnerable dependency `requests==2.19.1` | `CVE-2018-18074`, `HIGH`, fixed in 2.20.0 | SCA with Trivy fs |
| `USER` removed from the Dockerfile | Semgrep `dockerfile.security.missing-user` and Trivy `DS-0002`, `HIGH` | SAST, IaC and Dockerfile |

The quality gate turned red with the message "Delivery blocked by", merging became impossible thanks to the `main-protection` ruleset, and no image was pushed or deployed.

## 7.5 Cluster admission

These tests were run with `kubectl apply --dry-run=server` in the `staging` namespace.

| Pod submitted | Result | Layer that rejects it |
|---|---|---|
| Root pod, no `securityContext` | Rejected | Pod Security `restricted`, notably on `allowPrivilegeEscalation` and `capabilities.drop` |
| Compliant pod, image `docker.io/library/nginx:1.27` referenced by tag | Rejected with "untrusted registry" | Kyverno, `pod-supply-chain-and-hardening` |
| Compliant pod, image from the project registry, unsigned digest | Rejected | Kyverno, `verify-image-signature`, which fails closed |
| Compliant pod, image signed by the pipeline | Accepted | None |

The self-hosted runner is restricted too. These results come from `kubectl auth can-i` run as `gh-runner`.

| Action | Allowed |
|---|---|
| Create resources in `staging` | Yes |
| Create resources or read Secrets in `production` | No |
| Create a ClusterRole | No |
| Update the Argo CD Application with `patch`, to refresh it | Yes |
| Delete the Argo CD Application | No |

## 7.6 CIS benchmarks

The full reports are in [`evidence/`](evidence).

| Benchmark | Before | After | Fix |
|---|---|---|---|
| kube-bench, `k3s-cis-1.11` profile | 41 passed, 21 failed, of which 19 false positives | 63 passed, 1 failed and not applicable | Detailed below |
| Docker Bench, CIS Docker, on the VM host | Score of 3 over 117 checks | Score of 30 | [`harden-docker.sh`](../infra/host/harden-docker.sh) |

For kube-bench, the gaps break down as follows.

- `False positives.` The k3s profile reads the API options with `journalctl -u k3s`. In a k3d node, which runs k3s inside Docker without systemd, this command returns nothing. The real options, read from the node log, are compliant: `--anonymous-auth=false`, `--authorization-mode=Node,RBAC`, `NodeRestriction` and `--profiling=false`. The benchmark was rerun with that log provided.
- `Real gap fixed.` Check 1.2.30, `--service-account-extend-token-expiration=false`, was fixed in [`cluster.yaml`](../infra/k3d/cluster.yaml) for any cluster rebuild, and applied to the running cluster.
- `Not applicable.` Check 1.2.26, `--etcd-cafile`, does not apply: the datastore is kine on SQLite, with no etcd.
- `Warnings.` These are mostly manual checks in section 5, on policies. They are covered by Kyverno, Pod Security `restricted`, the NetworkPolicies and the runner's RBAC.

For Docker Bench, the fixes cover `auditd` auditing of the daemon and its files (checks 1.1.3 to 1.1.18), `live-restore` (2.15), disabling `userland-proxy` (2.16) and log rotation. The following risks are accepted, because they come from running k3s inside Docker.

| Check | Reason |
|---|---|
| 2.9 `userns-remap`, 2.14 and 5.26 `no-new-privileges`, 5.5 privileged containers, 4.1 root | The k3d node must be privileged to run k3s. The application pods, on the other hand, are non-root, with no privilege escalation and no capabilities, thanks to the `restricted` profile. |
| 2.12 authorization plugin, 2.13 remote logging | Out of scope for the lab, which has no log collector. Docker access is limited to the `docker` group. |
| 4.5 Docker Content Trust | Replaced by Cosign and Sigstore, verified before deployment and at admission by Kyverno. |
| 5.11, 5.12 and 5.29, node container limits | Limits are set at the Kubernetes level, through ResourceQuota, LimitRange and requests and limits. |
| 1.1.1 dedicated partition | The lab VM has a single LVM partition. |

## 7.7 Incidents caught by the pipeline itself

These cases do not come from the demo: the pipeline found them while it was being built.

| Incident | Observed effect | Fix |
|---|---|---|
| `limits.cpu = 1` quota too low for the extra pod of a rolling update | `helm upgrade --atomic` failed then restored the previous version, and staging kept serving | Quotas revised in Terraform, to 2 CPU and 1536 Mi for staging |
| Liveness probes too strict under ZAP's load | 8 pod restarts | `timeoutSeconds` set to 3 and `failureThreshold` to 5 |
| Dummy key written in plain text in the demo script | Gitleaks blocked the pull request that introduced it | Key generated at runtime and branch history rewritten |
| Gitleaks scanned every branch with `git log --all` | The demo branch blocked unrelated pull requests | Scan limited to the history of the tested commit |
| ZAP image of about 1.6 GB pulled cold over a slow link | The DAST job exceeded its 20-minute timeout, with no release | Pull moved to a separate step with its own timeout, and the image kept cached on the runner |
| ZAP active scan slower on the loaded VM, after a cluster restart | The DAST step was stopped at 20 minutes, with no active scan report | Scan duration bounded in ZAP, to 12 minutes in total and 3 minutes per rule, so the report is always produced |
| Checkov skips `CKV_DOCKER_3` when `FROM` uses an `ARG`, and Hadolint has no rule for a missing `USER` | The IaC job stayed green on a Dockerfile without `USER`, which only Semgrep flagged | A blocking Trivy config check on `DS-0002` added to the IaC job |

## 7.8 Pipeline performance

These figures were produced by `python scripts/metrics.py` on the repository's first 13 runs.

| Job | Median duration of successful runs |
|---|---|
| Staging deployment, on the VM runner | 3.8 minutes |
| Image: build, scan, SBOM and signing | 1.0 minute |
| IaC and Dockerfile | 0.6 minute |
| SAST, Semgrep | 0.6 minute |
| SCA, Trivy fs | 0.4 minute |
| Lint and tests | 0.4 minute |
| Secrets, Gitleaks | 0.3 minute |

The controls that blocked at least one run are Gitleaks 5 times, IaC 3 times, SCA, lint and tests, and SAST twice each, DAST and the staging deployment once each. Out of these 13 runs, 9 were blocked and 4 succeeded, most blocks coming from the trapped pull request and from tuning.

Pull request checks take about a minute, because the jobs run in parallel. The longest part of the `main` pipeline is DAST, since ZAP runs on a VM with only 4 GB of RAM.

## 7.9 Limits of the measurements

There is no measurement of the pipeline before DevSecOps, because the project was built with the pipeline from day one. The comparison therefore covers the artifacts, meaning the image and the application, and the trapped pull request. The history still has few runs, and the MTTR, computed over 2 fixes, is only indicative. Finally, ZAP's duration depends on the VM's memory and on the runner's Docker image cache.
