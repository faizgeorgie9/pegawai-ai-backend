# Sprint 8 — Audit Fitur Hermes Agent 1.0 & Rencana Upgrade (`z8xxqwmx2g` — P0)

**Tanggal Audit:** 15 Desember 2026  
**Target Rilis:** Hermes Agent `v1.0.0` (*"The Olympus Release"*, dirilis Nous Research 8 Desember 2026)  
**Scope:** Audit fitur baru v1.0, matriks kompatibilitas dengan BFF/template `.md`/channel Pegawai AI, mitigasi risiko upgrade, dan SOP backup + rollback di VPS (`139.190.107.151`).

---

## 1. Ringkasan Fitur Baru Hermes Agent 1.0 & Rekomendasi untuk Pegawai AI

| Fitur Baru Hermes 1.0 | Penjelasan Singkat | Rekomendasi untuk Pegawai AI | Dampak ke Backend / VPS |
| --- | --- | --- | --- |
| **Prompt Caching Otomatis (`prompt_caching.cache_ttl: auto`) + Proactive Compaction** | TTL adaptif (1 jam untuk chat interaktif manusia, 5 menit untuk cron/one-shot), auto-compaction sebelum cache kedaluwarsa, berbagi cache antar subagent (~15% hemat biaya API). | **ADOPSI LANGSUNG (P0)** | Menurunkan biaya token bulanan (`costs.month`) pada chat CS & grup marketing tanpa ubah kode BFF. |
| **Graceful Update / Idle Restart (`hermes update`)** | Update & restart menunggu sampai run aktif selesai (tidak memotong run tengah jalan; gunakan `--force` bila darurat). | **ADOPSI (P1)** | Mengurangi run `interrupted` saat maintenance VPS. |
| **CLI `hermes config migrate` & Pemisahan `config.yaml` / `.env`** | Menyuntikkan parameter baru v1.0 secara aman ke `config.yaml`, sementara rahasia tetap terisolasi di `.env`. | **ADOPSI (P1)** | Selaras dengan arsitektur BFF kita (`harden.py` → `config.yaml`, `ai_accounts.py`/`bot_channels.py` → `.env`). |
| **Resilient Subagents (`delegation.auto_resume`)** | Subagent otomatis melanjutkan tugas setelah restart/limit. | **TUNDA / TETAP DENY** | `delegation` dan `cronjob` sengaja tetap di `harden.DENY` agar run yang dihentikan user tidak meninggalkan proses latar belakang pemakan kuota/RAM VPS. |
| **Always-On Login Autostart & Permissioned Desktop Remote Control** | Autostart di mesin desktop & izin remote terminal/file. | **NONAKTIFKAN DI VPS** | VPS dikelola via `systemd` (`hermes-gateway.service` + `MemoryMax`). Tool `terminal`, `file`, `code_execution`, `browser`, `computer_use` wajib tetap di `harden.DENY` demi keamanan multi-tenant. |
| **Redesigned Desktop/Web UI & Multi-Machine Group Chats** | UI inbox tunggal & chat lintas mesin dari Hermes Cloud. | **TIDAK MENGGANTIKAN BFF** *(koordinasi FE di `z8xxqwmx2h`)* | UI Hermes bersifat single-owner/teknis, sedangkan Pegawai AI butuh multi-tenant RBAC, Workspace seats, kuota paket, WhatsApp handover, dan Telegram Group Sync yang tetap dikendalikan BFF. |

---

## 2. Matriks Kompatibilitas Integrasi BFF, Template `.md`, & Channel

