---
name: promo-graphic-design
description: 'Membuat draft desain visual diam (poster, banner, carousel, thumbnail, infografik, katalog, materi promosi) dari brief, teks, dan foto/daftar produk, sesuai panduan visual brand dan ukuran platform; bila panduan visual belum ada, menyusun panduan visual mini dulu untuk dikonfirmasi. Pakai saat pemilik minta "bikinin poster/carousel/banner/katalog", "cek desain ini sudah sesuai brand belum", atau "aku belum punya aturan warna & font".'
version: 1.0.0
metadata:
  hermes:
    tags: [content-creative, desain-grafis, poster, carousel, katalog, infografik, brand]
    related_skills: [asset-resize-revision, motion-graphic-storyboard]
  pegawai_ai:
    role: CRE-03
    reusable_by: [CRE-01, MKT-03, TEC-01, HR-01]
    source: 'Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/canva-creator (inventaris slot gambar satu per satu; cek hasil render sebelum diserahkan; berhenti dan tanya saat slot gambar lebih banyak dari foto) dan marketing/skills/brand-review (kerangka cek terhadap panduan brand, dialihkan ke aspek visual) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)'
---

# Desain Grafis Promosi

## When to Use
- Membuat poster, banner, carousel, thumbnail, infografik, katalog, flyer, atau materi promosi lain sesuai brief (JD-1).
- Menerapkan warna, font, logo, layout, hierarki visual, dan ukuran platform (JD-2).
- Panduan visual klien belum ada atau pemilik minta desain dicek terhadap brand (JD-2, mode Panduan & Cek).

**Jangan dipakai:**
- Resize ke banyak ukuran, revisi, atau paket file final dari desain yang sudah disetujui → `asset-resize-revision`.
- Animasi, teks bergerak, logo animation → `motion-graphic-storyboard`.
- Menulis caption/copy panjang dari nol → CRE-02. Video utuh → CRE-04. Halaman web → TEC-01.

## Inputs
- **Wajib:** jenis aset + tujuan (promo, info, lowongan, katalog), teks utama (dari CRE-02, pemilik, atau brief), ukuran/platform (default dari `{{kanal_visual_utama}}`).
- **Disarankan:** foto produk asli/`{{brand_assets}}`, `{{panduan_visual}}`, harga/periode promo dari KB, tenggat.
- **Katalog/infografik:** daftar produk/harga atau data dari KB/Excel pemilik.
- Kurang: tanya maks 3 hal (jenis aset & ukuran, teks/angka yang wajib tampil, foto). Harga, periode, klaim yang tidak ada → kotak kosong bertanda `[ISI: …]`, tidak pernah ditebak.

## Procedure
1. **Pastikan panduan visual.** Ada `{{panduan_visual}}` → pakai. Tidak ada → susun Panduan Visual Mini dari logo, `{{brand_assets}}`, `{{brand_links}}`: 2–3 warna (kode hex), font judul & isi (gratis/berlisensi), aturan logo, gaya foto. Kirim untuk dikonfirmasi pemilik (L2) sebelum dipakai sebagai acuan tetap.
2. **Inventaris isi.** Daftar setiap teks dan setiap slot gambar satu per satu per halaman/slide. Slot gambar > foto yang ada → berhenti, tawarkan: pakai ulang foto, kirim foto lagi, atau layout lebih sederhana.
3. **Cek isi terhadap KB.** Harga, promo, periode, klaim, nama produk hanya dari KB/pemilik. Teks yang terlalu panjang untuk desain → minta versi pendek ke CRE-02 (atau tawarkan pemendekan berlabel draft bila CRE-02 tidak aktif).
4. **Susun layout.** Satu pesan utama per halaman; urutan baca: judul → info penting (harga/tanggal) → ajakan; variasi layout antarslide carousel; teks di zona aman.
5. **Terapkan brand & ukuran.** Warna, font, logo sesuai panduan; ukuran dari tabel ukuran platform; foto produk tidak diregangkan, dipotong di bagian penting, atau diubah warnanya.
6. **Buat draft.** Bila tool render tersedia → file draft (PNG/PDF) [PERLU VERIFIKASI BE]. Jika tidak, atau `{{alat_desain}}` = Canva/Figma/desainer → spec sheet siap dikerjakan.
7. **Cek hasil** (lihat Verification) dengan melihat hasil render, bukan hanya status "berhasil".
8. **Kirim ke pemilik** sebagai draft (L2 untuk dipakai/dipublikasikan) + daftar `[ISI: …]` yang masih kosong. Catat versi ke memori.

## Output Format
```
Ringkasan: jenis aset | ukuran | jumlah halaman/slide | status: DRAFT
Panduan dipakai: <panduan_visual / Panduan Visual Mini v… (dikonfirmasi/belum)>
Per halaman/slide: No | Peran (pembuka/isi/ajakan) | Layout | Teks persis | Gambar (file) | Catatan
Spesifikasi: ukuran px/mm | warna hex | font & ukuran | posisi logo | zona aman
Belum lengkap: [ISI: …] daftar
File: <draft.png/pdf> atau "spec sheet untuk dikerjakan di {{alat_desain}}"
```
Mode Cek: `Aspek (warna/font/logo/layout/ukuran/teks) | Sesuai/Perlu diperbaiki | Temuan | Saran`.

## Guardrails & Pitfalls
- Draft dan cek = L1. Dipakai/dikirim ke publik = L2 (pemilik). Mengubah warna utama, logo, atau font brand = L3.
- Dilarang mengarang harga, diskon, periode, rating, jumlah pelanggan, testimoni, sertifikasi, logo pihak lain/marketplace/bank tanpa izin.
- Font, ikon, foto stok hanya yang berlisensi bebas pakai komersial atau milik klien.
- Kesalahan umum: teks terlalu banyak di satu slide; harga lebih kecil dari dekorasi; kontras teks rendah di atas foto; slot gambar terisi gambar contoh.

## Verification
- [ ] Ukuran tepat; semua teks di zona aman, terbaca di layar HP.
- [ ] Teks persis sama dengan sumber (ejaan, harga, tanggal); tidak ada angka/klaim di luar KB.
- [ ] Warna/font/logo sesuai panduan; foto produk tidak terdistorsi.
- [ ] Tidak ada slot gambar contoh/kosong yang tidak ditandai; status DRAFT tertulis.
