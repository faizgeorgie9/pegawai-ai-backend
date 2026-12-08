# Riset Teknis: Telegram Group Chat Mechanics & STT/TTS (Sprint 7)

Dokumen ini menjadi acuan bersama **BE & FE** untuk:
1. Perbaikan **TTS (P0)** & implementasi **Speech-to-Text (STT)**.
2. Mekanisme **Telegram Group Chat** sebagai fondasi fitur *Multi-Bot / Multi-Human Groups & Channel Sync* (`z8xxqwkjn2`).

---

## 1. Ringkasan Perbaikan TTS (P0) & Eksplorasi STT

### A. TTS Bug Audit & Fix (P0)
- **Akar Masalah:** Error *"butuh akses ke layanan text-to-speech (Higgsfield), dan saat ini akunnya belum terhubung"* terjadi karena toolset `tts` belum masuk ke daftar bawaan `ALLOW` (`bff/bff/harden.py`) dan `BASE_TOOLSETS` (`bff/bff/packages.py`), serta `tts.provider` belum disetel eksplisit ke `"edge"`. Akibatnya, saat pengguna meminta audio, agen tidak melihat tool `text_to_speech` bawaan Hermes dan justru mengarahkan pengguna ke konektor MCP Higgsfield yang belum terhubung.
- **Perbaikan:**
  1. Menambahkan `"tts"` ke `ALLOW` (`bff/bff/harden.py`) dan `BASE_TOOLSETS` (`bff/bff/packages.py`).
  2. Menyetel default `tts.provider: "edge"` pada `config.yaml` setiap profil saat hardening (`edge-tts==7.4.2` gratis & sudah terpasang di virtualenv runtime Hermes VPS).

### B. Speech-to-Text (STT) — Eksplorasi & Implementasi
- **Hasil Audit VPS:** Server VPS belum memiliki `ffmpeg` maupun `faster-whisper` lokal, tetapi sudah memiliki **`GEMINI_API_KEY`** aktif di `bff/.env` dan `~/.hermes/.env`.
- **Implementasi BE (`bff/bff/stt.py` + `POST /api/stt/transcribe`):**
  - Menerima `multipart/form-data` (`file`: MP3/WAV/OGG/WEBM/M4A/FLAC hingga 20 MB, opsional `language`).
  - Memanggil **Gemini Multimodal (`gemini-2.5-flash`)** secara langsung tanpa butuh `ffmpeg` atau GPU lokal.
  - **Rekomendasi integrasi FE:** Tambahkan tombol mikrofon (MediaRecorder -> `audio/webm` atau `audio/ogg`) pada composer `#/chat` yang mengirim blob ke `POST /bff/api/stt/transcribe`, lalu mengisi hasil `text` ke kolom pesan atau langsung mengirim run ke agen.

---

## 2. Mekanisme Telegram Group Chat (Untuk Multi-Bot / Multi-Human Groups)

### A. Aturan Inti Telegram Bot API di Grup
| Aspek | Perilaku Telegram Bot API | Dampak ke Arsitektur Pegawai AI |
| :--- | :--- | :--- |
| **Privacy Mode (`/setprivacy` di `@BotFather`)** | Default **ENABLED**: bot di grup **hanya** menerima pesan yang berupa `/command`, `@mention` ke username bot, atau *reply* langsung ke pesan bot. Jika **DISABLED**, bot menerima semua pesan manusia di grup. | Untuk grup multi-bot agar tidak saling banjir respons, **pertahankan Privacy Mode ENABLED** (atau filter `@mention` di server) sehingga bot hanya merespons saat dipanggil (`@siti_try_bot`) atau di-reply. |
| **Tipe Chat (`chat.type`)** | `private` (1-on-1), `group` (grup biasa), `supergroup` (grup besar/Forum), `channel`. | `chat.id` grup bernilai **negatif** (misal `-1001234567890`). Routing session harus membedakan `private` vs `group`/`supergroup`. |
| **Forum Topics (`message_thread_id`)** | Supergroup dengan mode *Topics* mengirim `message_thread_id` di setiap pesan. | Saat membalas ke topik tertentu, `sendMessage` wajib menyertakan `message_thread_id` agar balasan tidak nyasar ke topik *General*. |
| **Batasan Bot-to-Bot (KRITIS)** | **Telegram Bot API TIDAK PERNAH mengirim pesan dari Bot A ke Bot B**, meskipun keduanya berada di grup yang sama dan Privacy Mode dimatikan. | **Kolaborasi Multi-Bot di Telegram TIDAK bisa mengandalkan webhook/polling Telegram antar-bot.** Orkestrasi antar-bot harus berjalan di sisi **BFF (`bff/bff/groups.py`)**, lalu masing-masing bot mengirim balasannya ke `chat_id` grup Telegram. |
| **Permissions & Admin** | Bot yang ditambahkan ke grup standar bisa mengirim pesan/media (`sendMessage`, `sendPhoto`, `sendAudio`). Membaca daftar anggota penuh atau menghapus pesan memerlukan status Admin grup. | Tidak perlu hak Admin untuk chat & balasan normal; cukup izin `can_send_messages` & `can_send_media_messages`. |

### B. Kondisi Saat Ini vs Arsitektur Target (`z8xxqwkjn2`)
- **Saat Ini:**
  - `bff/bff/bot_channels.py` menjalankan Hermes per-agent Telegram polling (`@siti_try_bot`, dll.) untuk percakapan 1-on-1.
  - `bff/bff/telegram.py` menangani webhook dengan kunci `chat_id` tunggal.
  - `bff/bff/groups.py` sudah memiliki antrean giliran multi-bot (`group_queue`) untuk Web Group Chat.
- **Arsitektur yang Direkomendasikan untuk Sync Grup Telegram ↔ Web:**
  1. **Tabel Mapping Grup Eksternal (`external_group_links`):** Memetakan `group_id` (Web) ↔ `(channel='telegram', external_chat_id='-100...', thread_id)` dengan kode pairing sekali pakai (misal `/link <kode>` yang dikirim admin di grup Telegram).
  2. **Satu Bot Listener / Webhook Koordinator:** Saat manusia mengirim pesan di grup Telegram yang tertaut, BFF menerima update, menyimpan pesan ke tabel pesan Web Group (sehingga langsung tampil real-time via SSE di Web), dan memicu giliran agen yang di-`@mention` lewat `groups.py`.
  3. **Fan-Out Balasan:** Setiap agen yang merespons di Web Group (baik dipicu dari Web maupun Telegram) mengirim pesan keluar ke `external_chat_id` Telegram menggunakan token bot masing-masing agen agar identitas tiap pegawai AI tetap terpisah di grup Telegram.
