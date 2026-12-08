# Audit Hermes & Desain Multi-Bot / Multi-Human Groups + Channel Sync (Sprint 7)

Dokumen ini memenuhi syarat **"Hermes First"** pada task kolaborasi BE & FE (`z8xxqwkjn2`).

---

## 1. Hasil Audit Kemampuan Native Hermes
1. **Multi-Bot Group Chat:** Hermes Agent **tidak memiliki API group chat multi-bot bawaan** (terkonfirmasi di `bff/bff/groups.py`: *"Hermes has no group API"*). Setiap profil Hermes berjalan sebagai agen tunggal independen.
   - Saat ini orkestrasi multi-bot sudah dijalankan oleh BFF di `bff/bff/groups.py` (`MAX_ROUNDS = 3`, `MAX_BOT_MESSAGES = 10`, antrean giliran per grup + SSE real-time).
2. **External Channel Sync (Telegram / WhatsApp):**
   - Hermes Gateway per-profil (`bot_channels.py`) mendukung percakapan 1-on-1 Telegram dan sesi tersinkron ke `chat_sessions` lewat `adopt_bot_sessions` (`source in ('api_server', 'telegram')`).
   - Hermes **tidak** menyinkronkan pesan grup Telegram/WhatsApp lintas beberapa bot maupun multi-manusia ke ruang grup Web secara native.
   - **Batasan Telegram Bot API:** Telegram **tidak pernah** mengirimkan pesan dari Bot A ke Bot B di grup yang sama (lihat `docs/sprint7/telegram-group-mechanics.md`).

---

## 2. Arsitektur yang Disepakati (BE + FE)

### A. Multi-Human dalam Web Group Chat
- **Tabel `group_human_members(group_id, user_id, role, joined_at)`**: memungkinkan beberapa akun manusia (Admin + Employee dalam workspace yang sama) bergabung ke 1 ruang grup Web yang sama.
- **Identitas Pengirim di Pesan (`group_messages`):** menyertakan `sender_user_id` & `sender_name` agar UI membedakan pesan antar-manusia dan antar-bot, serta broadcast SSE ke seluruh `user_id` anggota grup tersebut.

### B. Sinkronisasi Grup Eksternal (Telegram / WhatsApp ↔ Web)
1. **Pairing Grup Eksternal (`external_group_links`):**
   - Kolom: `id`, `group_id`, `channel` (`telegram` | `whatsapp`), `external_chat_id` (misal `-100...` untuk supergroup Telegram atau `...@g.us` untuk grup WA Evolution), `thread_id` (opsional untuk Forum Topics Telegram), `linked_by_user_id`, `created_at`.
   - Alur hubungkan di UI: Admin klik *"Hubungkan Grup Telegram/WA"* pada halaman Grup Web → BFF buat kode pairing 6 karakter sekali pakai → Admin kirim `/link <kode>` di grup Telegram/WA → BFF ikat `external_chat_id` ke `group_id`.
2. **Alur Pesan Masuk (Eksternal → Web → Multi-Bot):**
   - Pesan manusia dari grup Telegram/WA diterima BFF → disimpan ke `group_messages` (tampil real-time di Web via SSE) → jika ada `@mention` ke bot anggota grup (atau sesuai aturan grup), BFF memicu giliran di `groups.py`.
3. **Alur Pesan Keluar (Web / Multi-Bot → Eksternal):**
   - Setiap pesan manusia baru dari Web dan setiap balasan bot dari `groups.py` dikirim keluar ke `external_chat_id` menggunakan token bot agen bersangkutan (Telegram) atau instance Evolution (WhatsApp), lengkap dengan `message_thread_id` bila ada.
