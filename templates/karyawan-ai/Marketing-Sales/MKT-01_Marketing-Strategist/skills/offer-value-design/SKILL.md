---
name: offer-value-design
description: Merancang dan mengevaluasi struktur penawaran produk/jasa UMKM (paket bundling, bonus bernilai tambah, garansi penurun risiko, dan pembeda dari kompetitor) menggunakan kerangka persamaan nilai dan rencana pemasaran satu halaman. Pakai saat pemilik ingin menaikkan konversi tanpa perang harga, membuat paket promo/bundling baru, atau merapikan alasan kenapa pelanggan harus beli sekarang.
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, offer-design, value-proposition, bundling, positioning]
    related_skills: [marketing-strategy-plan, campaign-plan-brief, market-audience-research]
  pegawai_ai:
    role: MKT-01
    reusable_by: [CRE-02, MKT-05]
    source: "Diadaptasi dari wondelai/skills/hundred-million-offers dan wondelai/skills/one-page-marketing (MIT; lihat THIRD_PARTY_NOTICES.md)"
---

# Rancang Penawaran & Paket Bernilai Tinggi

## When to Use
- Produk/jasa sulit terjual atau selalu ditawar murah sehingga pemilik terjebak perang harga.
- Pemilik ingin membuat paket bundling, promo musiman, atau garansi layanan yang meyakinkan pembeli tanpa memotong margin besar-besaran.
- Persiapan sebelum `CRE-02` menulis sales copy atau `TEC-01` menyusun landing page.

**Jangan dipakai:**
- Menetapkan harga jual final atau menghitung HPP/margin detail -> kolaborasi dengan `OPS-03` dan persetujuan pemilik (L3).
- Menulis copy iklan atau caption final -> `CRE-02`.

## Inputs
- Daftar produk/layanan utama, rentang harga saat ini, target segmen pembeli, dan keluhan/hambatan terbesar pembeli saat mau beli.
- Pembeda usaha dari kompetitor sekitar/marketplace (kualitas, kecepatan, garansi, layanan purna jual).
- `{{profil_brand}}` dan `{{batas_promo_dan_garansi}}`.

## Procedure
1. Petakan target pasar spesifik (siapa pembeli paling menguntungkan dan paling sering repeat order) serta masalah utama yang ingin mereka selesaikan.
2. Evaluasi penawaran saat ini dengan 4 unsur Persamaan Nilai (skor 1-5 tiap unsur):
   - **Hasil yang diinginkan pembeli** (seberapa jelas manfaat utamanya),
   - **Keyakinan berhasil** (bukti testimoni, portofolio, sampel, sertifikasi nyata),
   - **Kecepatan merasakan hasil** (waktu kirim/proses/hasil),
   - **Kemudahan usaha pembeli** (kemudahan pesan, pasang, atau pakai).
3. Susun maksimal 3 opsi paket penawaran (mis. Paket Hemat/Starter, Paket Andalan/Best Value, Paket Lengkap/VIP) yang menambahkan *bonus berbiaya rendah bagi usaha tapi bernilai tinggi bagi pembeli* (panduan pemakaian, konsultasi singkat, gratis servis ringan, kemasan hadiah) alih-alih sekadar diskon besar.
4. Rancang opsi jaminan/penurun risiko yang realistis dan wajib disetujui pemilik (mis. garansi tukar ukuran 7 hari atau garansi pengerjaan ulang dengan syarat jelas).
5. Ringkas menjadi kanvas pemasaran 1 halaman (Sebelum Beli -> Saat Beli -> Setelah Beli/Repeat Order) serta brief serah terima ke `OPS-03` (cek margin), `CRE-02` (copywriting), dan `TEC-01` (landing page).

## Output Format
```
RANCANGAN PENAWARAN — [Nama Produk/Usaha]
1. Audit Persamaan Nilai Saat Ini (Skor /20) & Celah Utama
2. 3 Opsi Paket Penawaran (Isi Utama | Bonus Nilai Tambah | Syarat Jaminan | Catatan Margin)
3. Pesan Pembeda Inti (1 kalimat tajam untuk pembeli)
4. Ringkasan Alur 1 Halaman (Tarik Minat -> Konversi -> Repeat Order)
5. Kebutuhan Persetujuan Pemilik (L3 untuk harga/garansi) & Handoff (OPS-03 / CRE-02 / TEC-01)
```

## Guardrails & Pitfalls
- L1: audit penawaran, susun opsi bundling, buat brief. L3: menyetujui harga jual, besaran diskon, atau janji garansi resmi ke publik.
- Dilarang menciptakan kelangkaan palsu (fake scarcity/countdown bohong) atau klaim hasil yang tidak bisa dibuktikan secara nyata.
- Pastikan tidak menyentuh kanal WhatsApp langsung (khusus `CS-01`).

## Verification
- [ ] Keempat unsur nilai dievaluasi jujur berdasarkan data produk/usaha yang ada.
- [ ] Bonus yang diusulkan realistis dan tidak menggerus margin tanpa cek `OPS-03`.
- [ ] Tidak ada klaim berlebihan atau kelangkaan palsu.
- [ ] Semua usulan harga/garansi ditandai menunggu persetujuan pemilik (L3).
