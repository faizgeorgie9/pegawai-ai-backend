# Panduan Optimisasi VPS & Pengurangan Biaya (Pegawai AI)

Dokumen ini merangkum langkah optimisasi **aman dan non-destruktif** untuk VPS produksi (`139.190.107.151`), serta panduan opsional migrasi database Neon (`us-east-2`, RTT ~241 ms) ke **PostgreSQL lokal di VPS** (RTT ~0,3 ms, biaya database \$0/bulan).

---

## Ringkasan Dampak yang Diharapkan

| Area | Kondisi Sebelumnya | Setelah Optimisasi Kode + `optimize_vps.sh` | Setelah Migrasi DB Lokal VPS |
|---|---|---|---|
| **Latensi API (`/api/me`, Beranda)** | 5–8 detik (double-RTT ke Ohio + query berurutan) | ~200–450 ms (single-RTT + `asyncio.gather` + cache) | **~15–50 ms** (RTT < 1 ms) |
| **RAM Terpakai** | ~1,1 GiB tanpa swap (`journald` 255 MB, `uv` wrapper 36 MB) | Hemat ~235 MB RAM + 2 GB swap pengaman (`swappiness=10`) | Sama (+ ~50–80 MB Postgres lokal) |
| **Storage Terpakai** | `.hermes/cache/uv` 399 MB + `journald` 552 MB + Docker cache | Hemat **~850 MB–1,2 GB** disk | Sama (DB hanya ~15 MB) |
| **Biaya Neon Postgres** | Aktif 24/7 karena MCP ping (~57.600 query/hari) & scheduler 30 dtk | Bisa auto-suspend saat idle (cache `bot_owner` + idle tick 360 dtk) | **\$0/bulan** (tidak perlu Neon) |

---

## 1. Menjalankan `vps/optimize_vps.sh` di Server

Salin skrip ke VPS dan jalankan mode **dry-run** terlebih dahulu untuk meninjau semua perintah:

```powershell
scp -i "$HOME\.ssh\pegawai-ai.pem" .\vps\optimize_vps.sh ubuntu@139.190.107.151:/tmp/optimize_vps.sh
ssh -i "$HOME\.ssh\pegawai-ai.pem" ubuntu@139.190.107.151 "bash /tmp/optimize_vps.sh --dry-run"
```

Jika sudah sesuai, jalankan dengan `--apply`:

```powershell
ssh -i "$HOME\.ssh\pegawai-ai.pem" ubuntu@139.190.107.151 "sudo bash /tmp/optimize_vps.sh --apply"
```

Verifikasi setelahnya:

```bash
free -h
swapon --show
systemctl status pegawai-ai-bff --no-pager
curl -fsS http://127.0.0.1:8090/api/health
```

---

## 2. Sinkronisasi Konfigurasi Nginx (`vps/nginx-pegawai-ai.conf`)

Perubahan di `vps/nginx-pegawai-ai.conf` menambahkan rate-limit lebih ketat (`burst=10 nodelay`) pada `/api/auth/` dan `/bff/api/auth/`. Ingat bahwa `/etc/nginx/sites-enabled/default` di VPS adalah file biasa (bukan symlink):

```bash
sudo cp /home/ubuntu/pegawai-ai/vps/nginx-pegawai-ai.conf /etc/nginx/sites-available/default
sudo cp /etc/nginx/sites-available/default /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
```

---

## 3. Runbook Opsional: Migrasi Database Neon (15 MB) ke PostgreSQL Lokal VPS

Pindahkan database dari Neon US-East-2 ke PostgreSQL 16/18 lokal di VPS untuk memangkas RTT query dari **~241 ms menjadi ~0,3 ms** dan menghilangkan tagihan Neon.

### Langkah 1 — Pasang PostgreSQL di VPS (bind khusus `127.0.0.1`)

```bash
sudo apt-get update && sudo apt-get install -y postgresql postgresql-contrib
sudo -u postgres createuser -P pegawai_ai
sudo -u postgres createdb -O pegawai_ai pegawai_ai
```

Pastikan `listen_addresses = 'localhost'` di `/etc/postgresql/*/main/postgresql.conf` agar port 5432 tidak pernah terbuka ke publik.

### Langkah 2 — Dump dari Neon & Restore (Maintenance Singkat)

```bash
# 1. Hentikan BFF sementara agar tidak ada tulis selama cutover
sudo systemctl stop pegawai-ai-bff

# 2. Ambil URL Neon lama dari bff/.env tanpa mencetaknya ke terminal
NEON_URL=$(grep '^DATABASE_URL=' /home/ubuntu/pegawai-ai/bff/.env | cut -d= -f2- | tr -d '"'\''')
pg_dump "$NEON_URL" -Fc --no-owner --no-privileges -f /tmp/neon_cutover.dump

# 3. Restore ke Postgres lokal
sudo -u postgres pg_restore -d pegawai_ai --no-owner --no-privileges /tmp/neon_cutover.dump
rm -f /tmp/neon_cutover.dump
```

### Langkah 3 — Arahkan `DATABASE_URL` ke Lokal & Nyalakan BFF

Ubah `DATABASE_URL` di `/home/ubuntu/pegawai-ai/bff/.env` menjadi:

```env
DATABASE_URL=postgresql://pegawai_ai:PASSWORD_BARU@127.0.0.1:5432/pegawai_ai
```

Lalu jalankan BFF dan verifikasi:

```bash
sudo systemctl start pegawai-ai-bff
curl -fsS http://127.0.0.1:8090/api/health
```

### Langkah 4 — Backup Otomatis Harian (Wajib Setelah Migrasi Lokal)

Tambahkan cron harian untuk user `ubuntu` (simpan 7 hari terakhir di `/home/ubuntu/backups/db`):

```bash
mkdir -p /home/ubuntu/backups/db
chmod 700 /home/ubuntu/backups/db
(crontab -l 2>/dev/null; echo '0 3 * * * pg_dump "postgresql://pegawai_ai:PASSWORD_BARU@127.0.0.1:5432/pegawai_ai" -Fc > /home/ubuntu/backups/db/pegawai_ai_$(date +\%F).dump && find /home/ubuntu/backups/db -name "*.dump" -mtime +7 -delete') | crontab -
```

Catatan: Jangan hapus database Neon selama 7 hari pertama setelah cutover sebagai cadangan darurat.
