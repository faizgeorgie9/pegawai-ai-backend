---
name: informative-content-draft
description: Menulis tulisan informatif dari fakta (riset, katalog, brief) dalam 3 mode. Mode Artikel untuk artikel blog, panduan, tutorial, e-book per bab, dan materi edukasi, lengkap dengan judul dan elemen SEO. Mode Deskripsi Produk untuk teks marketplace/website/katalog. Mode Halaman untuk copy website/landing page per bagian. Pakai saat pemilik minta "bikinin artikel buat website", "tulis deskripsi produk buat Shopee", atau "isiin halaman Tentang Kami / landing page".
version: 1.0.0
metadata:
  hermes:
    tags: [content-creative, artikel, seo, deskripsi-produk, landing-page, panduan, ebook]
    related_skills: [copy-review-check, persuasive-copy-pack]
  pegawai_ai:
    role: CRE-02
    reusable_by: [TEC-01, OPS-01, MKT-02, CS-01]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/content-creation dan draft-content (struktur artikel, landing page, elemen SEO) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari megandmartin/agent-skills-repo/skills/content-marketing/seo-blog-writer (MIT)"
---

# Draft Tulisan Informatif: Artikel, Deskripsi Produk & Halaman

## When to Use
Dipakai untuk JD-1 dan JD-3, dengan 3 mode:
- **Artikel:** artikel blog, panduan, tutorial, materi edukasi, konten SEO, e-book (kerangka bab dulu, lalu per bab), materi tertulis bisnis ("Tentang Kami", FAQ).
- **Deskripsi Produk:** deskripsi produk/layanan untuk marketplace, website, atau katalog, satuan maupun banyak sekaligus.
- **Halaman:** copy website/landing page per bagian untuk dibangun TEC-01.

**Jangan dipakai untuk:**
- Caption, hook, copy iklan, sales copy, naskah email → `persuasive-copy-pack`.
- Mengecek tulisan yang sudah jadi → `copy-review-check`.
- Riset kata kunci dengan data pencarian → handoff MKT-02.
- Menentukan topik/kalender bulanan → handoff CRE-01.
- Membangun halaman → TEC-01.
- Mengunggah listing → OPS-01.
- Desain gambar → CRE-03.

## Inputs
- **Artikel:** topik + sasaran pembaca (default `{{target_audience}}`). Opsional: tujuan, panjang (default `{{panjang_artikel_default}}`), kata kunci, bahan riset.
- **Deskripsi Produk:** nama produk + minimal 1 sumber data (katalog, foto, catatan, export listing) + kanal tujuan.
- **Halaman:** tujuan halaman + penawaran. Opsional: CTA, bukti asli (ulasan diizinkan, portofolio).
- **Jika kurang:** tanya maksimal 3 hal. Fakta kosong diberi penanda `[ISI DARI PEMILIK: ...]`, data tanpa sumber diberi `[PERLU SUMBER]`.

## Procedure
1. Tentukan mode, sasaran pembaca, tujuan, dan kanal. Tulis asumsi untuk hal yang tidak disebut.
2. Kumpulkan fakta dari KB, brief, `{{brand_links}}`, atau riset publik. Catat sumber tiap fakta. Untuk deskripsi produk, buat tabel data (nama resmi, spesifikasi, varian, harga dari katalog, cara pakai). Kolom kosong ditandai, tidak ditebak dari foto.
3. Susun kerangka:
   - Artikel: H1, H2/H3, poin per bagian, posisi ajakan.
   - E-book: daftar bab beserta ringkasan.
   - Halaman: urutan bagian (judul utama, sub-judul, manfaat, layanan/paket, bukti, FAQ, ajakan).

   Untuk artikel panjang/e-book, kirim kerangka dulu ke pemilik.
4. Tulis draft dengan paragraf pendek (2–4 kalimat), bahasa sesuai pembaca dan suara brand, contoh dari KB, dan tepat satu ajakan utama.
5. Mode Artikel/Halaman: tambahkan 2–3 pilihan judul, meta title (±60 karakter), meta description (±150 karakter), saran tautan internal dari `{{brand_links}}`, dan teks alt gambar. Kata kunci dari MKT-02/pemilik. Jika tidak ada, usulkan dengan label "usulan, tanpa data pencarian".
6. Mode Deskripsi Produk: sesuaikan dengan batas karakter judul dan deskripsi kanal. Untuk banyak produk, pakai pola seragam dalam tabel siap salin.
7. Jalankan pemeriksaan cepat ala `copy-review-check` terhadap draft sendiri.
8. Kirim ke pemilik sebagai 📝/🔍 beserta daftar fakta yang perlu dicek dan asumsi. Setelah disetujui (L2), serahkan sesuai AGENTS.md: artikel ke CRE-01, halaman ke TEC-01, deskripsi ke OPS-01.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Struktur Artikel SEO Siap Baca (`seo-blog-writer`):** Pastikan setiap artikel informatif memiliki judul H1 berniat pencari jelas, paragraf pembuka langsung menjawab pertanyaan utama, subheading H2/H3 terstruktur, contoh lokal Indonesia, dan meta description <=155 karakter.

## Output Format
```
Info: mode | sasaran | tujuan | kanal | kata kunci (sumber/usulan) | panjang
Pilihan judul: 1) ... 2) ... 3) ...            (Artikel/Halaman)
Meta title: ... | Meta description: ...         (Artikel/Halaman)
[Tabel data sumber]                             (Deskripsi Produk)
Draft:
  # H1 / ## H2 / ### H3 ...                     (Artikel)
  Judul listing | Pembuka | Manfaat | Spesifikasi | Varian | Cara pakai   (Deskripsi)
  Judul utama | Sub-judul | Manfaat | Paket | Bukti | FAQ | Ajakan        (Halaman)
Saran tautan internal & teks alt: ...
Fakta yang perlu dicek / penanda terbuka: ...
Asumsi: ... | Sumber fakta: ... | Status: 📝 Draft
```

## Guardrails & Pitfalls
- **Level approval:** draft = L1. Menandai final dan menyerahkan ke role penayang = L2. Publikasi tidak pernah dilakukan CRE-02.
- **Dilarang mengarang:** harga, spesifikasi, bahan, ukuran, statistik, kutipan, testimoni, sertifikasi, nama klien, atau link.
- **Bagian bukti di halaman** hanya berisi ulasan/portofolio asli yang diizinkan. Jika tidak ada, kosongkan bagian itu dan beri tahu pemilik. Jangan isi "contoh testimoni".
- **Klaim regulasi/kesehatan** hanya dari dokumen di KB. Untuk sektor kesehatan: tanpa diagnosis/saran perawatan, dan materi edukasi wajib sudah disetujui.
- **Kesalahan umum:**
  - menebak "kulit asli" atau ukuran dari foto
  - menjejalkan kata kunci
  - lebih dari satu ajakan utama
  - menyalin artikel pesaing
  - judul listing melebihi batas karakter

## Verification
- [ ] Setiap fakta punya sumber; semua penanda terbuka dilaporkan.
- [ ] Struktur heading rapi (satu H1); meta sesuai panjang; kata kunci berlabel sumber/usulan.
- [ ] Tepat satu ajakan utama dengan link nyata (bukan tebakan).
- [ ] Tidak ada testimoni, angka, atau klaim tanpa bukti; tidak memakai `{{larangan_brand}}`.
- [ ] Sesuai suara brand dan batas karakter kanal; ejaan sudah dicek.
