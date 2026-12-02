# Evaluasi Arsitektur Memory — Pegawai AI (Sprint 6)

Dokumen ini merangkum evaluasi implementasi **Memory** yang saat ini berjalan di backend & Hermes Agent (`bff/bff/memory.py`, `bff/bff/memory_blueprint.py`, `bff/bff/kb.py`, dan `bff/bff/main.py`) untuk menentukan kecukupannya pada tahap produksi.

---

## 1. Kondisi Implementasi Saat Ini

| Komponen | Status Runtime | Detail Teknis (Terverifikasi di Kode) |
| :--- | :--- | :--- |
| **Layer 1: Session & Context** | **Aktif** (`layer_1_session_active: True`) | Riwayat percakapan per-sesi dan tool `session_search` untuk mencari percakapan lama. |
| **Layer 2: Employee Long-Term Memory** | **Aktif** (`layer_2_employee_active: True`) | `bff/bff/memory.py` mengelola `MEMORY.md` (batas default `2.200` karakter) dan `USER.md` (batas default `1.375` karakter) per profil Hermes menggunakan delimiter `"\n§\n"`, atomic replace, dan file lock (`<file>.lock` via `fcntl.flock` / `msvcrt.locking`). |
| **Endpoint API Memory** | **Aktif** | `GET /api/bots/{bot_id}/memory`, `DELETE /api/bots/{bot_id}/memory/{item_id}`, dan `DELETE /api/bots/{bot_id}/memory`. |
| **Knowledge Base (KB)** | **Aktif** | `bff/bff/kb.py` menyimpan dokumen & tautan referensi per-user (`user_id` scoped). |
| **Layer 3–5 (Customer, Project, Semantic Vector)** | **Belum Aktif** (`False`) | Terdokumentasi di `bff/bff/memory_blueprint.py` (`GET /api/memory/blueprint`, `GET /api/memory/layers`, `POST /api/memory/tenant/validate-isolation`). Kandidat utama Layer 5: **memO (Mem0)** (`Apache-2.0`). |
| **Frontend Memory Management UI** | **Belum Tersedia** (`frontend_memory_ui_implemented: False`) | Endpoint BFF sudah siap, namun belum ada halaman UI khusus untuk melihat/menghapus entri `MEMORY.md` & `USER.md`. |

---

## 2. Evaluasi Kecukupan untuk Produksi

### A. Kelebihan (Sudah Memadai untuk Pilot / Single-Tenant)
1. **Aman dari race condition & korupsi file**: Penulisan `MEMORY.md` dan `USER.md` memakai atomic rename + exclusive lock yang kompatibel dengan Hermes (`tools/memory_tool_store.py`).
2. **Kontrol ukuran konteks (Anti-Token Bloat)**: Batas karakter `2.200` (`MEMORY.md`) dan `1.375` (`USER.md`) menjaga prompt sistem tetap ringan dan biaya token terkendali.
3. **Knowledge Base terisolasi per user**: Dokumen bisnis di `kb.py` sudah dipisahkan per `user_id`.

### B. Kesenjangan & Risiko untuk Skala Multi-Tenant Penuh
1. **Scoping `MEMORY.md` / `USER.md` masih per-profil agen (`bot_id`), belum per-`user_id` / tenant**:
   - Pada deployment single-tenant (1 perusahaan = 1 workspace seperti pilot Colorbox), ini aman.
   - Jika satu agen bawaan (misal `siti`) dipakai oleh banyak perusahaan berbeda secara bersamaan dalam satu server, memori di `MEMORY.md` / `USER.md` bisa tercampur antar-tenant kecuali dipisah per-tenant atau dipindah ke **Layer 5 (`mem0` dengan `user_id` + `agent_id` scoping)**.
2. **Belum ada UI admin/user untuk melihat & menghapus ingatan agen**:
   - Endpoint `GET/DELETE /api/bots/{bot_id}/memory` sudah ada di `bff/bff/main.py`, tetapi FE belum menampilkan UI-nya sehingga pengguna tidak bisa mengaudit atau menghapus fakta yang salah diingat oleh agen.
3. **Belum ada memori pelanggan lintas-kanal (Layer 3)**:
   - Di luar cache preferensi bahasa WhatsApp (`whatsapp.py`), preferensi/profil pelanggan antar-sesi WA & Telegram belum tersimpan terstruktur di database.

---

## 3. Keputusan & Rekomendasi

- **Keputusan Sprint 6:** **CUKUP untuk tahap pilot / single-tenant produksi saat ini** (Layer 1 + Layer 2 + KB sudah stabil, terkunci aman, dan hemat token).
- **Rekomendasi Tindak Lanjut (Jika Masuk Multi-Tenant / Fase Berikutnya):**
  1. **Prioritas Tinggi (FE + BE):** Tampilkan UI manajemen ingatan agen di halaman detail agen dengan memanggil endpoint yang sudah ada (`GET /api/bots/{bot_id}/memory` dan `DELETE ...`).
  2. **Prioritas Menengah (Multi-Tenant):** Implementasikan **Layer 5 menggunakan `memO (Mem0)` + `pgvector`** (atau scoping direktori memori per `user_id`) sebelum membuka registrasi publik multi-perusahaan.
  3. **Operasional:** Pastikan direktori `~/.hermes/profiles/*/memories` tercakup dalam backup harian terjadwal (saat ini sudah ikut ter-backup setiap kali deploy lewat `vps/deploy_release.sh`).
