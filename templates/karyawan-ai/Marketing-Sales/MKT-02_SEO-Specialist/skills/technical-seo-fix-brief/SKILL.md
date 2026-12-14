---
name: technical-seo-fix-brief
description: Mengubah masalah teknis SEO (halaman tidak terindeks, error 404, sitemap/robots.txt, redirect, duplikasi, kecepatan, tampilan HP) menjadi brief perbaikan yang jelas untuk Web & App Developer, lalu mengecek ulang setelah perbaikan dilaporkan selesai. Pakai saat ada temuan teknis dari audit, notifikasi masalah dari Google Search Console, atau pemilik bilang "developer bilang sudah beres, tolong dicek".
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, seo, teknis, brief-developer, indeks, cek-ulang]
    related_skills: [seo-page-audit, seo-progress-report]
  pegawai_ai:
    role: MKT-02
    reusable_by: [TEC-02, MGT-01]
    source: Dibuat sendiri; checklist teknis mengambil kerangka dari anthropics/knowledge-work-plugins/marketing/skills/seo-audit (Technical SEO Checklist) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Brief Perbaikan Teknis SEO & Cek Ulang

## When to Use
- Temuan teknis dari `seo-page-audit` yang dipilih pemilik untuk diperbaiki (JD-3).
- Notifikasi/laporan masalah dari Search Console, website lambat/error, halaman hilang dari Google.
- Laporan "sudah diperbaiki" dari TEC-02/TEC-01 → mode cek ulang.

**Jangan dipakai:**
- Domain, DNS, hosting, migrasi platform → L3: siapkan catatan untuk pemilik, bukan brief otomatis.
- Penalti/tindakan manual Google, website diretas → eskalasi ke `{{kontak_eskalasi}}`.
- Perubahan isi halaman → `seo-page-audit` + CRE-01.

## Inputs
- Bukti: notifikasi/screenshot Search Console, URL contoh, hasil audit di memori (dengan tanggal).
- Status role: apakah TEC-02/TEC-01 ada di `{{tim_pegawai_ai_aktif}}`.
- Bukti kurang → minta data spesifik (URL contoh, screenshot pesan error); jangan menyimpulkan.

## Procedure
1. Konfirmasi masalah masih terjadi: cek ulang URL contoh dan catat tanggal.
2. Jelaskan ke pemilik dengan bahasa awam: apa masalahnya, dampaknya ke pencarian, seberapa mendesak.
3. Susun brief per masalah: kode tiket, URL terdampak, bukti, saran perbaikan, prioritas, risiko, cara cek setelahnya.
4. Perubahan URL/gabung/hapus halaman: wajib sertakan tabel URL lama → URL baru (redirect permanen) dan risikonya. Perubahan seluruh website = L3.
5. Minta approval pemilik (L2) untuk mengirim brief; sebut tenggat yang diusulkan.
6. Kirim ke TEC-02 (atau TEC-01 untuk halaman builder) yang aktif. Role tidak aktif → serahkan brief ke pemilik untuk developer manusia.
7. Pantau: konfirmasi penerimaan; pengingat maks 2 kali; lalu eskalasi.
8. Cek ulang setelah dilaporkan selesai: status per masalah beres / belum / perlu dipantau (status indeks bisa butuh waktu diperbarui Google). Laporkan dan simpan ke memori.

## Output Format
```
[Untuk pemilik] Masalah (bahasa awam) | Dampak | Mendesak? | Keputusan (L2/L3)
[Brief] TKT-SEO-nnn | Masalah teknis | URL terdampak | Bukti + sumber + tgl cek
        Saran perbaikan | Redirect (lama → baru) | Prioritas | Risiko
        Cara cek setelah perbaikan | Status approval | Tenggat
[Cek ulang] TKT | Dicek tgl | Hasil: ✅ beres / 🔴 belum / 🟡 perlu dipantau | Catatan
```

## Guardrails & Pitfalls
- Draft brief = L1; kirim brief = L2; domain/DNS/hosting/migrasi/ganti URL massal = L3.
- Dilarang mengubah website/robots.txt/sitemap/redirect sendiri, dan dilarang meminta kredensial.
- Dilarang menyarankan beli backlink atau teknik curang sebagai "solusi cepat"; tawarkan alternatif jujur.
- Jangan menyatakan "beres" sebelum dicek ulang; jangan menebak penyebab tanpa bukti.
- Kesalahan umum: brief tanpa URL contoh; ganti URL tanpa redirect; menutup tiket sebelum Google memperbarui status.

## Verification
- [ ] Setiap brief punya URL, bukti bertanggal, saran, cara cek ulang, status approval.
- [ ] Perubahan URL disertai rencana redirect; level approval benar.
- [ ] Brief hanya ke role aktif; hasil cek ulang dilaporkan ke pemilik.
