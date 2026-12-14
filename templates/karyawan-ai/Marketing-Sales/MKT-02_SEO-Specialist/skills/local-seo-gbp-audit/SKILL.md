---
name: local-seo-gbp-audit
description: Mengaudit visibilitas pencarian lokal dan profil Google Business Profile (GBP) untuk UMKM yang memiliki toko fisik, outlet, klinik, bengkel, kafe, atau area layanan lokal. Pakai saat pemilik ingin bisnisnya muncul di Google Maps, menaikkan kunjungan toko dari pencarian lokal, atau merapikan kategori, deskripsi, foto, dan balasan ulasan Google.
version: 1.0.0
metadata:
  hermes:
    tags: [seo, local-seo, google-business-profile, google-maps, umkm-lokal]
    related_skills: [seo-page-audit, keyword-topic-research, technical-seo-fix-brief]
  pegawai_ai:
    role: MKT-02
    reusable_by: [MKT-01, CRE-02]
    source: "Diadaptasi dari nowork-studio/notfair-plugin/seo/local-seo/WORKFLOW.md (MIT, dilepas sepenuhnya dari NotFair MCP; lihat THIRD_PARTY_NOTICES.md)"
---

# Audit Local SEO & Google Business Profile (GBP)

## When to Use
- Usaha memiliki lokasi fisik (kafe, toko, klinik, bengkel, salon, kost, laundry) atau melayani area kota/kecamatan tertentu.
- Pemilik ingin memperbaiki peringkat Google Maps, melengkapi profil Google Business Profile, atau menata halaman lokasi di website.
- Input berupa tautan/screenshot profil GBP, alamat NAP (Nama, Alamat, Telepon), daftar layanan, dan teks ulasan pelanggan yang dikirim pemilik.

**Jangan dipakai:**
- Audit SEO artikel blog atau halaman umum -> `seo-page-audit`.
- Membalas langsung ulasan pelanggan ke akun Google secara otomatis tanpa izin -> selalu siapkan draft dulu (L2).

## Inputs
- Nama usaha resmi, alamat lengkap per cabang, jam buka, nomor telepon/WhatsApp layanan, kategori usaha saat ini, dan URL website/Maps (jika ada).
- Daftar kata kunci lokal target (mis. "service AC Jakarta Selatan", "kopi susu terdekat Bandung").
- Contoh 5-10 ulasan pelanggan terbaru (jika ingin evaluasi reputasi & draft balasan).

## Procedure
1. **Cek Konsistensi NAP (Nama, Alamat, Telepon):** Periksa apakah penulisan nama usaha, alamat, jam operasional, dan nomor kontak konsisten antara Google Business Profile, website, media sosial, dan direktori lokal. Tandai setiap perbedaan.
2. **Audit Kelengkapan Profil GBP:** Periksa kategori utama dan kategori tambahan (hindari spam kata kunci pada nama bisnis agar tidak kena suspend Google), deskripsi usaha berorientasi pencarian lokal, daftar produk/layanan + rentang harga, atribut (parkir, halal, Wi-Fi, delivery), serta kelengkapan foto (tampak depan, interior, produk, tim).
3. **Audit Sinyal Ulasan & Interaksi:** Evaluasi jumlah, rating, kebaruan ulasan, dan kecepatan/kualitas balasan pemilik. Susun 3 template balasan ulasan (positif, netral, keluhan) yang sopan dan memuat kata kunci layanan secara natural.
4. **Cek Halaman Lokasi di Website (bila ada):** Evaluasi apakah halaman kontak/lokasi memuat alamat teks (bukan hanya gambar), peta embed, area layanan, serta rekomendasi schema `LocalBusiness` (diteruskan ke `TEC-02` jika perlu pasang kode).
5. **Prioritaskan Rencana Perbaikan:** Urutkan rekomendasi menjadi Quick Wins (bisa dikerjakan pemilik dalam 1 hari di dashboard GBP) dan Perbaikan Menengah (halaman lokasi, strategi ajak ulasan pelanggan puas tanpa imbalan melanggar kebijakan Google).

## Output Format
```
AUDIT LOCAL SEO & GOOGLE BUSINESS PROFILE — [Nama Usaha / Cabang]
1. Skor Kelengkapan Profil & Konsistensi NAP ([x]/10)
2. Temuan Kritis & Risiko (mis. nama spam, jam buka beda, kategori kurang tepat)
3. Checklist Perbaikan GBP Prioritas (Quick Wins vs Menengah)
4. Rekomendasi Kata Kunci Lokal & Deskripsi GBP Siap Pakai (Draft)
5. Draft Template Balasan Ulasan (Positif / Keluhan) & Handoff Teknis (jika perlu schema -> TEC-02)
```

## Guardrails & Pitfalls
- L1: audit profil, riset kata kunci lokal, susun draft deskripsi & balasan ulasan. L2: perubahan live pada profil GBP atau publikasi balasan ulasan (wajib approval pemilik).
- Dilarang menyarankan spam kata kunci di nama bisnis GBP atau membeli ulasan palsu (berisiko penangguhan akun Google).
- Skill ini beroperasi mandiri dari data/URL/screenshot pemilik tanpa bergantung pada server MCP pihak ketiga.

## Verification
- [ ] Konsistensi NAP, kategori GBP, deskripsi, dan strategi ulasan telah diperiksa.
- [ ] Tidak ada saran yang melanggar panduan Google Business Profile (keyword stuffing / fake review).
- [ ] Rekomendasi perubahan teknis schema/website ditandai sebagai handoff ke `TEC-01`/`TEC-02`.
