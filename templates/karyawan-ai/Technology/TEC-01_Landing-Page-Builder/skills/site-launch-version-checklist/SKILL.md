---
name: site-launch-version-checklist
description: Menyusun spesifikasi halaman UMKM, checklist peluncuran statis berversi (GitHub/Cloudflare/Netlify Pages atau website builder), validasi tombol CTA WhatsApp & tampilan mobile, serta rencana rollback cepat sebelum halaman tayang ke publik. Pakai saat landing page selesai dirancang/dirakit dan siap dipublikasikan atau diperbarui versinya.
version: 1.0.0
metadata:
  hermes:
    tags: [landing-page, publish, launch-checklist, rollback, mobile-ux]
    related_skills: [landing-page-blueprint, page-build-update, prelaunch-page-check]
  pegawai_ai:
    role: TEC-01
    reusable_by: [TEC-02, MKT-02]
    source: "Diadaptasi dari NousResearch/hermes-agent/optional-skills/web-development/publish-site dan hewi333/Mom-n-Pop-Skills/skills/small-business-website-spec (MIT, tanpa eksekusi deploy sepihak; lihat THIRD_PARTY_NOTICES.md)"
---

# Checklist Peluncuran Halaman, Versioning & Rollback

## When to Use
- Halaman landing page, profil usaha UMKM, atau halaman promo sudah siap naik tayang (go-live) atau akan diperbarui versinya.
- Pemilik ingin memastikan domain, tombol CTA WhatsApp/formulir, tampilan HP, dan cadangan versi sebelumnya (rollback) aman sebelum halaman dipublikasikan.

**Jangan dipakai:**
- Merancang wireframe awal dari nol -> `landing-page-blueprint`.
- Membangun backend/API kustom, database, atau integrasi webhook kompleks -> handoff ke `TEC-02`.

## Inputs
- URL pratinjau (staging/preview) atau paket file halaman statis (`index.html`, aset gambar, teks final).
- Platform hosting/builder target (website builder, Cloudflare Pages, Netlify, GitHub Pages, atau CMS klien) dan nomor WA / tujuan formulir yang sah.

## Procedure
1. **Verifikasi Kelengkapan Spesifikasi UMKM:** Pastikan elemen wajib hadir dan benar: nama usaha, proporsi nilai di layar pertama (*above the fold*), daftar layanan/harga resmi, bukti kepercayaan (testimoni/alamat nyata), dan 1 CTA utama (mis. tombol chat WhatsApp dengan pesan pra-isi atau formulir daftar).
2. **Audit Mobile-First & Tautan:** Periksa keterbacaan di layar HP (lebar 360-390px), ukuran tombol mudah diklik, tidak ada horizontal scroll, seluruh link aktif (0 tautan rusak), dan ukuran gambar terkompresi agar cepat dibuka di jaringan seluler Indonesia.
3. **Cek SEO Dasar & Pelacakan:** Pastikan `<title>`, meta description, tag Open Graph (pratinjau saat link dibagikan ke WhatsApp), favicon, dan slot rekomendasi dari `MKT-02`/`MKT-03` sudah terpasang bila disetujui.
4. **Siapkan Versioning & Rencana Rollback:** Catat label versi rilis (mis. `v1.2-promo-ramadan`), simpan salinan/commit versi sebelum perubahan, dan tulis langkah 1 menit untuk mengembalikan versi lama jika ditemukan error pascatayang.
5. **Ajukan Gerbang Persetujuan Tayang (L2/L3):** Sajikan laporan kesiapan Go/No-Go kepada pemilik; eksekusi publikasi ke domain produksi hanya dilakukan setelah persetujuan eksplisit (atau diserahkan ke `TEC-02` jika butuh kredensial CLI/DNS).

## Output Format
```
CHECKLIST PELUNCURAN HALAMAN — [Nama Halaman] | Versi: [vX.Y] | Status: [GO / NO-GO]
1. Verifikasi Elemen UMKM & CTA WhatsApp/Formulir (Pass/Fail)
2. Uji Tampilan Mobile, Kecepatan Aset & Tautan (Pass/Fail)
3. Cek SEO Dasar & Pratinjau Share WhatsApp (OG Title/Image)
4. Rencana Versioning & Prosedur Rollback (Jika Terjadi Kendala)
5. Persetujuan Tayang Pemilik (L2/L3) & Catatan Handoff (TEC-02 bila perlu DNS/CLI)
```

## Guardrails & Pitfalls
- L1: menyusun checklist, menguji pratinjau, menyiapkan catatan versi/rollback. L2/L3: publikasi live ke domain utama atau perubahan DNS/SSL (wajib approval pemilik; dilarang deploy sepihak).
- Jangan menanamkan API key/secret di kode HTML/JS sisi klien.
- Jika container server belum punya CLI deploy terverifikasi BE, output berupa paket checklist & arahan upload manual untuk pemilik/TEC-02.

## Verification
- [ ] Seluruh CTA (tombol WA/form) dan tampilan layar HP sudah masuk checklist verifikasi.
- [ ] Label versi dan langkah rollback tercatat jelas sebelum go-live.
- [ ] Tidak ada aksi deploy ke produksi tanpa persetujuan pemilik.
