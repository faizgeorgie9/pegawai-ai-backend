#!/usr/bin/env bash
# Sprint 8 (z8xxqwmx2g): VPS Resource Protection, Swap, Systemd Caps & Latency Benchmark
#
# Usage (on VPS):
#   bash vps/optimize_vps.sh --status     # Read-only RAM/CPU/disk/service snapshot (before/after evidence)
#   sudo bash vps/optimize_vps.sh --apply # Install swap (if missing), sysctl tuning, adaptive systemd caps, journald cap
#   bash vps/optimize_vps.sh --benchmark  # Measure local /health + service RSS memory
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODE="${1:---status}"

print_status() {
    echo "=== TIMESTAMP ==="
    date -Is
    echo "=== UPTIME & LOAD ==="
    uptime
    echo "=== MEMORY & SWAP ==="
    free -h
    swapon --show || true
    echo "=== DISK ==="
    df -h /
    echo "=== JOURNAL DISK USAGE ==="
    journalctl --disk-usage 2>/dev/null || true
    echo "=== SYSTEMD SERVICES & MEMORY ==="
    for svc in pegawai-ai-bff hermes-gateway nginx postgresql; do
        state="$(systemctl is-active "$svc" 2>/dev/null || echo unknown)"
        mem="$(systemctl show -p MemoryCurrent --value "$svc" 2>/dev/null || echo n/a)"
        mmax="$(systemctl show -p MemoryMax --value "$svc" 2>/dev/null || echo n/a)"
        tasks="$(systemctl show -p TasksCurrent --value "$svc" 2>/dev/null || echo n/a)"
        echo "  $svc: state=$state mem_bytes=$mem mem_max=$mmax tasks=$tasks"
    done
    echo "=== TOP 8 PROCESSES BY RSS ==="
    ps -eo pid,user,%cpu,%mem,rss,comm --sort=-rss | head -n 9
    echo "=== RECENT OOM / KERNEL EVENTS ==="
    dmesg -T 2>/dev/null | grep -iE 'oom|killed process|out of memory' | tail -n 10 || echo "  (none or no dmesg perms)"
}

run_benchmark() {
    echo "=== LOCAL BFF /health LATENCY (5 samples) ==="
    for i in 1 2 3 4 5; do
        curl -sS -o /dev/null -w "  sample $i: http=%{http_code} total=%{time_total}s\n" http://127.0.0.1:8090/health || echo "  sample $i: FAILED"
    done
    echo "=== SERVICE RSS SNAPSHOT ==="
    for svc in pegawai-ai-bff hermes-gateway; do
        pid="$(systemctl show -p MainPID --value "$svc" 2>/dev/null || echo 0)"
        if [ "${pid:-0}" -gt 0 ]; then
            ps -p "$pid" -o pid,%cpu,%mem,rss,etime,comm --no-headers || true
        fi
    done
}

apply_hardening() {
    if [ "$(id -u)" -ne 0 ]; then
        echo "ERROR: --apply must be run as root (use: sudo bash $0 --apply)" >&2
        exit 1
    fi

    # 1. Ensure at least 2 GB swapfile exists (prevents instant hard-freeze during transient spikes)
    if ! swapon --show | grep -q '/'; then
        echo "[1/5] Creating 2G swapfile at /swapfile..."
        if [ ! -f /swapfile ]; then
            fallocate -l 2G /swapfile 2>/dev/null || dd if=/dev/zero of=/swapfile bs=1M count=2048 status=progress
            chmod 600 /swapfile
            mkswap /swapfile
        fi
        swapon /swapfile
        if ! grep -q '^/swapfile ' /etc/fstab; then
            echo '/swapfile none swap sw 0 0' >> /etc/fstab
        fi
    else
        echo "[1/5] Swap already active:"
        swapon --show
    fi

    # 2. Kernel VM tuning for low-RAM VPS (gentle swap + retain dentry/inode cache reasonably)
    echo "[2/5] Applying sysctl VM tuning (/etc/sysctl.d/99-pegawai-ai-vm.conf)..."
    cat >/etc/sysctl.d/99-pegawai-ai-vm.conf <<'EOF'
vm.swappiness=20
vm.vfs_cache_pressure=50
vm.overcommit_memory=0
EOF
    sysctl --system >/dev/null

    # 3. Journald cap (max 200M, 14 days) + vacuum existing journals
    echo "[3/5] Applying journald retention cap..."
    mkdir -p /etc/systemd/journald.conf.d
    cp "$SCRIPT_DIR/systemd/journald-limits.conf" /etc/systemd/journald.conf.d/pegawai-ai.conf
    systemctl restart systemd-journald
    journalctl --vacuum-size=200M --vacuum-time=14d || true

    # 4. Adaptive systemd memory/CPU/task caps based on actual VPS RAM
    TOTAL_MB="$(awk '/MemTotal/ {printf "%d", $2/1024}' /proc/meminfo)"
    echo "[4/5] Detected VPS RAM: ${TOTAL_MB} MB — installing adaptive systemd limits..."

    if [ "$TOTAL_MB" -le 2500 ]; then
        BFF_HIGH="320M"; BFF_MAX="512M"
        HERMES_HIGH="900M"; HERMES_MAX="1280M"
    elif [ "$TOTAL_MB" -le 4500 ]; then
        BFF_HIGH="512M"; BFF_MAX="768M"
        HERMES_HIGH="1536M"; HERMES_MAX="2048M"
    else
        BFF_HIGH="768M"; BFF_MAX="1280M"
        HERMES_HIGH="2560M"; HERMES_MAX="3584M"
    fi

    mkdir -p /etc/systemd/system/pegawai-ai-bff.service.d
    cat >/etc/systemd/system/pegawai-ai-bff.service.d/limits.conf <<EOF
[Service]
MemoryAccounting=yes
CPUAccounting=yes
TasksAccounting=yes
MemoryHigh=${BFF_HIGH}
MemoryMax=${BFF_MAX}
CPUQuota=100%
TasksMax=128
OOMScoreAdjust=100
Restart=on-failure
RestartSec=3
EOF

    mkdir -p /etc/systemd/system/hermes-gateway.service.d
    cat >/etc/systemd/system/hermes-gateway.service.d/limits.conf <<EOF
[Service]
MemoryAccounting=yes
CPUAccounting=yes
TasksAccounting=yes
MemoryHigh=${HERMES_HIGH}
MemoryMax=${HERMES_MAX}
CPUQuota=150%
TasksMax=256
OOMScoreAdjust=300
Restart=always
RestartSec=5
EOF

    systemctl daemon-reload
    echo "    Installed BFF limits (${BFF_HIGH}/${BFF_MAX}) and Hermes limits (${HERMES_HIGH}/${HERMES_MAX})."

    # 5. Restart services cleanly & verify health
    echo "[5/5] Restarting hermes-gateway and pegawai-ai-bff..."
    systemctl restart hermes-gateway || true
    sleep 3
    systemctl restart pegawai-ai-bff || true
    sleep 2
    print_status
    run_benchmark
}

case "$MODE" in
    --status)    print_status ;;
    --benchmark) run_benchmark ;;
    --apply)     apply_hardening ;;
    *)
        echo "Usage: $0 [--status | --apply | --benchmark]" >&2
        exit 2
        ;;
esac
