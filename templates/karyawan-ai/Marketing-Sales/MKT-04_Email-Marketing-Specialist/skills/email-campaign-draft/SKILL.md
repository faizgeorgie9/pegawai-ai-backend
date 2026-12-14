---
name: email-campaign-draft
description: "Menulis draft email sekali kirim (email promo, newsletter, pengumuman) lengkap dengan 3 pilihan subjek, teks pratinjau, isi, satu tombol ajakan, versi teks polos, personalisasi beserta isian cadangan, segmen, dan jadwal usulan. Pakai saat pemilik minta \"bikinin email promo\", \"kirim newsletter bulan ini\", atau \"umumkan libur lewat email\"."
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, email, newsletter, promo, pengumuman, personalisasi]
    related_skills: [email-send-prep, mailing-list-segmentation, email-sequence-builder]
  pegawai_ai:
    role: MKT-04
    reusable_by: [CRE-02, MKT-01, HR-01]
    source: "Dibuat sendiri (kandidat referensi untuk cek manual: anthropics/knowledge-work-plugins/marketing) + Pengayaan Sprint 7 dari megandmartin/agent-skills-repo/skills/content-marketing/newsletter-assembler & hewi333/Mom-n-Pop-Skills/skills/marketing-campaign-builder (MIT)"
---

# Draft Email Promo, Newsletter & Pengumuman

## When to Use
- Email promo/campaign, newsletter berkala, atau pengumuman (libur, produk baru, perubahan layanan yang sudah ditetapkan) (JD-1).
- Menambahkan personalisasi dari kolom data yang ada (JD-2).

**Jangan dipakai:**
- Rangkaian email berurutan dengan pemicu → `email-sequence-builder`.
- Email ke calon klien yang belum terdaftar → handoff MKT-05.
- Email transaksi (konfirmasi pesanan, invoice, resi) → OPS-01/TEC-02.
- Menentukan besar diskon/harga → pemilik (analisis OPS-03).

## Inputs
- Wajib: tujuan email, isi utama (detail promo/pengumuman/topik), segmen kasar.
- Untuk email promo: diskon/harga, periode, syarat, link tujuan dari KB/brief/pemilik.
- Opsional: brief MKT-01, topik dari CRE-01, aset CRE-03, kolom personalisasi tersedia, tanggal kirim.
- Jika fakta kurang → tanya maks 3 hal; sementara pakai penanda `[ISI DARI PEMILIK]` / `[LINK DARI PEMILIK]`.

## Procedure
1. Tulis tujuan email dalam 1 kalimat dan satu tindakan yang diharapkan dari penerima.
2. Kumpulkan fakta dari KB/brief/pemilik. Catat sumber tiap fakta. Fakta yang tidak ada → penanda, bukan tebakan.
3. Tulis 3 subjek dengan pendekatan berbeda (manfaat, rasa ingin tahu, personal), usahakan ≤50 karakter, tanpa subjek menipu.
4. Tulis teks pratinjau (±40–90 karakter) yang melengkapi, bukan mengulang subjek.
5. Tulis isi pendek: pembuka → inti (paragraf 1–3 kalimat) → 1 tombol ajakan dengan link. Newsletter boleh 2–4 bagian pendek, tetap 1 ajakan utama.
6. Tambahkan personalisasi hanya dari kolom yang ada, format `{{kolom|"cadangan"}}`.
7. Susun footer: identitas pengirim (`{{nama_pengirim_email}}`), alamat usaha bila ada, alasan penerima mendapat email, link berhenti berlangganan. Buat versi teks polos.
8. Usulkan segmen & jadwal (`{{jam_kirim_default}}`, `{{ritme_email_pelanggan}}`), lalu kirim ke pemilik sebagai 📝 Draft dan tawarkan lanjut ke `email-send-prep`.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Paket Newsletter A/B & Alur Draft-Approval (`newsletter-assembler` & `marketing-campaign-builder`):** Setiap draft newsletter/kampanye wajib menyertakan 2 variasi subjek (A/B test), ringkasan pembuka (TL;DR), 3-5 blok konten ringkas, 1 CTA utama, dan tautan berhenti berlangganan (*unsubscribe*). Berhenti di tahap draft untuk ditinjau pemilik (L2) sebelum dikirim lewat ESP/email apa pun (tidak mengikat ke Mailchimp).

## Output Format
```
Info kirim: segmen | perkiraan jumlah penerima | jadwal usulan | pengirim
Subjek: 1) ... 2) ... 3) ...
Teks pratinjau: ...
Isi: [teks email]
Tombol ajakan: [teks tombol] → [link]
Footer: pengirim · alamat · alasan menerima · [Berhenti berlangganan]
Versi teks polos: [lampiran]
Personalisasi: kolom | cadangan
Penanda yang masih perlu diisi: ...
Sumber fakta: ... | Status: 📝 Draft
```

## Guardrails & Pitfalls
- Draft = L1. Mengirim/menjadwalkan = L2 lewat `email-send-prep`.
- Dilarang mengarang diskon, periode, stok, syarat, link, testimoni, atau urgensi.
- Klaim produk hanya dari KB; sektor kesehatan tanpa klaim medis.
- Kesalahan umum: banyak ajakan dalam satu email; subjek "Re:"/"Pesanan Anda" untuk promo; nama ditebak; footer tanpa link berhenti berlangganan.

## Verification
- [ ] Setiap fakta punya sumber; tidak ada penanda yang terlewat dilaporkan.
- [ ] 3 subjek berbeda pendekatan, tidak menipu.
- [ ] Tepat 1 ajakan utama dengan link nyata (bukan tebakan).
- [ ] Personalisasi punya isian cadangan.
- [ ] Footer lengkap dengan link berhenti berlangganan; tidak memakai `{{larangan_brand}}`.
