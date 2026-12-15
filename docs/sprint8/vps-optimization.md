# Sprint 8 — VPS Resource & Backend Optimization (`z8xxqwmx2g` — P0)

## 1. Ringkasan Audit Bottleneck (Root Cause)
Berdasarkan audit kode BFF dan insiden hang VPS (`139.190.107.151`, Biznet GIO) pada 14–15 Desember 2026 (di mana Nginx statis tetap `200 OK` dari cache RAM, sementara `/bff/api/health`, `/bff/api/me`, dan `sshd open_session` sama-sama timeout >60 dtk):

1. **Polling `/api/me` menjalankan 13–15 query DB berurutan + baca file disk tiap 15–25 detik**:
   - Menjalankan `bots count`, `groups count`, `users count`, `costs.month` (full scan `runs` + baca file profil), `tokens_month` (scan `runs` kedua), `active_runs`, dan `workspace_storage` (`sum(octet_length(kb_files.data))` atas kolom `bytea` + `shutil.disk_usage`) secara **sekuensial** tanpa cache.
2. **Tidak ada index komposit penting di Postgres**:
   - `runs (user_id, created_at DESC)` belum ada → setiap `costs.month`, `tokens_month`, dan `/api/runs` memindai penuh seluruh baris `runs` milik tenant.
   - `users (workspace_id) WHERE is_active` belum ada → melambat di `/api/me` dan `workspace_seats`.
3. **Risiko pool hang & query tanpa batas waktu (`db.py`)**:
   - `AsyncConnectionPool` belum memasang `statement_timeout`, `connect_timeout`, `max_lifetime`, maupun timeout saat mengambil koneksi.
4. **Polling Hermes berlebih saat run aktif & I/O disk berulang**:
   - `engine.POLL_REASONING_S` sebesar `1` detik mengambil seluruh transkrip sesi tiap detik per run aktif.
   - `engine.finalize()` memanggil `_turn_session_messages()` **2 kali** berturut-turut.
   - `hermes.bot_key()` membaca file `<profile>/.env` secara sinkron dari disk pada setiap request HTTP ke Hermes.
5. **Kebocoran memori & tidak ada batas concurrency global**:
   - `engine.Hub.unsubscribe()` tidak menghapus key set kosong pada `hub.subs[run_id]` setelah run selesai.
   - `telegram._outbox_log` tumbuh tanpa batas di RAM.
   - Belum ada batas concurrency global lintas tenant/grup (`MAX_GLOBAL_CONCURRENT_RUNS`).
6. **Tidak ada proteksi OS di level VPS (systemd / swap / journald)**:
   - `hermes-gateway` dan `pegawai-ai-bff` belum memiliki `MemoryHigh`/`MemoryMax`/`TasksMax`/`OOMScoreAdjust`, sehingga lonjakan RAM di Hermes dapat membuat seluruh OS Linux membeku (OOM/swap thrashing) sampai SSH pun tidak bisa membuka sesi.

---

## 2. Perbaikan yang Diimplementasikan