| Lapisan Integrasi | Lokasi di Repo | Kontrak yang Dipakai | Risiko Upgrade v1.0 | Mitigasi |
| --- | --- | --- | --- | --- |
| **Runtime Venv Extras** (`aiohttp`, `mcp`, `edge-tts`) | `~/.hermes/installs/<hash>/.../venv` | `APIServerAdapter` port `8642` butuh `aiohttp`; konektor `/mcp` butuh `mcp`; TTS default butuh `edge-tts`. | **TINGGI** *(pernah terjadi saat ganti venv 9 Des 2026)* | Skrip `vps/upgrade_hermes_1_0.sh` otomatis mendeteksi venv aktif baru & memasang `aiohttp`, `mcp`, `edge-tts` bila hilang sebelum restart gateway. |
| **Template `.md` & Skills** | `templates/karyawan-ai/*` (`SOUL.md`, `AGENTS.md`, `USER.md`, `TEMPLATE.md`, `skills/*/SKILL.md`) & `~/.hermes/profiles/<slug>/` | Layout direktori profil `~/.hermes/profiles/<slug>/` tetap menjadi standar v1.0. | **RENDAH** | Backup penuh sebelum upgrade + cek keberadaan `SOUL.md` & `config.yaml` di semua profil aktif pasca-upgrade. |
| **API Server & SSE Runs** | `bff/bff/hermes.py`, `bff/bff/engine.py`, `bff/bff/main.py` | `/health`, `/p/<bot>/v1/runs` (POST/GET/events/stop/steer/approval/clarify), `/p/<bot>/v1/toolsets`, `/p/<bot>/api/sessions*`. | **SEDANG** | Uji otomatis `/health`, `/v1/toolsets`, dan 1 smoke run end-to-end lewat `upgrade_hermes_1_0.sh --check`. |
| **MCP Bridge (`pegawai`)** | `bff/bff/bridge.py` (`mcp_servers.pegawai`) | Streamable HTTP ke `http://127.0.0.1:8090/mcp` (YouTube, Gmail, Drive, Social, Tasks). | **SEDANG** | Jalankan `bridge.ensure_registered()` saat restart BFF + verifikasi `ListToolsRequest -> 200 OK` di journalctl. |
| **Hardening & TTS** | `bff/bff/harden.py` | `platform_toolsets.api_server`, `cli`, `telegram`, `approvals.mode: manual`, `tts.provider: edge`, hook `hooks/telegram-start/`. | **RENDAH** | Jalankan ulang `harden` & verifikasi `DENY` toolsets tetap terkunci di semua profil. |
| **Telegram Per-Agent + Group Sync** | `bff/bff/bot_channels.py`, `bff/bff/group_sync.py` | `gateway.control_socket` (`rescan_gateway_profiles`), `TELEGRAM_ALLOWED_CHATS=0` & `TELEGRAM_GUEST_MODE=false` (DM-only). | **SEDANG** | Verifikasi `control_socket` tetap importable & env `TELEGRAM_ALLOWED_CHATS=0` tidak tertimpa saat `config migrate`. |
| **WhatsApp CS (Evolution API)** | `bff/bff/whatsapp.py`, `bff/bff/handover.py` | Routing lewat BFF → `engine.chat_turn` (tidak bergantung pada adapter WhatsApp native Hermes). | **RENDAH** | Aman; cukup uji 1 balasan CS setelah upgrade. |

---

## 3. SOP Backup, Upgrade Aman, & Rollback di VPS

Skrip otomatis sudah disiapkan di [`vps/upgrade_hermes_1_0.sh`](../../vps/upgrade_hermes_1_0.sh):

```bash
# 1. Cek kondisi & versi sebelum upgrade (simpan untuk evidence ClickUp)
bash /home/ubuntu/pegawai-ai/vps/upgrade_hermes_1_0.sh --check > /tmp/hermes_pre_upgrade.txt

# 2. Backup penuh ~/.hermes (config.yaml, .env, template .md, skills, hooks, systemd unit)
bash /home/ubuntu/pegawai-ai/vps/upgrade_hermes_1_0.sh --backup

# 3. Jalankan upgrade ke Hermes 1.0 + sinkron venv extras (aiohttp, mcp, edge-tts) + restart + verifikasi
sudo bash /home/ubuntu/pegawai-ai/vps/upgrade_hermes_1_0.sh --upgrade

# 4. Uji regresi pasca-upgrade (simpan untuk evidence ClickUp)
bash /home/ubuntu/pegawai-ai/vps/upgrade_hermes_1_0.sh --check > /tmp/hermes_post_upgrade.txt
```

### Rencana Rollback Cepat (Jika Terjadi Regresi Kritis)
1. Hentikan `hermes-gateway`: `sudo systemctl stop hermes-gateway`
2. Kembalikan config profil dari arsip backup: `tar -xzf /home/ubuntu/backups/hermes-backup-<timestamp>.tar.gz -C /`
3. Kembalikan symlink/instalasi Hermes sebelumnya (`~/.hermes/installs/<hash-lama>`) atau `git checkout <commit-lama>` di repo Hermes.
4. Nyalakan ulang `sudo systemctl start hermes-gateway pegawai-ai-bff` dan cek `/bff/api/health`.

---

## 4. Checklist Bukti Pasca-Upgrade (Untuk ClickUp `z8xxqwmx2g`)
*(Diisi segera setelah VPS selesai Hard Reboot dan `upgrade_hermes_1_0.sh --upgrade` dijalankan)*

- [ ] Versi Hermes sebelum → sesudah (`hermes --version` = `1.0.x`)
- [ ] Kompatibilitas `.md` templates (`SOUL.md`, `AGENTS.md`, `USER.md`) & `config.yaml` di semua profil aktif (`siti`, `hendra`, `bimo`, `meda`, `raka`, `bram`, `vina`)
- [ ] `prompt_caching.cache_ttl: auto` aktif
- [ ] Venv aktif memuat `aiohttp`, `mcp`, `edge_tts` & BFF `/bff/api/health` = `{"ok": true, "db": true, "hermes": true}`
- [ ] Regresi Sprint 7 lolos:
  - [ ] RBAC (admin vs member `403`)
  - [ ] Subscription limits (`/api/subscription/status`)
  - [ ] Multi-Bot Group & External Telegram Group Sync (`Test grub`)
  - [ ] TTS (audio artifact) & STT (`/api/stt/transcribe`)
  - [ ] YouTube MCP tools (`youtube_channel_overview`)
