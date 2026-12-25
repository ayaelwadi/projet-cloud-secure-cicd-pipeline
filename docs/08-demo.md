# 8. Demo scenario

This scenario shows, in about fifteen minutes, the path asked for in phase 6 of the subject: a vulnerable commit, a blocked pipeline, a fix, then a successful deployment. It ends with proof that the pipeline protects itself.

## 8.1 Preparation

Before the session, check on the VM that the cluster, the runner and production respond:

```bash
k3d cluster start devsecops && kubectl get pods -A | grep -vE 'Running|Completed'
systemctl status actions.runner.ayaelwadi-projet-cloud-secure-cicd-pipeline.vm-k3d --no-pager | head -3
curl -s http://192.168.17.136:30081/readyz
```

Keep the repository's Actions, Security and Pull requests tabs open, the application in staging and production, and Argo CD, reachable with `kubectl -n argocd port-forward svc/argocd-server 8443:80`.

## 8.2 A vulnerable commit blocks the pipeline

```bash
./scripts/demo-vulnerable.sh
```

The script creates a `demo/vulnerable-<date>` branch, deliberately introduces four classic flaws and opens a pull request.

| Flaw introduced | Control that blocks it |
|---|---|
| SQL search built with an f-string in `text()`, a SQL injection | Semgrep, with the project rule `sqlalchemy-text-with-formatting`, and Ruff `S608` |
| API token hard-coded in the source | Gitleaks `generic-api-key` and Semgrep `hardcoded-credential-assignment` |
| Vulnerable dependency `requests==2.19.1`, a `HIGH` CVE with a fix | Trivy SCA |
| Container running as root, after removing `USER` from the Dockerfile | Semgrep `missing-user` and Trivy config `DS-0002` in the IaC job, then at runtime the `restricted` profile and `runAsNonRoot` |

Show the red pull request, the annotations on the faulty lines, the Security tab, the quality gate summary with its "Delivery blocked by" message, and the merge button blocked by the ruleset. In the real measurement on [PR #6](https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline/pull/6), five controls turned red: Secrets, SAST, SCA, Lint and tests, IaC and Dockerfile, and the image was never built. The details are in the [test report](07-test-report.md).

## 8.3 The fix is delivered

```bash
git switch demo/vulnerable-<date> && git revert --no-edit HEAD && git push
```

The pull request turns green again. After the merge, the `main` run builds the image, signs it and attests its SBOM, deploys it to staging and has ZAP attack it. The quality gate passes, and production waits for approval in the `production` environment, through the *Review deployments* button. Once approved, the CI pushes the promotion commit to `env/production`, and Argo CD syncs production. Show the promoted revision in Argo CD, and the deployment history in GitHub.

## 8.4 The pipeline protects itself

Each command below shows a different protection.

```bash
# An unsigned image is rejected by Kyverno, even for an administrator
kubectl -n production run pirate --image=docker.io/library/nginx:latest

# An image from another registry is rejected, even when referenced by digest
kubectl -n staging run x --image=ghcr.io/someone/else@sha256:0000000000000000000000000000000000000000000000000000000000000000

# Manual drift in production is reverted by Argo CD, which restores 2 replicas
kubectl -n production scale deploy taskflow-app --replicas=0
kubectl -n production get deploy taskflow-app -w

# The CI runner has no rights in production, the answer is no
sudo -u gh-runner kubectl auth can-i create deploy -n production

# Pushing directly to main is rejected by the main-protection ruleset
git push origin HEAD:main

# The origin of a published image is checked with Cosign
cosign verify ghcr.io/ayaelwadi/projet-cloud-secure-cicd-pipeline@<digest> \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline/.github/workflows/devsecops.yml@refs/heads/main
```

The first two commands fail with a Kyverno message naming the rule involved: untrusted registry, missing digest or unsigned image.

## 8.5 Metrics and centralisation

Finish with the numbers. `python scripts/metrics.py` prints the durations, the block rate and the MTTR. In DefectDojo, importing the blocked run then the fixed run moves the findings to the *Mitigated* state. Finally, the [`scorecard.yml`](../.github/workflows/scorecard.yml) workflow publishes the repository's OpenSSF Scorecard assessment.

## 8.6 Fallback plan

If the network or the VM fails, show the backup recording of the demo, the runs already recorded in the Actions tab and the evidence stored in [`evidence/`](evidence).
