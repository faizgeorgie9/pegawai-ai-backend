---
name: outreach-followup-draft
description: Menyusun draft pesan perkenalan, rangkaian follow-up, dan undangan janji temu untuk prospek yang sudah disetujui, lalu menyiapkan permintaan persetujuan kirim per batch. Pakai saat pemilik minta "bikinin pesan perkenalan", "follow-up yang belum bales", atau "atur jadwal ketemu sama ...".
version: 1.0.0
metadata:
  hermes:
    tags: [marketing-sales, outreach, follow-up, janji-temu]
    related_skills: [prospect-list-builder, pipeline-update-recap, sales-proposal-handover]
  pegawai_ai:
    role: MKT-05
    reusable_by: [CS-01, MGT-02]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/sales/skills/draft-outreach (struktur relevansi → manfaat → ajakan ringan, ≤120 kata, cek riwayat dulu) + small-business/skills/outreach-composer (setiap sentuhan punya alasan baru, persetujuan per batch) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari megandmartin/agent-skills-repo/skills/business-ops/cold-outreach-sequencer (MIT)"
---

# Draft Pendekatan & Follow-up

## When to Use
- Pesan pertama ke prospek berstatus "Baru" yang sudah disetujui (JD-3).
- Follow-up yang jatuh tempo di antrian, sesuai `{{batas_follow_up}}`.
- Prospek mau bertemu: usulan slot + draft undangan.

**Jangan dipakai:**
- Email massal/newsletter ke daftar pelanggan → MKT-04. Balasan keluhan → CS-01.
- Prospek di daftar jangan-dihubungi atau sudah melewati batas follow-up.

## Inputs
- Wajib: prospek (dari pipeline), urutan sentuhan ke-berapa, minimal 1 alasan relevan bersumber, manfaat dari KB/`{{business_description}}`.
- Opsional: balasan terakhir prospek, kalender `{{pic_sales_manusia}}`, jawaban keberatan yang disetujui.
- Alasan relevan tidak ada → pakai profil bisnis prospek, beri label "alasan umum", sarankan cari info tambahan.

## Procedure
1. Cek: prospek tidak di daftar jangan-dihubungi; jumlah sentuhan < batas; riwayat terakhir (jangan menulis "pesan dingin" bila sudah pernah bicara).
2. Tentukan kanal dari `{{kanal_followup_diizinkan}}`: email dari akun usaha, atau teks siap copy untuk dikirim PIC. Tidak pernah WhatsApp oleh MKT-05.
3. Tulis pesan pertama ≤120 kata: (a) 1 kalimat relevansi spesifik bersumber, (b) 1–2 kalimat manfaat dari KB, (c) 1 ajakan ringan (balas/tanya singkat/janji temu 15–20 menit). Email: subjek 4–7 kata.
4. Follow-up: tiap sentuhan membawa hal baru (info produk dari KB, pertanyaan berbeda, contoh penggunaan yang diizinkan). Sentuhan terakhir sopan menutup: "kalau belum relevan, saya tidak akan mengganggu lagi".
5. Prospek mau bertemu: usulkan 2–3 slot dari kalender PIC dalam `{{jam_operasional}}`; draft undangan berisi tujuan, durasi, lokasi/tautan (hanya link yang diberikan klien).
6. Susun permintaan persetujuan batch: jumlah pesan, daftar penerima, kanal, akun pengirim, jadwal kirim.
7. Setelah disetujui: kirim email lewat konektor / serahkan teks ke PIC; buat undangan bila disetujui.
8. Catat sentuhan ke pipeline (tanggal, kanal, pengirim) lewat `pipeline-update-recap`.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Rangkaian 3 Sentuhan Berbasis Dossier (`cold-outreach-sequencer`):** Susun maksimal 3 sentuhan terpadu (Kontak Pertama personalisasi singkat -> Follow-up dengan sudut nilai/bukti baru -> Penutup sopan tanpa memaksa). Seluruh pesan WhatsApp disajikan sebagai **draft untuk dikirim manual oleh owner/sales** (kanal WhatsApp bot tetap eksklusif `CS-01`).

## Output Format
```
Batch: [n] pesan · kanal · akun pengirim · jadwal → PERLU PERSETUJUAN
Per prospek:
  Prospek | sentuhan ke-x dari maks y | kanal | pengirim
  Subjek (email): ...
  Isi: ... (≤120 kata pesan pertama)
  Alasan relevan: ... (sumber, tanggal)
Undangan (bila ada): slot 1/2/3 · tujuan · durasi · lokasi/tautan
Dikeluarkan dari batch: [prospek] – alasan (jangan-dihubungi / batas tercapai / tanpa sumber)
```

## Guardrails & Pitfalls
- Draft = L1; kirim pesan/undangan = L2 per batch; persetujuan pesan pertama ≠ follow-up.
- Dilarang WhatsApp; dilarang mengklaim terkirim sebelum benar terkirim; dilarang melewati batas follow-up.
- Dilarang klaim di luar KB, testimoni tidak resmi, nama klien tanpa izin, menjanjikan harga/diskon/jadwal.
- Kesalahan umum: pembuka basa-basi ("Semoga sehat selalu..."); follow-up "sekadar mengingatkan"; menyebut prospek dengan nama orang yang tidak bersumber.

## Verification
- [ ] Tidak ada penerima di daftar jangan-dihubungi atau melewati batas.
- [ ] Relevansi bersumber; klaim & link hanya dari KB/`{{brand_links}}`.
- [ ] Pesan pertama ≤120 kata, satu ajakan.
- [ ] Permintaan persetujuan menyebut jumlah, penerima, kanal, akun pengirim, jadwal.
