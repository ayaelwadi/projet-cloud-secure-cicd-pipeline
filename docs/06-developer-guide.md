# 6. Developer guide

This guide explains how to contribute without breaking the pipeline, and what to do when it blocks you. It assumes a Linux or macOS machine with Git, Python 3.12 and the `gh` CLI.

## 6.1 Setup

Clone the repository, install the local guardrails and the application, then run the tests:

```bash
git clone https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline.git && cd projet-cloud-secure-cicd-pipeline
pip install pre-commit && pre-commit install
cd app
python3.12 -m venv .venv && . .venv/bin/activate
pip install --require-hashes --no-deps -r requirements.txt
pip install --require-hashes --no-deps -r requirements-dev.txt
pytest
```

The hooks in [`.pre-commit-config.yaml`](../.pre-commit-config.yaml) then run Gitleaks, Ruff, Hadolint and YAML validation on every commit. `pytest` requires at least 85% coverage.

Commits on `main` must be signed. Create an SSH key dedicated to signing and register it on your account:

```bash
ssh-keygen -t ed25519 -C "<GitHub email> (git signing)" -f ~/.ssh/id_ed25519_git_signing
git config gpg.format ssh
git config user.signingkey ~/.ssh/id_ed25519_git_signing.pub
git config commit.gpgsign true
gh auth refresh -s admin:ssh_signing_key
gh ssh-key add ~/.ssh/id_ed25519_git_signing.pub --type signing --title "git signing"
```

To run the application locally, on an in-memory SQLite database, at `http://127.0.0.1:5000`:

```bash
cd app && flask --app taskflow.wsgi run
```

## 6.2 Workflow

The project follows trunk-based development.

- `Branch.` Start from `main` with a short-lived branch, for example `git switch -c feat/my-feature`.
- `Commits.` Commit small and often. The pre-commit hooks check secrets and style locally.
- `Pull request.` Push, then open a pull request against `main`. The checks take 5 to 8 minutes, and their findings appear as annotations on the pull request and in the Security tab.
- `Merge.` Fix until everything is green, then squash merge. The branch is deleted automatically.
- `Release.` The merge triggers the rest: signed image, staging, DAST, quality gate, approval, GitOps promotion and production.

`main` is protected: you cannot push to it directly, rewrite its history or merge with a red check.

## 6.3 Secure coding rules

| Do | Avoid |
|---|---|
| Write SQL with SQLAlchemy, through `select()` and `insert()`, or with `text(":p").bindparams(p=value)` | Building SQL with an f-string or concatenation, caught by the Semgrep rule `sqlalchemy-text-with-formatting` |
| Compare tokens with `hmac.compare_digest` | Writing `token == expected`, caught by the `non-constant-time-token-compare` rule |
| Read secrets with `_secret("NAME")`, from the mounted file `NAME_FILE` | Hard-coding a secret, putting it in a manifest environment variable or in a realistic test |
| Validate the type and length of every input | Trusting the client |
| Insert user content with `textContent` in the interface | Using `innerHTML` or inline scripts, blocked by the CSP |
| Return generic JSON errors | Exposing stack traces or enabling `debug=True`, caught by the `flask-debug-enabled` rule |

## 6.4 Adding or updating a dependency

Dependencies are pinned with their hashes, which protects against package substitution:

```bash
cd app
echo "new-package==1.2.3" >> requirements.in
pipx run --spec pip-tools pip-compile --generate-hashes --strip-extras --allow-unsafe \
     -o requirements.txt requirements.in
```

Then check the licence, following section 4.4 of the [security policy](04-security-policy.md). Dependabot proposes updates every week, with a 7-day delay after their release.

## 6.5 When the pipeline blocks

| Red job | Where to look | What to do |
|---|---|---|
| Secrets, Gitleaks | Pull request annotation, Security tab, `gitleaks` category | Revoke a real secret immediately, since it is already in the history, then rewrite the branch history. For a proven false positive, add the fingerprint to `.gitleaksignore` and justify it in the pull request. |
| Lint and tests | Job log | Run `ruff check --fix .` then `ruff format .`, fix the test, and add tests if coverage drops below 85%. |
| SAST, Semgrep | `::error` annotations on the line | Fix the code. For a false positive, add `# nosemgrep: <rule-id>` with a justification, which `CODEOWNERS` will review. |
| SCA or image, Trivy | `report-trivy-*` artifact, Security tab | Bump the fixed version of the dependency or the base image digest. An accepted risk goes, dated, into [`trivy-ignore.yaml`](../security/trivy-ignore.yaml). |
| Licence | Table in the job log | Replace the dependency with the forbidden licence. |
| IaC, Checkov or Hadolint | Job log | Fix the manifest or the Dockerfile. A justified exception is declared with the `checkov.io/skipN` annotation on the resource. |
| Staging deployment | Helm log | Rollback is automatic thanks to `--atomic`. If Kyverno rejects the release, the message names the rule: signature, digest, resources or root filesystem. |
| DAST, ZAP | `report-zap` artifact, with `baseline.html` and `api.html` | Fix the header or the flaw. For a false positive, add `IGNORE` and the reason in [`rules.tsv`](../security/zap/rules.tsv). |

## 6.6 Verifying a published image

The digest is shown in the `Image` job and in the Packages tab:

```bash
DIGEST=sha256:<digest>
cosign verify ghcr.io/ayaelwadi/projet-cloud-secure-cicd-pipeline@$DIGEST \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline/.github/workflows/devsecops.yml@refs/heads/main
cosign download attestation ghcr.io/ayaelwadi/projet-cloud-secure-cicd-pipeline@$DIGEST | jq -r .payload | base64 -d | jq .predicateType
```

## 6.7 Accessing the VM environments

| Environment | Address | Useful command |
|---|---|---|
| Staging | <http://192.168.17.136:30080> | `kubectl -n staging get pods` |
| Production | <http://192.168.17.136:30081> | `kubectl -n production get pods` |
| Argo CD | `kubectl -n argocd port-forward svc/argocd-server 8443:80`, then <http://127.0.0.1:8443> | `kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' \| base64 -d` for the password |
| DefectDojo | Started on demand from [`tools/defectdojo/`](../tools/defectdojo) | See its [README](../tools/defectdojo/README.md) |
