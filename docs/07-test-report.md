# 7. Test report: before and after DevSecOps

This report measures what the pipeline detects, blocks and fixes, as phase 6 of the subject asks. Every figure comes from a real run of this repository, either a GitHub Actions run or a command executed on the lab VM (Kali Linux, `192.168.17.136`, k3d cluster `devsecops`). The Evidence column says where to find it. A few historical measurements inherited from the original project are kept for context and marked as such.

## 7.1 Summary

| Indicator | Before | After | Evidence |
|---|---|---|---|
| Fixable `CRITICAL` and `HIGH` CVEs in the image | 4 `HIGH` (busybox, krb5, sqlite) in the pinned base, release blocked | 0 | Trivy image, `Image` job, section 7.2 |
| Application tests | Not applicable | 54 test cases on SQLite and PostgreSQL 17, 98.5% coverage | `Lint & unit tests` job |
| Trapped pull request flaws blocked before merge | Not applicable | 4 out of 4, by 5 controls, image never built | [PR #6](https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline/pull/6), section 7.4 |
| DAST on staging | Not applicable | 0 `HIGH`, 0 `MEDIUM`; 1 `LOW` explained, informational alerts only | `report-zap` artifact, section 7.3 |
| Checkov on Terraform, rendered manifests and the Dockerfile | Not applicable | 200 passed, 0 failed, 1 justified exception | `IaC` job |
| Kubernetes admission | Not applicable | root pod, foreign registry and unsigned image rejected, signed image accepted | Section 7.5 |
| CIS Docker Bench on the VM host | Score 2 over 117 checks | Score 25 (27 before 1.1.5 was dropped, section 7.6) | [`evidence/`](evidence), section 7.6 |
| kube-bench, `k3s-cis-1.11` profile | 35 passed, 21 failed (raw, false positives) | 57 passed, 1 failed and not applicable | [`evidence/`](evidence), section 7.6 |
| Pipeline duration on a pull request | Not applicable | median 2.1 min over 8 runs; trapped PR blocked in 52 s | [`metrics.py`](../scripts/metrics.py), section 7.8 |
| Pipeline duration on `main`, up to staging and DAST | Not applicable | 8 min 20 s up to staging, plus 22 min of DAST on the lab VM; 1 min 34 s from approval to production in sync | Run [51694426635](https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline/actions/runs/51694426635), section 7.8 |

## 7.2 Container image

The image is multi-stage, based on `python:3.12-alpine` pinned by digest. Its hardening: non-root user `10001`, `pip` and `apk` removed from the final image, dependencies installed with `--require-hashes` and `--no-deps`, a `HEALTHCHECK`, and gunicorn started with `--no-control-socket`.

A pinned digest is reproducible, but it ages. When this repository was set up, the base digest inherited from the original project had collected new fixable `HIGH` CVEs, and the `Image` job blocked the release:

| Package | CVE | Fix |
|---|---|---|
| busybox | CVE-2026-124747 | `apk upgrade` in the runtime stage |
| krb5 | CVE-2026-137717, CVE-2026-144713 | newer base digest |
| sqlite | CVE-2026-119586 | `apk upgrade` in the runtime stage |

After the fix, the image has 0 fixable `CRITICAL` or `HIGH` CVEs, and Dependabot proposes new base digests weekly. For context, the original project measured 56 `CRITICAL` and `HIGH` CVEs, 9 of them fixable, with a `python:3.12-slim` Debian base, which is why Alpine was chosen.

## 7.3 DAST and regression tests

On every `main` run, ZAP runs a passive baseline scan and then an active API scan driven by the [OpenAPI contract](../security/zap/openapi.yaml) of TaskFlow, which covers every route, including `PATCH` and `/api/stats`.

Results of the `main` run [51694426635](https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline/actions/runs/51694426635), on the TaskFlow release deployed to staging (reports in the `report-zap` artifact, HTML, JSON and XML):

| Scan | High | Medium | Low | Informational |
|---|---|---|---|---|
| Baseline, passive, whole site | 0 | 0 | 0 | 3 |
| API, active, driven by the OpenAPI contract | 0 | 0 | 1 | 2 |

| Alert | Risk | Analysis |
|---|---|---|
| Unexpected Content-Type was returned (100001), 5 instances | Low | All on `/`, with or without a query string: the API scan also requests the site root, which serves the TaskFlow HTML page instead of JSON. Expected, no change. |
| A Client Error response code was returned (100000), 132 instances | Informational | The active rules send malformed identifiers, bodies and parameters: the API answers with 404 (104), 405 (16), 400 (11) or 401 (1), and never with a 5xx error. This is the expected result. |
| Non-Storable Content (10049) | Informational | API responses are not cacheable on purpose. |
| Information Disclosure, Suspicious Comments (10027) | Informational | The word "User" in a comment of `app.js` that explains why user content is only rendered with `textContent`. No information leak. |
| Modern Web Application (10109) | Informational | The UI is a JavaScript page; informs the scanner, not a flaw. |

The security headers checked by the baseline scan (`Content-Security-Policy` with `default-src 'none'`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`) raise no alert. The rules that would fail the job are listed in [`rules.tsv`](../security/zap/rules.tsv).

The regression tests written after the original project's first ZAP findings were kept and adapted to TaskFlow: a NUL byte or another C0 control character returns 400 instead of a PostgreSQL error 500, an identifier above `ID_MAX = 2**31 - 1` returns 404 instead of an `int4` overflow, and `<`, `>`, `&` and `'` are escaped as Unicode sequences in the JSON. They run on PostgreSQL 17 in the `Lint & unit tests` job, since SQLite accepts these inputs and would hide the bugs.

## 7.4 Trapped pull request

The [`demo-vulnerable.sh`](../scripts/demo-vulnerable.sh) script opens a pull request that introduces four classic flaws into TaskFlow. The result can be seen on [PR #6](https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline/pull/6), closed without merging.

| Flaw introduced | Finding and rule | Red control |
|---|---|---|
| SQL injection through an f-string in `text()`, at `db.py:110` | `sqlalchemy-text-with-formatting`, a project rule, `avoid-sqlalchemy-text` and Ruff `S608` | SAST with Semgrep, Lint and tests |
| Hard-coded API key, at `routes.py:14` | Gitleaks `generic-api-key` and `hardcoded-credential-assignment`, a project rule | Secrets with Gitleaks, SAST |
| Vulnerable dependency `requests==2.19.1` | `CVE-2018-18074`, `HIGH`, fixed in 2.20.0, plus 4 `MEDIUM` CVEs | SCA with Trivy fs |
| `USER` removed from the Dockerfile | Semgrep `dockerfile.security.missing-user` and Trivy config `DS-0002`, `HIGH` | SAST, IaC and Dockerfile |

The quality gate turned red with the message "Delivery blocked by: secrets, lint-test, sast, sca, iac", merging was impossible because of the `main-protection` ruleset, and the image was never built, pushed or deployed. Every finding also appears in the Security tab and as an annotation on the faulty line.

## 7.5 Cluster admission

These tests were run with `kubectl apply --dry-run=server` in the `staging` namespace of the lab cluster.

| Pod submitted | Result | Layer that rejects it |
|---|---|---|
| Root pod, no `securityContext` | Rejected | Pod Security `restricted`: `allowPrivilegeEscalation`, `capabilities.drop` |
| Compliant pod, image `docker.io/library/nginx:1.27` referenced by tag | Rejected with "untrusted registry" | Kyverno, `pod-supply-chain-and-hardening` |
| Compliant pod, image from the project registry, unsigned digest | Rejected | Kyverno, `verify-image-signature`, which fails closed |
| Compliant pod, image signed by the pipeline | Accepted | None |

The self-hosted runner is restricted too. These results come from `kubectl auth can-i` run as `gh-runner`.

| Action | Allowed |
|---|---|
| Create a Deployment in `staging` | Yes |
| Create a Deployment in `production` | No |
| Read Secrets in `production` | No |
| Create a ClusterRole | No |
| Update the Argo CD Application with `patch`, to refresh it | Yes |
| Delete the Argo CD Application | No |

## 7.6 CIS benchmarks

The benchmarks are rerun with [`scripts/cis-benchmarks.sh`](../scripts/cis-benchmarks.sh), which stores the raw reports in [`evidence/`](evidence).

| Benchmark | Before | After | Report |
|---|---|---|---|
| Docker Bench, CIS Docker Benchmark, on the VM host | Score 2 over 117 checks | Score 25 (27 with check 1.1.5, accepted risk below) | [before](evidence/docker-bench-before.txt), [after](evidence/docker-bench.txt) |
| kube-bench, `k3s-cis-1.11` profile | 35 passed, 21 failed, 62 warnings | 57 passed, 1 failed, 60 warnings | [raw](evidence/kube-bench-k3s-cis-1.11-raw.txt), [with the node log](evidence/kube-bench-k3s-cis-1.11.txt) |

For Docker Bench, [`harden-docker.sh`](../infra/host/harden-docker.sh) enables `auditd` auditing of the daemon, its configuration, sockets and runtimes (checks 1.1.3 to 1.1.18, except 1.1.5), `live-restore` (2.15), disables `icc` on the default bridge and `userland-proxy` (2.16), and rotates the logs. The following risks are accepted, because they come from running k3s inside Docker.

| Check | Reason |
|---|---|
| 2.9 `userns-remap`, 2.14 and 5.26 `no-new-privileges`, 5.5 privileged containers, 4.1 root | The k3d node must be privileged to run k3s. The application pods, on the other hand, are non-root, with no privilege escalation and no capabilities, thanks to the `restricted` profile. |
| 2.12 authorization plugin, 2.13 remote logging | Out of scope for the lab, which has no log collector. Docker access is limited to the `docker` group. |
| 4.5 Docker Content Trust | Replaced by Cosign and Sigstore, verified before deployment and at admission by Kyverno. |
| 5.11, 5.12 and 5.29, node container limits | Limits are set at the Kubernetes level, through ResourceQuota, LimitRange and requests and limits. |
| 1.1.1 dedicated partition | The lab VM has a single partition. |
| 1.1.5 auditing of `/var/lib/docker` | k3s runs inside Docker, so a recursive watch on the Docker data directory audits every file access of the whole cluster: about 6,500 events in two minutes, mostly from k3s, which saturated the 2-vCPU VM during a ZAP scan. The daemon, its configuration, sockets and runtimes stay audited. |

For kube-bench, the gaps break down as follows.

- `False positives.` The k3s profile reads the control plane flags with `journalctl -u k3s`. In a k3d node, which runs k3s inside Docker without systemd, this command returns nothing, so 21 flag checks fail. The script gives kube-bench a stand-in `journalctl` that prints the node's own start-up log, where k3s writes the real flags: `--anonymous-auth=false`, `--authorization-mode=Node,RBAC`, `NodeRestriction`, `--profiling=false`, strong TLS ciphers and `--service-account-extend-token-expiration=false`, the last one set in [`cluster.yaml`](../infra/k3d/cluster.yaml).
- `Not applicable.` Check 1.2.26, `--etcd-cafile`, does not apply: the datastore is kine on SQLite, with no etcd.
- `Warnings.` These are mostly manual checks in section 5, on policies. They are covered by Kyverno, Pod Security `restricted`, the NetworkPolicies and the runner's RBAC.

## 7.7 Incidents caught while setting up this repository

These cases do not come from the demo: they happened while the pipeline was moved to this repository and environment, and while the demo application was replaced by TaskFlow. Each time, a control stopped the problem before production.

| Incident | Observed effect | Fix |
|---|---|---|
| Two gunicorn workers created the schema at the same time | Unique constraint error on the first start | Schema creation under `pg_advisory_xact_lock`, concurrent start-up test on PostgreSQL |
| New fixable `HIGH` CVEs in the pinned base image | The `Image` job blocked the release | New base digest and `apk upgrade`, section 7.2 |
| Kyverno pre-install hook timed out on slow image pulls | `terraform apply` failed | Images pre-pulled and imported into k3d, then applied again |
| Runner service `PATH` without `/usr/local/bin` | Self-hosted jobs could not find `kubectl` and `helm` | Runner `.path` file fixed |
| ZAP image of about 2.3 GB on a slow link | Pull timeout, then an artifact upload timeout | Image cached on the runner, pull in its own step, job rerun |
| First TaskFlow deployment: postgres killed by its liveness probe during `initdb` on the loaded VM | `helm --atomic` rolled staging back, the quality gate blocked the promotion, production was not touched | Postgres `startupProbe`, application start-up window sized above its database wait, Helm timeout raised to 8 minutes |
| gunicorn 27 control socket on a read-only root filesystem | Error at every start | `--no-control-socket` |
| `main-protection` requires signed commits | Merge refused for an unsigned commit | GitHub-verified commits; local SSH signing in the [developer guide](06-developer-guide.md) |
| Argo CD app rename: the AppProject was deleted before its Application | Application stuck on its finalizer | Finalizer removed and old resources deleted by hand; lesson: keep the project's lifecycle separate from the applications' |
| CIS audit rule on `/var/lib/docker` (1.1.5) on a host running k3s in Docker, plus the Kali kernel's memory statistics (`damon_stat`) and aggressive compaction under ZAP's memory pressure | k3d node NotReady during the active scan, ZAP ended in a scan error, the quality gate blocked the promotion | Rule 1.1.5 removed and documented as an accepted risk; [`tune-lab-vm.sh`](../infra/host/tune-lab-vm.sh) disables `damon_stat`, sets transparent hugepages to `madvise` and turns proactive compaction off; Docker Desktop stopped on the workstation to give the VM its RAM back |
| ZAP container with no memory cap on the 4 GB VM: its JVM heap was sized from the host RAM, the VM ran out of swap and the self-hosted runner stopped responding; cancelling the job left the container running | DAST cancelled at its timeout in run [51733632745](https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline/actions/runs/51733632745), the quality gate blocked the promotion, production kept the previous release | ZAP containers capped (1280 MB of RAM without swap, 1.5 CPU), JVM heap fixed at 768 MB, containers named and removed before the scan and in an `always()` step |
| pre-commit `check-yaml` parsed the Argo CD Helm templates | Local commit refused | Exclusion extended to `deploy/argocd/templates/` |
| kube-bench in k3d | 21 false failures | Node log given to kube-bench, section 7.6 |

## 7.8 Pipeline performance

These figures were produced by `python scripts/metrics.py ayaelwadi/projet-cloud-secure-cicd-pipeline`.

Runs analysed: 12 (6 succeeded, 6 failed or blocked). Every failure is a control doing its job: the two trapped pull requests, two runs of the first fix pull request (blocked by the image scan, then by the tests), the first TaskFlow release stopped at staging, and an older `main` run inherited from the original project.

| Pipeline | Runs | Median duration | Max duration |
|---|---|---|---|
| Pull request | 8 | 2.1 min | 2.5 min |
| `main` | 4 | 35.9 min | 131.5 min |

| Job | Median duration (successful runs) |
|---|---|
| DAST (OWASP ZAP) | 18.0 min |
| Deploy staging | 5.7 min |
| Verify production (Argo CD sync) | 2.1 min |
| Image (build, scan, SBOM, sign) | 1.2 min |
| IaC & Dockerfile (Checkov, Hadolint) | 0.8 min |
| SAST (Semgrep) | 0.6 min |
| Lint & unit tests | 0.5 min |
| SCA (Trivy fs) | 0.5 min |
| Secrets (Gitleaks) | 0.3 min |
| Promote to production (GitOps) | 0.1 min |
| Quality gate | 0.1 min |

| Blocking control | Runs blocked |
|---|---|
| Image (build, scan, SBOM, sign) | 3 |
| SAST (Semgrep) | 2 |
| IaC & Dockerfile (Checkov, Hadolint) | 2 |
| SCA (Trivy fs) | 2 |
| Lint & unit tests | 2 |
| Secrets (Gitleaks) | 2 |
| Deploy staging | 1 |

MTTR, from a blocked run to the next green run on the same branch: median 95.2 min over 3 fixes.

The `main` durations given by the script include the wait for the human approval of the `production` environment: for the maximum, the approval came two hours after the quality gate. The job timestamps of the run [51694426635](https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline/actions/runs/51694426635), which released TaskFlow to production, give the real critical path:

| Step | Time from the push |
|---|---|
| Five parallel controls finished (Gitleaks, lint and tests, Semgrep, Trivy fs, Checkov and Hadolint) | 55 s |
| Image built, scanned, SBOM generated, signed, provenance attested | 2 min 19 s |
| Staging deployed with Helm `--atomic` | 8 min 20 s |
| DAST, baseline and API scans | +22 min 18 s |
| From the production approval to the Argo CD application in sync and healthy | 1 min 34 s |

Pull request checks are fast because the jobs run in parallel on hosted runners: the trapped pull request was blocked 52 seconds after it was opened. The longest part of the `main` pipeline is DAST, since ZAP runs on a VM with only 4 GB of RAM and 2 vCPUs that also hosts the cluster. The first attempt of this run ended in a ZAP scan error, caused by the saturation described in section 7.7; it was rerun after the fix.

## 7.9 Limits of the measurements

There is no measurement of the pipeline before DevSecOps, because the project was built with the pipeline from day one. The comparison therefore covers the artifacts, meaning the image and the application, the trapped pull request and the CIS benchmarks. The history of this repository still has few runs, so the durations, block rates and MTTR are only indicative. Finally, ZAP's duration depends on the VM's memory and on the runner's Docker image cache.
