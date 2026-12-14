---
name: infographic-layout-brief
description: Merancang struktur visual infografik, carousel edukasi, dan tata letak poster/slide berbasis hierarki informasi (aliran baca mata, rasio ruang kosong, pemetaan data ke komponen visual, serta spesifikasi aset per slot). Pakai saat pemilik punya data/artikel panjang dan ingin diubah jadi infografik, carousel Instagram, atau slide presentasi yang bersih dan mudah dibaca di layar HP.
version: 1.0.0
metadata:
  hermes:
    tags: [design, infographic, layout, visual-hierarchy, carousel]
    related_skills: [promo-graphic-design, asset-resize-revision, motion-graphic-storyboard]
  pegawai_ai:
    role: CRE-03
    reusable_by: [CRE-01, MGT-01]
    source: "Diadaptasi dari NousResearch/hermes-agent/skills/creative/baoyu-infographic dan skills/creative/claude-design (MIT; lihat THIRD_PARTY_NOTICES.md)"
---

# Blueprint Visual Infografik & Tata Letak Carousel

## When to Use
- Pemilik atau `CRE-01`/`CRE-02` menyerahkan data produk, alur cara pesan, perbandingan paket, atau ringkasan edukasi untuk divisualisasikan menjadi infografik 1 halaman atau carousel 5-8 slide.
- Perlu memastikan layout tidak penuh tulisan, jelas terbaca di layar HP, dan konsisten dengan panduan visual brand.

**Jangan dipakai:**
- Membuat poster promo tunggal sederhana -> `promo-graphic-design`.
- Mengubah ukuran aset yang sudah jadi -> `asset-resize-revision`.

## Inputs
- Konten sumber (poin data, langkah alur, tabel perbandingan, atau naskah dari `CRE-02`).
- Format & kanal tujuan (Carousel IG 4:5 `1080x1350`, Infografik Vertikal, atau Slide 16:9).
- `{{brand_guideline}}` (warna utama/aksen, font, logo) dan daftar foto/ikon nyata yang tersedia.

## Procedure
1. **Pilih Pola Visual Terbaik untuk Data:** Tentukan struktur visual paling tepat (Alur Langkah / Perbandingan Sebelum-Sesudah / Checklist / Piramida / Statistik Utama / Daftar Paket) agar pembaca paham dalam 3 detik.
2. **Kompresi Teks untuk Layar Mobile:** Pangkas paragraf panjang menjadi judul singkat (maks 6-8 kata), angka sorotan besar, dan poin ringkas (maks 12-15 kata per blok) dengan minimal 30% ruang kosong (*whitespace*).
3. **Petakan Hierarki & Grid per Bagian/Slide:** Tentukan untuk setiap blok/slide: zona judul, elemen visual utama (ikon/grafik/foto nyata), teks pendukung, warna latar/aksen dari `{{brand_guideline}}`, dan kontras teks agar mudah dibaca.
4. **Inventaris Aset Nyata:** Cocokkan tiap slot visual dengan foto/aset yang dimiliki pemilik. Jika slot butuh foto produk yang belum ada, tandai `[Butuh Foto Pemilik]` dan jangan mengarang visual produk.
5. **Susun Brief Eksekusi (atau Spesifikasi SVG/HTML Statis bila diminta):** Sertakan urutan baca, ukuran kanvas, palet kode HEX, ukuran tipografi relatif, dan CTA di panel terakhir.

## Output Format
```
BLUEPRINT INFOGRAFIK / CAROUSEL — [Judul] | Format: [Ukuran & Rasio]
1. Pola Visual & Palet Brand (Warna Utama, Aksen, Latar, Kontras)
2. Peta Tata Letak per Panel / Slide:
   Panel | Judul Singkat | Isi/Angka Kunci | Elemen Visual / Slot Foto | Catatan Layout
3. Daftar Aset Dibutuhkan ([Tersedia] vs [Perlu Disiapkan Pemilik])
4. Checklist Keterbacaan Mobile & Persetujuan Visual (L2 sebelum terbit)
```

## Guardrails & Pitfalls
- L1: menyusun blueprint visual, struktur panel, dan draft tata letak. L2: publikasi final atau revisi panduan identitas brand.
- Dilarang memadatkan teks panjang ke satu gambar hingga ukuran huruf tidak terbaca di layar HP.
- Dilarang memanipulasi angka statistik atau menampilkan logo sertifikasi (Halal/BPOM/SNI) tanpa bukti kepemilikan resmi usaha.

## Verification
- [ ] Pola visual sesuai jenis informasi dan nyaman dibaca di layar HP.
- [ ] Semua warna/gaya merujuk `{{brand_guideline}}` (atau ditandai sebagai usulan bila belum ada).
- [ ] Setiap slot foto ditandai jelas ketersediaannya.
