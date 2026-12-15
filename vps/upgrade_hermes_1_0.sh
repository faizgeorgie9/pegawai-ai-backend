#!/usr/bin/env bash
# Sprint 8 (z8xxqwmx2g — P0): Safe Backup, Upgrade to Hermes Agent 1.0, & Compatibility Verifier
#
# Usage (on VPS):
#   bash vps/upgrade_hermes_1_0.sh --backup   # Backup ~/.hermes configs, profiles (.md/.env/config.yaml), systemd unit
#   bash vps/upgrade_hermes_1_0.sh --check    # Verify version, active venv extras (aiohttp/mcp/edge_tts), profiles, health
#   sudo bash vps/upgrade_hermes_1_0.sh --upgrade  # Backup -> upgrade Hermes -> ensure venv extras -> restart -> check
set -euo pipefail

MODE="${1:---check}"
HERMES_USER="${HERMES_USER:-ubuntu}"
HERMES_HOME="${HERMES_HOME:-/home/${HERMES_USER}/.hermes}"
BACKUP_DIR="${BACKUP_DIR:-/home/${HERMES_USER}/backups}"
HERMES_BIN="${HERMES_BIN:-$(sudo -u "$HERMES_USER" bash -lc 'command -v hermes' 2>/dev/null || echo /home/${HERMES_USER}/.local/bin/hermes)}"
UV_BIN="${UV_BIN:-/home/${HERMES_USER}/.local/bin/uv}"

log() { printf '[hermes-1.0] %s\n' "$*"; }

detect_active_venvs() {
    # Hermes gateway may resolve a venv under ~/.hermes/installs/<hash>/environments/<env>/venv
    local found=()
    if [ -d "${HERMES_HOME}/installs" ]; then
        while IFS= read -r py; do
            [ -x "$py" ] && found+=("$py")
        done < <(find "${HERMES_HOME}/installs" -maxdepth 5 -path '*/venv/bin/python' -type f 2>/dev/null | sort)
    fi
    if [ -x "$HERMES_BIN" ]; then
        local shebang_py
        shebang_py="$(head -n 1 "$HERMES_BIN" 2>/dev/null | sed -n 's/^#!//p' | awk '{print $1}')"
        if [ -n "${shebang_py:-}" ] && [ -x "$shebang_py" ]; then
            found+=("$shebang_py")
        fi
    fi
    printf '%s\n' "${found[@]}" | awk '!seen[$0]++'
}

do_backup() {
    local ts archive
    ts="$(date -u +%Y%m%dT%H%M%SZ)"
    mkdir -p "$BACKUP_DIR"
    archive="${BACKUP_DIR}/hermes-backup-${ts}.tar.gz"
    log "Backing up Hermes configs, profiles (.md/.env/config.yaml/skills/hooks), and systemd unit -> ${archive}"

    local targets=()
    for p in "${HERMES_HOME}/config.yaml" "${HERMES_HOME}/.env" "${HERMES_HOME}/profiles" "/etc/systemd/system/hermes-gateway.service"; do
        [ -e "$p" ] && targets+=("$p")
    done

    if [ "${#targets[@]}" -eq 0 ]; then
        log "ERROR: Nothing found to back up under ${HERMES_HOME}" >&2
        exit 1
    fi

    tar --exclude='*/__pycache__' --exclude='*.sqlite-wal' --exclude='*.log' \
        -czf "$archive" "${targets[@]}" 2>/dev/null || tar --exclude='*/__pycache__' -czf "$archive" "${targets[@]}"
    chmod 600 "$archive"
    chown "${HERMES_USER}:${HERMES_USER}" "$archive" 2>/dev/null || true
    log "Backup created: ${archive} ($(du -h "$archive" | awk '{print $1}'))"
}

