#!/usr/bin/env bash
# CIS Docker Benchmark hardening of the lab VM (Docker host of the k3d cluster and of the runner).
# Idempotent. Run as root:  sudo bash infra/host/harden-docker.sh
# Verify with docker-bench-security (see docs/07-rapport-tests.md).
#
# Deliberately NOT applied (incompatible with k3s-in-Docker, documented as accepted risks):
#   2.9 userns-remap and 2.14 no-new-privileges (the k3d node must run privileged),
#   2.12 authorization plugin, 2.13 remote logging (no log collector in this lab).
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "run as root" >&2; exit 1; }

# --- 2.x daemon configuration
install -d -m 0755 /etc/docker
cat > /etc/docker/daemon.json <<'JSON'
{
  "icc": false,
  "live-restore": true,
  "userland-proxy": false,
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "3" }
}
JSON
chmod 0644 /etc/docker/daemon.json

# --- 1.1.x audit rules for the Docker daemon, its files and runtimes
export DEBIAN_FRONTEND=noninteractive
dpkg -s auditd >/dev/null 2>&1 || apt-get install -y -qq auditd >/dev/null
cat > /etc/audit/rules.d/docker.rules <<'RULES'
-w /usr/bin/dockerd -k docker
-w /run/containerd -k docker
-w /var/lib/docker -k docker
-w /etc/docker -k docker
-w /lib/systemd/system/docker.service -k docker
-w /lib/systemd/system/docker.socket -k docker
-w /run/containerd/containerd.sock -k docker
-w /etc/default/docker -k docker
-w /etc/docker/daemon.json -k docker
-w /usr/bin/containerd -k docker
-w /usr/bin/containerd-shim-runc-v2 -k docker
-w /usr/bin/runc -k docker
RULES
augenrules --load >/dev/null
systemctl enable --now auditd >/dev/null

# --- apply (live-restore keeps running containers up across later daemon restarts)
dockerd --validate --config-file /etc/docker/daemon.json
systemctl restart docker
echo "docker hardened"
