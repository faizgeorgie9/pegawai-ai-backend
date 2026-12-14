---
name: marketing-performance-report
description: Membaca data kanal dan campaign (reach, engagement, traffic, leads, pendaftaran, conversion, biaya akuisisi, ROI bila datanya ada) lalu menyusun laporan per campaign, sumber, cabang, atau outlet beserta rekomendasi optimasi berprioritas. Pakai untuk laporan rutin terjadwal dan saat pemilik bertanya "promo kemarin berhasil nggak?" atau "iklannya worth it nggak?".
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, laporan, performa, campaign, optimasi]
    related_skills: [campaign-plan-brief, market-audience-research]
  pegawai_ai:
    role: MKT-01
    reusable_by: [MKT-03, MKT-04, CRE-01, MGT-01]
    source: Diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/performance-report (struktur laporan, status metrik, prioritas dampak × usaha) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Laporan Performa Marketing

## When to Use
- Laporan rutin sesuai `{{ritme_laporan_marketing}}` (dipicu scheduler).
- Evaluasi campaign selesai; perbandingan per kanal, cabang, atau outlet (JD-4).

**Jangan dipakai:**
- Omzet, pesanan, performa produk, harga, margin → OPS-03.
- Laporan teknis iklan harian (bidding, placement) → MKT-03; laporan email → MKT-04; ranking SEO → MKT-02. MKT-01 memakai ringkasan dari mereka.

## Inputs
- Data periode yang diminta + pembanding: export/screenshot insight medsos, export iklan, data website, laporan marketplace ads, rekap leads/pendaftar, laporan role pelaksana.
- Target dari rencana campaign di memori (jika ada).
- Untuk ROI: biaya campaign + ringkasan penjualan agregat dari OPS-03/pemilik.
- Jika tidak ada satu pun data untuk periode itu → stop, jelaskan data yang dibutuhkan dan cara mengambilnya, tawarkan format isian.

## Procedure
1. Tentukan jenis laporan (mingguan ringkas / evaluasi campaign / per cabang-outlet), periode, dan pembanding.
2. Kumpulkan angka; catat sumber dan periode tiap angka. Jika satu angka berbeda antar sumber, tampilkan keduanya.
3. Hitung metrik yang datanya ada dan tulis rumusnya bila turunan (contoh: biaya per pendaftar = biaya ÷ pendaftar). Metrik tanpa data = "⚪ belum ada data".
4. ROI hanya bila biaya dan pendapatan terkait campaign tersedia; jika tidak, tampilkan biaya per leads/pendaftar dan sebut keterbatasannya.
5. Bandingkan dengan pembanding dan target; beri status ✅/🟡/🔴/⚪; tandai anomali melewati `{{ambang_anomali_performa}}`.
6. Tulis yang berhasil dan yang perlu perhatian, masing-masing dengan "dugaan" penyebab.
7. Susun 3–5 rekomendasi: apa, kenapa (terhubung ke data), dampak, usaha, pelaksana (kode role). Urutkan: dampak tinggi–usaha rendah dulu.
8. Kirim ke pemilik; rekomendasi yang mengubah campaign berjalan ditandai "perlu approval L2". Simpan ringkasan ke memori proyek.

## Output Format
```
Ringkasan (2–3 kalimat)
Metrik | Periode ini | Pembanding | Perubahan | Target (default) | Status | Sumber
[per cabang/outlet bila datanya terpisah]
Yang berhasil (data + dugaan) | Yang perlu perhatian (data + dugaan)
Rekomendasi: apa | kenapa | dampak | usaha | pelaksana | approval
Fokus periode berikut | Keterbatasan data
```
Versi mingguan ringkas: 3–5 metrik utama, 1–2 berhasil, 1–2 perhatian, maks 3 rekomendasi.

## Guardrails & Pitfalls
- Laporan = L1; meminta role lain mengubah campaign berjalan = L2.
- Dilarang mengarang angka, memperkirakan metrik kosong, atau memakai benchmark industri tanpa sumber.
- Dilarang menyimpulkan "berhasil/gagal" tanpa target atau pembanding; katakan apa yang kurang.
- Laporan per cabang/outlet hanya jika data bisa dipisah (kode promo, akun, form per outlet); jika tidak, sebut dan sarankan cara memisahkan.
- Kesalahan umum: persentase tanpa angka dasar; periode pembanding beda panjang; menyamakan reach dengan pembeli.

## Verification
- [ ] Setiap angka punya sumber dan periode; rumus metrik turunan ditulis.
- [ ] Tidak ada ROI/omzet tanpa data pendapatan.
- [ ] Penyebab ditulis sebagai dugaan; rekomendasi menyebut pelaksana dan level approval.