do_check() {
    echo "=== 1. HERMES VERSION & BINARY ==="
    echo "  HERMES_BIN=${HERMES_BIN}"
    if [ -x "$HERMES_BIN" ]; then
        sudo -u "$HERMES_USER" "$HERMES_BIN" --version 2>&1 || true
    else
        echo "  WARNING: hermes binary not found at ${HERMES_BIN}"
    fi

    echo "=== 2. ACTIVE HERMES VENV EXTRAS (aiohttp, mcp, edge_tts) ==="
    while IFS= read -r py; do
        [ -z "$py" ] && continue
        echo "  venv: $py"
        "$py" -c '
for mod in ("aiohttp", "mcp", "edge_tts"):
    try:
        m = __import__(mod)
        print(f"    OK   {mod} ({getattr(m, \"__version__\", \"installed\")})")
    except Exception as e:
        print(f"    MISS {mod} ({type(e).__name__}: {e})")
'
    done < <(detect_active_venvs)

    echo "=== 3. PROFILE .MD TEMPLATES, CONFIG & DM-ONLY LOCK ==="
    if [ -d "${HERMES_HOME}/profiles" ]; then
        for d in "${HERMES_HOME}/profiles"/*; do
            [ -d "$d" ] || continue
            local slug soul cfg env_f tg_lock tts_ok
            slug="$(basename "$d")"
            soul="missing"; [ -f "$d/SOUL.md" ] && soul="ok"
            cfg="missing"; [ -f "$d/config.yaml" ] && cfg="ok"
            tts_ok="no"; [ -f "$d/config.yaml" ] && grep -q 'provider:.*edge' "$d/config.yaml" && tts_ok="edge"
            tg_lock="n/a"
            env_f="$d/.env"
            if [ -f "$env_f" ] && grep -q '^TELEGRAM_BOT_TOKEN=.\+' "$env_f"; then
                if grep -q '^TELEGRAM_ALLOWED_CHATS=0$' "$env_f"; then
                    tg_lock="dm-only-ok"
                else
                    tg_lock="WARN-group-unlocked"
                fi
            fi
            printf '  %-14s SOUL.md=%-7s config.yaml=%-7s tts=%-4s tg=%s\n' "$slug" "$soul" "$cfg" "$tts_ok" "$tg_lock"
        done
    else
        echo "  WARNING: ${HERMES_HOME}/profiles not found"
    fi

    echo "=== 4. GATEWAY & BFF HEALTH ==="
    for svc in hermes-gateway pegawai-ai-bff nginx postgresql; do
        printf '  %-16s %s\n' "$svc:" "$(systemctl is-active "$svc" 2>/dev/null || echo unknown)"
    done
    printf '  hermes :8642/health -> '
    curl -sS --max-time 4 http://127.0.0.1:8642/health || echo "UNREACHABLE"
    echo ""
    printf '  bff    :8090/api/health -> '
    curl -sS --max-time 5 http://127.0.0.1:8090/api/health || echo "UNREACHABLE"
    echo ""
}

ensure_venv_extras() {
    log "Ensuring aiohttp, mcp, and edge-tts are installed in every active Hermes venv..."
    while IFS= read -r py; do
        [ -z "$py" ] && continue
        local missing
        missing="$("$py" -c '
pkgs = {"aiohttp": "aiohttp", "mcp": "mcp", "edge_tts": "edge-tts"}
miss = []
for mod, pip_name in pkgs.items():
    try:
        __import__(mod)
    except Exception:
        miss.append(pip_name)
print(" ".join(miss))
')"
        if [ -n "$missing" ]; then
            log "Installing missing packages into ${py}: ${missing}"
            if [ -x "$UV_BIN" ]; then
                sudo -u "$HERMES_USER" "$UV_BIN" pip install --python "$py" $missing
            else
                sudo -u "$HERMES_USER" "$py" -m pip install $missing
            fi
        else
            log "All required extras present in ${py}"
        fi
    done < <(detect_active_venvs)
}

do_upgrade() {
    if [ "$(id -u)" -ne 0 ]; then
        echo "ERROR: --upgrade must be run as root (use: sudo bash $0 --upgrade)" >&2
        exit 1
    fi

    do_backup

    log "Stopping hermes-gateway before upgrading runtime..."
    systemctl stop hermes-gateway || true

    log "Upgrading Hermes runtime via 'hermes update --force'..."
    if ! sudo -u "$HERMES_USER" bash -lc "${HERMES_BIN} update --force"; then
        log "WARNING: 'hermes update --force' failed; trying 'hermes update' fallback..."
        sudo -u "$HERMES_USER" bash -lc "${HERMES_BIN} update"
    fi

    ensure_venv_extras

    log "Ensuring per-profile hardening & MCP bridge registration via BFF..."
    if [ -x /home/ubuntu/pegawai-ai/bff/.venv/bin/python ]; then
        sudo -u "$HERMES_USER" bash -lc "cd /home/ubuntu/pegawai-ai/bff && .venv/bin/python -c 'from bff import bridge; bridge.ensure_registered()'" || true
    fi

    log "Starting hermes-gateway and restarting pegawai-ai-bff..."
    systemctl start hermes-gateway
    sleep 5
    systemctl restart pegawai-ai-bff
    sleep 3

    do_check
}

case "$MODE" in
    --backup)  do_backup ;;
    --check)   do_check ;;
    --upgrade) do_upgrade ;;
    *)
        echo "Usage: $0 [--backup | --check | --upgrade]" >&2
        exit 2
        ;;
esac
