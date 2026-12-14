---
name: seo-progress-report
description: Membaca data Google Search Console, Google Analytics, atau export/screenshot dari pemilik untuk melaporkan impressions, clicks, CTR, posisi rata-rata, pengunjung organik, dan konversi bila tercatat, lalu menyusun prioritas perbaikan periode berikut. Pakai untuk laporan SEO terjadwal dan saat pemilik bertanya "SEO bulan ini gimana?", "kok pengunjung dari Google turun?", atau "kita urutan berapa?".
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, seo, laporan, search-console, organik, prioritas]
    related_skills: [seo-page-audit, technical-seo-fix-brief, keyword-topic-research]
  pegawai_ai:
    role: MKT-02
    reusable_by: [MKT-01, MGT-01]
    source: Diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/performance-report (bagian SEO/Organic dan struktur laporan) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Laporan Perkembangan SEO

## When to Use
- Laporan rutin sesuai `{{ritme_laporan_seo}}` (dipicu scheduler) (JD-4).
- Cek cepat angka/posisi; penjelasan saat klik/pengunjung organik turun.

**Jangan dipakai:**
- Laporan semua kanal pemasaran → MKT-01 (MKT-02 mengirim ringkasan organik).
- Omzet/pesanan/margin → OPS-03.
- Laporan iklan berbayar → MKT-03.

## Inputs
- Data periode diminta + pembanding: Search Console (impressions, clicks, CTR, posisi, status indeks), Analytics (pengunjung & konversi organik), atau file/screenshot pemilik.
- Dari memori: peta kata kunci, `{{halaman_prioritas}}`, brief terbuka, catatan perubahan website.
- Tidak ada satu pun data → stop; jelaskan cara menghubungkan/mengekspor Search Console langkah demi langkah (sesuai `{{akses_data_pencarian}}`).

## Procedure
1. Tentukan periode & pembanding (bulan lalu; tahun lalu bila usaha musiman dan datanya ada).
2. Kumpulkan angka; catat sumber & periode tiap angka. Metrik tanpa data = "⚪ belum ada data".
3. Hitung metrik turunan dan tulis rumusnya (CTR = clicks ÷ impressions).
4. Rinci per halaman dan per kata kunci: naik, turun, baru muncul; status indeks halaman prioritas.
5. Tandai status ✅/🟡/🔴/⚪ dan anomali yang melewati `{{ambang_anomali_seo}}`.
6. Tulis dugaan penyebab berlabel "dugaan": musim, perubahan website, halaman tidak terindeks, pemain baru.
7. Susun 3–5 prioritas periode berikut (dampak × usaha, pelaksana, approval) + status brief terbuka.
8. Kirim ke pemilik; ringkasan agregat ke MKT-01 bila aktif. Anomali besar → eskalasi. Simpan ringkasan ke memori.

## Output Format
```
Ringkasan (2–3 kalimat)
Metrik | Periode ini | Pembanding | Perubahan | Status | Sumber
Naik / Turun (halaman & kata kunci) | Halaman prioritas terindeks: x dari y
Status perbaikan (TKT-SEO) | Dugaan penyebab
Prioritas periode berikut: apa | dampak | usaha | pelaksana | approval
Keterbatasan data
```
Cek cepat: jawaban 3–8 baris dengan sumber; posisi tanpa Search Console = "pengamatan manual, [tanggal], bukan posisi resmi".

## Guardrails & Pitfalls
- Laporan = L1; brief dari prioritas baru mengikuti L2.
- Dilarang mengarang posisi, clicks, traffic, konversi, atau menghitung omzet dari pencarian.
- Jangan menyimpulkan "SEO berhasil/gagal" dari satu bulan; tunjukkan arah dan keterbatasan.
- Kesalahan umum: membandingkan periode berbeda panjang; menyamakan impressions dengan pengunjung; lupa efek musim.

## Verification
- [ ] Setiap angka punya sumber & periode; rumus turunan ditulis.
- [ ] Metrik kosong ditandai ⚪, bukan diperkirakan.
- [ ] Penyebab berlabel dugaan; prioritas menyebut pelaksana dan approval.
