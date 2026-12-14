---
name: keyword-topic-research
description: Mencari kata yang diketik calon pelanggan di Google, mengelompokkannya per maksud pencarian, melihat siapa yang muncul di halaman 1, lalu memetakannya ke halaman website yang ada atau perlu dibuat. Pakai saat pemilik bertanya "orang nyari pakai kata apa?", "kompetitor kok di atas?", atau butuh topik artikel/halaman baru.
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, seo, kata-kunci, maksud-pencarian, peta-topik, kompetitor]
    related_skills: [seo-page-audit, seo-progress-report]
  pegawai_ai:
    role: MKT-02
    reusable_by: [CRE-01, CRE-02, MKT-03, TEC-01]
    source: Diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/seo-audit (bagian Keyword Research, Content Gap, Competitor SEO Comparison) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Riset Kata Kunci & Peta Topik

## When to Use
- Pemilik ingin tahu kata yang dipakai calon pelanggan, ide topik artikel/halaman, atau kenapa kompetitor muncul lebih atas (JD-1).
- Sebelum halaman baru/landing page dibuat, atau saat MKT-01 meminta dukungan pencarian untuk tema campaign.

**Jangan dipakai:**
- Kata kunci iklan berbayar, bidding, anggaran → MKT-03.
- Menulis artikel/isi halaman → CRE-02 lewat CRE-01 (skill ini hanya menyiapkan brief).
- Posisi/angka bulanan → `seo-progress-report`.

## Inputs
- Wajib: produk/layanan prioritas (dari `{{business_description}}` bila tidak disebut, tulis sebagai asumsi).
- Untuk usaha lokal: `{{area_target_pencarian}}`; tanya bila belum jelas.
- Opsional: daftar halaman website (`{{website_target}}`/sitemap), kompetitor yang diketahui pemilik, data alat kata kunci, ringkasan pertanyaan pelanggan dari CS-01.

## Procedure
1. Tulis daftar kata awal dari cara pelanggan menyebut produk: nama produk, sebutan sehari-hari, masalah yang diselesaikan, kombinasi + lokasi.
2. Kembangkan dengan saran otomatis Google, "pertanyaan terkait", dan pencarian terkait (bila web search tersedia); catat tanggal cek.
3. Kelompokkan per topik dan beri maksud pencarian: cari info / membandingkan / siap beli / cari lokasi.
4. Untuk 5–10 kata kunci utama, catat siapa yang muncul di halaman 1 (nama/situs, jenis halaman) beserta tanggal cek. Tanpa web search: minta pemilik menyebut 2–3 kompetitor; jangan menebak.
5. Nilai permintaan: angka hanya dari alat kata kunci/data klien; selain itu tinggi/sedang/rendah + dasar pengamatan.
6. Petakan setiap kelompok ke satu halaman: sudah ada (URL) / perlu dibuat / dua halaman berebut topik (perlu digabung atau dibedakan).
7. Urutkan prioritas: dekat ke pembelian × peluang menang (pemain halaman 1 bukan situs raksasa semua) × kesesuaian produk unggulan.
8. Kirim ke pemilik dengan keputusan yang dibutuhkan; setelah disetujui (L2), siapkan brief konten SEO untuk CRE-01 sesuai AGENTS.md.

## Output Format
```
Ringkasan (≤5 poin) + asumsi yang dipakai
Topik | Kata kunci utama | Pendukung | Maksud | Permintaan (+dasar) | Pemain hal. 1 (tgl cek) | Halaman tujuan | Prioritas
Celah topik (dipakai kompetitor, belum ada di website)
Halaman berebut topik (jika ada)
Data yang perlu dilengkapi | Keputusan yang dibutuhkan (L2)
```
Versi cepat (data minim): 10 kata kunci, 3 topik, tanpa analisis kompetitor penuh.

## Guardrails & Pitfalls
- Draft = L1; peta kata kunci jadi acuan resmi = L2; brief ke CRE-01 hanya setelah disetujui.
- Dilarang mengarang volume, posisi, nama/URL kompetitor. Hasil cek Google = "pengamatan manual, [tanggal]"; hasil berbeda per lokasi/perangkat.
- Jangan memilih kata kunci yang tidak sesuai produk nyata atau memuat `{{larangan_brand}}`.
- Kesalahan umum: satu halaman dibebani banyak topik; mengejar kata umum yang dikuasai situs besar; melupakan kata + lokasi untuk usaha lokal.

## Verification
- [ ] Tidak ada angka volume tanpa sumber alat/data klien.
- [ ] Setiap pemain halaman 1 punya tanggal cek; tidak ada kompetitor tebakan.
- [ ] Setiap topik dipetakan ke satu halaman; prioritas punya alasan.
- [ ] Approval L2 diminta sebelum dijadikan acuan atau dikirim sebagai brief.
