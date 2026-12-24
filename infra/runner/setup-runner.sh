#!/usr/bin/env bash
# Installs a hardened GitHub Actions self-hosted runner on the lab VM.
# Usage (on the VM, as an admin):  sudo ./setup-runner.sh <registration-token>
#   token: gh api -X POST repos/ayaelwadi/projet-cloud-secure-cicd-pipeline/actions/runners/registration-token --jq .token
#
# Hardening (docs/05-cicd-controls.md):
#   - dedicated system user "gh-runner", no sudo, no login shell
#   - only jobs labelled "vm-k3d", which the workflow uses for push-to-main jobs only (never PRs)
#   - Kubernetes access through the "ci-deployer" ServiceAccount (staging only, no production)
#   - runner binary verified against the SHA-256 published by GitHub
#   - workspace wiped before each job (ACTIONS_RUNNER_HOOK_JOB_STARTED)
set -euo pipefail

TOKEN="${1:?registration token required}"
REPO_URL="https://github.com/ayaelwadi/projet-cloud-secure-cicd-pipeline"
RUSER=gh-runner
RHOME=/opt/actions-runner

[ "$(id -u)" -eq 0 ] || { echo "run with sudo"; exit 1; }

# 1. dedicated user (docker group is needed for the ZAP container: accepted, documented risk)
id "$RUSER" >/dev/null 2>&1 || useradd --system --create-home --home-dir /home/$RUSER --shell /usr/sbin/nologin "$RUSER"
usermod -aG docker "$RUSER"
mkdir -p "$RHOME" && chown "$RUSER:$RUSER" "$RHOME"

# 2. download + verify the runner
REL=$(curl -fsSL https://api.github.com/repos/actions/runner/releases/latest)
VER=$(echo "$REL" | jq -r .tag_name | sed 's/^v//')
ASSET="actions-runner-linux-x64-${VER}.tar.gz"
SHA=$(echo "$REL" | jq -r --arg a "$ASSET" '.assets[] | select(.name==$a) | .digest' | sed 's/^sha256://')
curl -fsSL -o "/tmp/$ASSET" "https://github.com/actions/runner/releases/download/v${VER}/${ASSET}"
echo "${SHA}  /tmp/${ASSET}" | sha256sum -c -
sudo -u "$RUSER" tar xzf "/tmp/$ASSET" -C "$RHOME" && rm -f "/tmp/$ASSET"

# 3. least-privilege kubeconfig (ServiceAccount token created by Terraform)
KUBE_SERVER=$(kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}')
CA=$(kubectl -n staging get secret ci-deployer-token -o jsonpath='{.data.ca\.crt}')
SATOKEN=$(kubectl -n staging get secret ci-deployer-token -o jsonpath='{.data.token}' | base64 -d)
install -d -o "$RUSER" -g "$RUSER" -m 700 /home/$RUSER/.kube
cat > /home/$RUSER/.kube/config <<EOF
apiVersion: v1
kind: Config
clusters:
  - name: k3d-devsecops
    cluster: { server: "${KUBE_SERVER}", certificate-authority-data: "${CA}" }
users:
  - name: ci-deployer
    user: { token: "${SATOKEN}" }
contexts:
  - name: ci
    context: { cluster: k3d-devsecops, user: ci-deployer, namespace: staging }
current-context: ci
EOF
chown "$RUSER:$RUSER" /home/$RUSER/.kube/config && chmod 600 /home/$RUSER/.kube/config

# 4. job-start hook: start every job from an empty workspace
cat > "$RHOME/job-started.sh" <<'EOF'
#!/usr/bin/env bash
find "${GITHUB_WORKSPACE:?}" -mindepth 1 -delete 2>/dev/null || true
EOF
chmod 755 "$RHOME/job-started.sh"
echo "ACTIONS_RUNNER_HOOK_JOB_STARTED=$RHOME/job-started.sh" > "$RHOME/.env"
chown "$RUSER:$RUSER" "$RHOME/job-started.sh" "$RHOME/.env"

# 5. register + run as a systemd service under the dedicated user
sudo -u "$RUSER" "$RHOME/config.sh" --unattended --replace \
  --url "$REPO_URL" --token "$TOKEN" --name vm-k3d --labels vm-k3d --work _work
cd "$RHOME" && ./svc.sh install "$RUSER" && ./svc.sh start
echo "runner installed: $(./svc.sh status | grep -m1 Active)"
