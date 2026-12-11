#!/usr/bin/env bash
# Optimisasi VPS Pegawai AI: hemat RAM, bersihkan storage, aktifkan swap, dan batasi journald.
# Default: --dry-run (hanya menampilkan rencana tanpa mengubah sistem).
# Jalankan di VPS dengan: sudo bash optimize_vps.sh --apply

set -euo pipefail

MODE="dry-run"
if [ "${1:-}" = "--apply" ]; then
    MODE="apply"
elif [ "${1:-}" != "" ] && [ "${1:-}" != "--dry-run" ]; then
    echo "Pemakaian: $0 [--dry-run | --apply]"
    exit 2
fi

log() { printf '[%s] %s\n' "$MODE" "$*"; }
run() {
    if [ "$MODE" = "apply" ]; then
        "$@"
    else
        echo "    akan menjalankan: $*"
    fi
}

if [ "$MODE" = "apply" ] && [ "$(id -u)" -ne 0 ]; then
    echo "GAGAL: --apply harus dijalankan dengan sudo atau sebagai root."
    exit 1
fi

UNIT_FILE="/etc/systemd/system/pegawai-ai-bff.service"
OLD_EXEC="/home/ubuntu/.local/bin/uv run uvicorn bff.main:app --host 127.0.0.1 --port 8090"
NEW_EXEC="/home/ubuntu/pegawai-ai/bff/.venv/bin/uvicorn bff.main:app --host 127.0.0.1 --port 8090"

log "1/4 Hapus wrapper uv pada pegawai-ai-bff.service (~36 MB RAM)"
if [ -f "$UNIT_FILE" ] && grep -Fq "$OLD_EXEC" "$UNIT_FILE"; then
    if [ "$MODE" = "apply" ]; then
        cp -a "$UNIT_FILE" "${UNIT_FILE}.bak-$(date -u +%Y%m%dT%H%M%SZ)"
        sed -i "s|$OLD_EXEC|$NEW_EXEC|" "$UNIT_FILE"
        systemctl daemon-reload
        systemctl restart pegawai-ai-bff
    else
        echo "    akan mengubah ExecStart di $UNIT_FILE -> $NEW_EXEC"
        echo "    akan menjalankan: systemctl daemon-reload && systemctl restart pegawai-ai-bff"
    fi
else
    log "    sudah memakai uvicorn langsung atau unit tidak ditemukan, dilewati"
fi

log "2/4 Batasi ukuran systemd-journald (hemat ~200 MB RAM dan ~450 MB disk)"
JCONF_DIR="/etc/systemd/journald.conf.d"
JCONF="$JCONF_DIR/pegawai-ai.conf"
if [ "$MODE" = "apply" ]; then
    mkdir -p "$JCONF_DIR"
    cat > "$JCONF" <<'EOF'
[Journal]
SystemMaxUse=100M
RuntimeMaxUse=50M
EOF
    systemctl restart systemd-journald
    journalctl --vacuum-size=100M
else
    echo "    akan menulis $JCONF (SystemMaxUse=100M, RuntimeMaxUse=50M)"
    echo "    akan menjalankan: systemctl restart systemd-journald && journalctl --vacuum-size=100M"
fi

log "3/4 Siapkan 2 GB swapfile (vm.swappiness=10) bila belum ada swap"
if [ -z "$(swapon --show --noheadings 2>/dev/null || true)" ]; then
    if [ "$MODE" = "apply" ]; then
        if [ ! -f /swapfile ]; then
            fallocate -l 2G /swapfile
            chmod 600 /swapfile
            mkswap /swapfile
        fi
        swapon /swapfile
        if ! grep -q '^/swapfile ' /etc/fstab; then
            echo '/swapfile none swap sw 0 0' >> /etc/fstab
        fi
        echo 'vm.swappiness=10' > /etc/sysctl.d/99-pegawai-ai.conf
        sysctl -p /etc/sysctl.d/99-pegawai-ai.conf
    else
        echo "    akan membuat /swapfile (2G), mengaktifkan swapon, menulis /etc/fstab dan vm.swappiness=10"
    fi
else
    log "    swap sudah aktif, dilewati"
fi

log "4/4 Bersihkan cache uv Hermes dan image/builder Docker tak terpakai"
# Not `rm -rf`: the running Hermes gateway loads packages straight from this cache (archive-v0), so wiping it would
# break imports it has not made yet. `uv cache prune` drops only entries nothing in the cache index refers to.
if [ -d /home/ubuntu/.hermes/cache/uv ] && [ -x /home/ubuntu/.local/bin/uv ]; then
    run sudo -u ubuntu env UV_CACHE_DIR=/home/ubuntu/.hermes/cache/uv /home/ubuntu/.local/bin/uv cache prune
fi
if command -v docker >/dev/null 2>&1; then
    run docker image prune -f
    run docker builder prune -f
fi

log "Selesai."
