---
name: asset-resize-revision
description: 'Mengolah desain yang sudah disetujui menjadi variasi ukuran dan format per platform, menjalankan revisi dari masukan pemilik dengan cek batas identitas visual, mencatat versi, dan menyiapkan paket file final. Pakai saat pemilik bilang "buatin juga versi story/marketplace/banner web", "revisi: logonya kecilin, harganya ganti", atau "kirim file finalnya".'
version: 1.0.0
metadata:
  hermes:
    tags: [content-creative, resize, revisi, file-final, format-platform]
    related_skills: [promo-graphic-design, motion-graphic-storyboard]
  pegawai_ai:
    role: CRE-03
    reusable_by: [CRE-04, TEC-01, MKT-03]
    source: 'Dibuat sendiri'
---

# Variasi Ukuran, Revisi & File Final

## When to Use
- Menyiapkan variasi ukuran, format, dan file final (JD-4) serta spesifikasi format tiap platform (JD-2).
- Mengelola revisi berdasarkan masukan dan batas identitas visual (JD-4), untuk aset diam maupun bergerak.

**Jangan dipakai:**
- Desain baru dari nol atau konsep baru → `promo-graphic-design` / `motion-graphic-storyboard`.
- Mengunggah/menjadwalkan ke media sosial atau marketplace → pemilik atau CRE-01 (CRE-03 tidak memublikasikan).

## Inputs
- Desain sumber yang sudah disetujui (atau versi terakhir) + catatan versi di memori.
- Daftar ukuran/platform tujuan (default dari `{{kanal_visual_utama}}`) atau masukan revisi.
- `{{panduan_visual}}`, `{{format_file_default}}`, `{{batas_putaran_revisi}}`.
- Masukan revisi tidak jelas ("bikin lebih wah") → tanya 1–2 pertanyaan dengan pilihan konkret (contoh: "judul lebih besar, atau warna latar lebih terang?").

## Procedure
1. Pastikan versi sumber yang benar (nomor versi, tanggal). Sumber belum disetujui → sebutkan, tetap boleh dikerjakan sebagai draft.
2. **Revisi:** pisahkan tiap masukan menjadi poin bernomor. Tandai tiap poin: ✅ dalam panduan; ⚠️ mengubah identitas visual (warna utama, logo, font brand) = L3, tidak dijalankan dan ditawarkan alternatif dalam panduan; ❓ mengubah isi (harga, klaim, teks) = cek ke KB/CRE-02.
3. Jalankan poin ✅ (dan ❓ yang sudah terkonfirmasi). Naikkan nomor versi.
4. **Variasi ukuran:** susun ulang layout per rasio (bukan diregangkan/dipotong mentah); jaga hierarki dan zona aman tiap platform; foto produk tetap utuh.
5. Format file sesuai kegunaan (default `{{format_file_default}}`): PNG/JPG untuk media sosial & marketplace, PDF untuk cetak/katalog (cek resolusi; bleed bila diminta percetakan), MP4/GIF untuk animasi, file sumber bila tool mendukung.
6. Beri nama file rapi: `<brand>_<aset>_<platform>_<ukuran>_v<nomor>.<ext>`.
7. Cek setiap file (Verification). Putaran revisi melewati `{{batas_putaran_revisi}}` → tawarkan konfirmasi ulang brief sebelum lanjut.
8. Kirim paket + catatan revisi sebagai DRAFT FINAL; status "Final" hanya setelah pemilik menyetujui (L2). Catat ke memori.

## Output Format
```
Catatan revisi v<lama> → v<baru>:
| No | Masukan | Status (✅/⚠️ L3/❓) | Yang dilakukan |
Paket file:
| File | Platform | Ukuran px/mm | Format | Catatan |
Status: DRAFT FINAL, menunggu persetujuan pemilik
```

## Guardrails & Pitfalls
- Resize & revisi dalam panduan = L1. Menetapkan file sebagai final untuk dipakai publik = L2. Perubahan identitas visual = L3 (pemilik/manusia).
- Tidak memublikasikan, mengunggah ke akun klien, atau menimpa file milik klien tanpa persetujuan (menulis ke Drive klien = L2).
- Revisi yang mengubah harga/klaim tidak boleh diambil dari chat begitu saja bila bertentangan dengan KB → konfirmasi ke pemilik.
- Kesalahan umum: versi lama terkirim; teks terpotong di versi story; logo jadi terlalu kecil di 1:1; nama file acak.

## Verification
- [ ] Setiap ukuran sesuai tabel platform; teks di zona aman; tidak ada distorsi.
- [ ] Semua poin revisi berstatus jelas; tidak ada perubahan identitas tanpa persetujuan.
- [ ] Nomor versi, nama file, dan format benar; status final hanya setelah persetujuan.
