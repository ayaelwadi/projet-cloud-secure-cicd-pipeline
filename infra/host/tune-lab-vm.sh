#!/usr/bin/env bash
# Kernel memory tuning of the small lab VM (2 vCPU, 4 GB) that hosts k3d, the CI runner and ZAP.
# Idempotent, persistent across reboots. Run as root:  sudo bash infra/host/tune-lab-vm.sh
#
# Observed on the Kali 6.19 kernel during a ZAP active scan: ~80 % of the CPU in system time,
# spent in memory compaction (kcompactd) and in DAMON statistics (kdamond); the k3d node went
# NotReady and the staging app stopped answering, so the DAST job ended in a scan error.
#   - damon_stat: kernel memory-access statistics, enabled by default, not needed here
#   - transparent hugepages "always" + proactive compaction: constant compaction under pressure
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "run as root" >&2; exit 1; }

cat > /etc/sysctl.d/90-lab-vm.conf <<'CONF'
# lab VM: no proactive memory compaction (see infra/host/tune-lab-vm.sh)
vm.compaction_proactiveness = 0
CONF
sysctl -q -p /etc/sysctl.d/90-lab-vm.conf

cat > /etc/tmpfiles.d/lab-vm.conf <<'CONF'
# lab VM (see infra/host/tune-lab-vm.sh)
w /sys/kernel/mm/transparent_hugepage/enabled - - - - madvise
w /sys/kernel/mm/transparent_hugepage/defrag  - - - - defer+madvise
w- /sys/module/damon_stat/parameters/enabled  - - - - N
CONF
systemd-tmpfiles --create /etc/tmpfiles.d/lab-vm.conf 2>/dev/null || true

echo "THP: $(cat /sys/kernel/mm/transparent_hugepage/enabled)"
echo "damon_stat: $(cat /sys/module/damon_stat/parameters/enabled 2>/dev/null || echo absent)"