### A. Optimasi Backend BFF
| Area | File | Perubahan |
| --- | --- | --- |
| Bounded TTL Cache | `bff/bff/cache.py` | Cache in-memory ringan berbatas ukuran (`TTLCache`, LRU + TTL) tanpa dependensi eksternal. |
| Composite DB Indexes | `bff/migrations/040_perf_indexes.sql` | Menambah index `idx_runs_user_created`, `idx_users_workspace_active`, `idx_chat_sessions_user_created`, `idx_oauth_states_expires`, `idx_external_group_pairings_expires`. |
| DB Pool & Idle Cleanup | `bff/bff/db.py`, `bff/bff/config.py` | `connect_timeout=5s`, `statement_timeout=30s`, `max_lifetime=1800s`, `connection(timeout=10s)`, `ping` timeout `4s`, serta `run_idle_maintenance()` tiap 1 jam (bersihkan `oauth_states`, `external_group_pairings`, `telegram_pairings`, cache, `gc.collect()`). |
| Parallel `/api/me` & `/health` | `bff/bff/main.py` | Menjalankan query independen di `/api/me` dan cek `db.ping()` + `hermes.alive()` di `/health` secara paralel via `asyncio.gather`. |
| Cost & Storage Caching | `bff/bff/costs.py`, `bff/bff/subscription.py` | TTL cache `model_prices` (5 mnt), `costs.month` (15 dtk, di-invalidate saat run selesai), `workspace_storage` (30 dtk, di-invalidate saat artifact tersimpan); query `subscription_status` diparalelkan. |
| Hermes Client & Engine | `bff/bff/hermes.py`, `bff/bff/engine.py` | Cache `bot_key()` berbasis `mtime_ns`, batas keepalive socket `httpx` (`max_connections=32`, `keepalive_expiry=30s`), `POLL_REASONING_S=2.5s` (-60% polling sesi), deduplikasi `_turn_session_messages()` di `finalize()`, fix leak `Hub.unsubscribe()`, dan global cap `BFF_MAX_GLOBAL_CONCURRENT_RUNS=6` (`429` saat penuh). |
| Bounded Outbox | `bff/bff/telegram.py` | Membatasi `_outbox_log` maksimal `500` entri. |
| Response Compression | `vps/nginx-pegawai-ai.conf` | Sudah memakai Nginx `gzip on` + `gzip_static on` untuk `application/json`, JS, CSS, SVG (tidak memakai Starlette `GZipMiddleware` agar SSE streaming tidak ter-buffer). |

### B. Proteksi Resource Level VPS (Siap Diterapkan Setelah Reboot)
- `vps/systemd/pegawai-ai-bff-limits.conf` (`MemoryHigh=512M`, `MemoryMax=768M`, `TasksMax=128`, `OOMScoreAdjust=100`)
- `vps/systemd/hermes-gateway-limits.conf` (`MemoryHigh=1536M`, `MemoryMax=2048M`, `TasksMax=256`, `OOMScoreAdjust=300` — otomatis adaptif terhadap total RAM VPS saat dijalankan lewat skrip)
- `vps/systemd/journald-limits.conf` (`SystemMaxUse=200M`, `MaxRetentionSec=14day`)
- `vps/apply_systemd_limits.sh` (pelengkap `vps/optimize_vps.sh` milik tim):
  - `--status`: ambil snapshot RAM/Swap/Disk/CPU/OOM/systemd (untuk bukti *Before* & *After*).
  - `--apply`: buat swapfile 2 GB jika belum ada, terapkan `vm.swappiness=20`, pasang limit `journald` & systemd adaptif (`MemoryHigh`/`MemoryMax`/`TasksMax`/`OOMScoreAdjust`), restart layanan bersih.
  - `--benchmark`: ukur latensi `/health` (5 sampel) dan RSS memori layanan aktif.

---

## 3. Langkah Penerapan di VPS Begitu Reboot Selesai
```bash
# 1. Ambil snapshot BEFORE (untuk evidence ClickUp z8xxqwmx2g)
bash /home/ubuntu/pegawai-ai/vps/apply_systemd_limits.sh --status > /tmp/vps_before.txt
bash /home/ubuntu/pegawai-ai/vps/apply_systemd_limits.sh --benchmark >> /tmp/vps_before.txt

# 2. Deploy kode baru (otomatis via GitHub Actions push ke main, termasuk migrasi 040_perf_indexes.sql)

# 3. Terapkan optimasi VPS & proteksi systemd caps (gabungan kedua skrip)
sudo bash /home/ubuntu/pegawai-ai/vps/optimize_vps.sh --apply
sudo bash /home/ubuntu/pegawai-ai/vps/apply_systemd_limits.sh --apply

# 4. Ambil snapshot AFTER (untuk perbandingan Before vs After di ClickUp)
bash /home/ubuntu/pegawai-ai/vps/apply_systemd_limits.sh --status > /tmp/vps_after.txt
bash /home/ubuntu/pegawai-ai/vps/apply_systemd_limits.sh --benchmark >> /tmp/vps_after.txt
```
