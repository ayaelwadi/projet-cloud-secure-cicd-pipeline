#!/usr/bin/env bash
# Reruns the CIS benchmarks of the lab VM and stores the raw reports in docs/evidence/.
#   - Docker Bench (CIS Docker Benchmark) on the Docker host that runs k3d and the CI runner
#   - kube-bench, k3s profile, as a Job inside the k3d cluster (the "host" of the Job is the k3d node)
# Usage, on the VM, from the repository root:  sudo -E bash scripts/cis-benchmarks.sh [suffix]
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
          command: [kube-bench, run, --benchmark, $KB_BENCH]
          volumeMounts:
            - { name: var-lib-rancher, mountPath: /var/lib/rancher, readOnly: true }
            - { name: etc-rancher, mountPath: /etc/rancher, readOnly: true }
            - { name: var-lib-kubelet, mountPath: /var/lib/kubelet, readOnly: true }
            - { name: var-lib-cni, mountPath: /var/lib/cni, readOnly: true }
            - { name: etc-cni, mountPath: /etc/cni/net.d, readOnly: true }
      volumes:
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
