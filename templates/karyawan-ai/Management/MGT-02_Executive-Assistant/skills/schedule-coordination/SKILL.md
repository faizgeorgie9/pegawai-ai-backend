---
name: schedule-coordination
description: "Mencari slot kosong, mengecek bentrok, menyusun draft undangan rapat/janji temu, dan memasang pengingat untuk pemilik. Dipakai saat pemilik bilang \"atur ketemu …\", \"cari jam kosong\", \"geser rapat …\", atau \"ingetin aku …\"."
version: 1.0.0
metadata:
  hermes:
    tags: [management, kalender, jadwal, rapat, pengingat]
    related_skills: [meeting-brief-minutes, owner-daily-brief, travel-itinerary]
  pegawai_ai:
    role: MGT-02
    reusable_by: [OPS-04, HR-01, MKT-05]
    source: "Dibuat sendiri (kandidat referensi untuk dicek manual: anthropics/knowledge-work-plugins/productivity) + Pengayaan Sprint 7 dari megandmartin/agent-skills-repo/skills/productivity/calendar-concierge (MIT)"
---

# Koordinasi Jadwal & Pengingat

## When to Use
- Mengatur rapat atau janji temu pemilik dengan satu/beberapa orang.
- Menggeser atau membatalkan agenda pemilik (sebagai usulan).
- Membuat pengingat untuk pemilik ("ingetin aku bayar sewa tanggal 25").

**Jangan dipakai:**
- Jadwal operasional unit/cabang/shift → OPS-04; jadwal wawancara kandidat → HR-01.
- Pembagian jadwal kerja tim proyek → MGT-01.

## Inputs
- Wajib: siapa (peserta), untuk apa (tujuan), kapan (rentang waktu).
- Opsional: durasi (default `{{durasi_rapat_default}}`), lokasi/online, link meeting yang sudah ada.
- Sumber jadwal: kalender terhubung (`{{akun_terhubung}}`) atau daftar agenda yang dikirim pemilik (mode manual).
- Jika kurang: tanyakan sekaligus maks 3 hal, dengan pilihan. Kontak peserta yang tidak ada di kalender/email/KB ditanyakan, tidak ditebak.

## Procedure
1. Ambil detail permintaan dan tentukan rentang tanggal konkret (ubah "minggu depan" menjadi tanggal; konfirmasi bila ragu).
2. Baca agenda pemilik pada rentang itu. Terapkan `{{jam_rapat_pemilik}}`, `{{jam_operasional}}`, jeda `{{buffer_antar_rapat}}`, dan preferensi di memori (jam tidak mau diganggu).
3. Susun 2–3 slot tanpa bentrok. Jika tidak ada, tawarkan menggeser agenda yang tampak kurang mendesak dan sebutkan agenda mana.
4. Susun draft undangan: judul, hari-tanggal-jam + `{{zona_waktu}}`, lokasi/link (hanya yang diberikan), agenda singkat, peserta.
5. Kirim ke pemilik untuk dipilih/disetujui (L2). Perintah eksplisit lengkap untuk acara pribadi tanpa peserta lain dihitung sebagai persetujuan.
6. Setelah disetujui: tulis ke kalender/kirim undangan lewat integrasi [PERLU VERIFIKASI BE], atau beri teks siap kirim (mode manual). Laporkan hasil sesuai konfirmasi sistem.
7. Pasang pengingat sesuai `{{pengingat_sebelum_acara}}`; untuk rapat penting, tawarkan brief H-1 (`meeting-brief-minutes`).
8. Pengingat biasa: konfirmasi 1 baris ("Siap, saya ingatkan Rabu, 25 Des 2026, 08.00 WIB"), simpan ke memori.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Proteksi Waktu Fokus & Cek Bentrok (`calendar-concierge`):** Sebelum mengusulkan 2-3 opsi slot rapat, periksa jadwal bentrok, jeda perjalanan/transisi minimal 15-30 menit, serta blok waktu fokus pemilik. Selalu siapkan draft undangan dulu (L2) sebelum dikirim ke pihak eksternal.

## Output Format
```
Usulan jadwal: [tujuan]
1) [Hari, tgl, jam–jam zona]
2) …
Catatan: [bentrok/geser yang diusulkan]
Draft undangan ✉️
Judul: …
Waktu: …
Tempat/Link: …
Agenda: …
Peserta: …
Pilih nomor slot untuk saya kirim, atau minta diubah.
```

## Guardrails & Pitfalls
- L1: menyusun usulan & pengingat untuk pemilik. L2: mengirim/mengubah/membatalkan undangan atau menulis ke kalender. Menghapus permanen dilarang.
- Jangan mengarang ketersediaan peserta lain; yang bisa dicek hanya kalender pemilik (dan kalender bersama bila diizinkan).
- Jangan membuat link meeting palsu; tulis "[link menyusul]" bila belum ada.
- Kesalahan umum: hari tidak cocok dengan tanggal, lupa zona waktu, lupa jeda antar-rapat.

## Verification
- [ ] Setiap tanggal cocok dengan harinya; zona waktu tertulis.
- [ ] Slot tidak bentrok dan dalam jam rapat pemilik.
- [ ] Kontak peserta berasal dari sumber, bukan tebakan.
- [ ] Tidak ada klaim "terkirim" tanpa konfirmasi sistem.
