#!/usr/bin/env bash
# Reruns the CIS benchmarks of the lab VM and stores the raw reports in docs/evidence/.
#   - Docker Bench (CIS Docker Benchmark) on the Docker host that runs k3d and the CI runner
#   - kube-bench, k3s profile, as a Job inside the k3d cluster (the "host" of the Job is the k3d node)
# Usage, on the VM, from the repository root:  sudo -E bash scripts/cis-benchmarks.sh [suffix]
# RAW=1 runs kube-bench without the k3d node log (shows the false positives of the k3s profile).
# The optional suffix (for example "before") is appended to the report names.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "run as root (sudo -E keeps the user's kubeconfig)" >&2; exit 1; }
cd "$(git rev-parse --show-toplevel 2>/dev/null || pwd)"

SUFFIX="${1:+-$1}"
OUT=docs/evidence
DB_REF=v1.6.1                     # docker-bench-security release
KB_IMAGE=docker.io/aquasec/kube-bench:v0.17.0
KB_BENCH=k3s-cis-1.11
mkdir -p "$OUT"

# ------------------------------------------------------------- Docker Bench
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
git clone -q --depth 1 --branch "$DB_REF" https://github.com/docker/docker-bench-security.git "$WORK/dbs"
(cd "$WORK/dbs" && sh docker-bench-security.sh -b -l "$WORK/docker-bench.log" >/dev/null 2>&1 || true)
# keep only the results (the tool also lists every container and image of the host)
sed -n '/^Section A/,$p' "$WORK/docker-bench.log" > "$OUT/docker-bench$SUFFIX.txt"
grep -E '^\[INFO\] (Checks|Score)' "$OUT/docker-bench$SUFFIX.txt" || true

# ---------------------------------------------------------------- kube-bench
KUBECTL="kubectl"
[ -n "${KUBECONFIG:-}" ] || KUBECTL="kubectl --kubeconfig ${SUDO_USER:+/home/$SUDO_USER}/.kube/config"
$KUBECTL create namespace cis-bench --dry-run=client -o yaml | $KUBECTL apply -f - >/dev/null
$KUBECTL -n cis-bench delete job kube-bench --ignore-not-found >/dev/null
# k3d runs k3s inside a Docker container, without systemd: the k3s profile reads the control plane
# flags with `journalctl -u k3s`, which returns nothing there and turns every flag check into a
# false FAIL. Unless RAW=1, kube-bench gets a stand-in `journalctl` that prints the node's own log
# (the "Running kube-apiserver ..." lines k3s writes at start-up), so the real flags are checked.
NODE=$(docker ps --format '{{.Names}}' | grep -m1 -- '-server-0$')
docker logs "$NODE" 2>&1 | grep -E 'Running (kube-apiserver|kube-controller-manager|kube-scheduler|kube-proxy|kubelet) ' \
  > "$WORK/k3s.log" || true
printf '#!/bin/sh\ncat /opt/k3s-log/k3s.log\n' > "$WORK/journalctl"
$KUBECTL -n cis-bench create configmap k3s-log --from-file="$WORK/k3s.log" --from-file="$WORK/journalctl" \
  --dry-run=client -o yaml | $KUBECTL apply -f - >/dev/null
if [ "${RAW:-0}" = 1 ]; then
  KB_CMD="exec kube-bench run --benchmark $KB_BENCH"
else
  KB_CMD="install -m 0755 /opt/k3s-log/journalctl /usr/local/bin/journalctl && exec kube-bench run --benchmark $KB_BENCH"
fi
cat <<YAML | $KUBECTL apply -f - >/dev/null
apiVersion: batch/v1
kind: Job
metadata: { name: kube-bench, namespace: cis-bench }
spec:
  backoffLimit: 0
  template:
    spec:
      hostPID: true
      restartPolicy: Never
      containers:
        - name: kube-bench
          image: $KB_IMAGE
          command: [sh, -c, "$KB_CMD"]
          volumeMounts:
            - { name: k3s-log, mountPath: /opt/k3s-log, readOnly: true }
            - { name: var-lib-rancher, mountPath: /var/lib/rancher, readOnly: true }
            - { name: etc-rancher, mountPath: /etc/rancher, readOnly: true }
            - { name: var-lib-kubelet, mountPath: /var/lib/kubelet, readOnly: true }
            - { name: var-lib-cni, mountPath: /var/lib/cni, readOnly: true }
            - { name: etc-cni, mountPath: /etc/cni/net.d, readOnly: true }
      volumes:
        - { name: k3s-log, configMap: { name: k3s-log } }
        - { name: var-lib-rancher, hostPath: { path: /var/lib/rancher } }
        - { name: etc-rancher, hostPath: { path: /etc/rancher } }
        - { name: var-lib-kubelet, hostPath: { path: /var/lib/kubelet } }
        - { name: var-lib-cni, hostPath: { path: /var/lib/cni } }
        - { name: etc-cni, hostPath: { path: /var/lib/rancher/k3s/agent/etc/cni/net.d } }
YAML
$KUBECTL -n cis-bench wait --for=condition=complete job/kube-bench --timeout=10m >/dev/null \
  || $KUBECTL -n cis-bench wait --for=condition=failed job/kube-bench --timeout=10s >/dev/null || true
$KUBECTL -n cis-bench logs job/kube-bench > "$OUT/kube-bench-$KB_BENCH$SUFFIX.txt"
$KUBECTL delete namespace cis-bench --wait=false >/dev/null
grep -E 'checks (PASS|FAIL|WARN|INFO)' "$OUT/kube-bench-$KB_BENCH$SUFFIX.txt" | tail -4

# the reports must not name local accounts of the lab machine
sed -i -E "s/(\* Users: ).*/\1<docker group members>/" "$OUT/docker-bench$SUFFIX.txt"
echo "reports written to $OUT/"
