---
name: ads-optimization-plan
description: 'Menganalisis hasil iklan dan menyusun 3–5 rekomendasi optimasi berprioritas (audiens, materi, bidding, penempatan, alokasi budget), masing-masing dengan dampak rupiah per bulan, metrik yang dipantau, dan blok persetujuan; juga dipakai untuk evaluasi campaign selesai. Pakai saat pemilik tanya "iklan mana yang dimatiin?", "budget dinaikin hasilnya nambah?", "worth it nggak?", atau "gimana hasil promo kemarin?".'
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, iklan-berbayar, optimasi, evaluasi, alokasi-budget]
    related_skills: [ads-performance-check, ads-campaign-plan, ad-launch-prep]
  pegawai_ai:
    role: MKT-03
    reusable_by: [MKT-01]
    source: 'Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/ad-manager (SKILL.md langkah 2–4, reference/diagnostics.md, reference/change_playbook.md, reference/gotchas.md) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)'
---

# Rencana Optimasi Iklan

## When to Use
- Pemilik minta saran perbaikan, keputusan jeda/naik/pindah anggaran (JD-4).
- Evaluasi campaign yang sudah selesai.
- Lanjutan dari `ads-performance-check` bila data sudah cukup.

**Jangan dipakai:**
- Data di bawah minimum (default: <7 hari untuk campaign baru) → laporkan apa adanya, tahan rekomendasi perubahan.
- Masalah ada di landing page, copy, atau penawaran → analisis di sini, perbaikan diserahkan ke TEC-01, CRE-02, MKT-01/OPS-03.
- Margin/harga/diskon → OPS-03.

## Inputs
- Data per campaign/kelompok/iklan: spend, hasil, biaya per hasil, CTR, CPC, frekuensi; periode + pembanding (rata-rata 4 minggu atau periode sebelumnya).
- Rencana, target, dan anggaran disetujui dari memori.
- Opsional: rekap leads/penjualan agregat (MKT-05/OPS-03/pemilik) untuk menguji angka platform dan menghitung ROAS.
- Kurang data → sebut data yang perlu dan cara mengambilnya.

## Procedure
1. Cek minimum data (default): 7 hari campaign baru; 30 hari atau 50 hasil sebelum jeda/pindah anggaran; 1.000 tayangan & 15 hasil per variasi untuk menyatakan pemenang; 3 minggu untuk tren.
2. Baca dari atas ke bawah: akun → campaign → kelompok → iklan. Per campaign: biaya, hasil, biaya per hasil, arah tren.
3. Bandingkan angka platform dengan rekap leads/penjualan bila ada; tampilkan keduanya, sebut selisih, pegang angka yang lebih hati-hati.
4. Cari pola: spend naik + biaya per hasil naik (audiens jenuh); frekuensi naik + CTR turun (materi lelah); CTR bagus + konversi lemah (halaman/penawaran); satu campaign >70% hasil (rawan); campaign tanpa pelacakan (⚪).
5. Susun 3–5 rekomendasi: apa (nama persis), kenapa (angka), dampak rupiah per bulan, metrik yang dipantau 7 hari ke depan, pelaksana (MKT-03 atau kode role lain). Urutkan: yang menghemat uang dulu, lalu dampak tinggi–usaha rendah.
6. Untuk setiap perubahan uang/targeting: satu blok persetujuan. Dalam anggaran disetujui = L2; menambah total = L3. Kenaikan maks 20–30% per langkah (default). Jeda menyebut hasil yang ikut hilang.
7. Pemilik bilang "jalankan semua" → sebut total dampak rupiah dalam satu baris, minta konfirmasi atas angka itu, lalu jalankan satu per satu.
8. Setelah dijalankan: catat, tetapkan tanggal cek ulang dan tanda bahwa perubahan itu keliru; kirim ringkasan ke MKT-01. Evaluasi campaign selesai: tambahkan pelajaran (yang berhasil/gagal) ke memori long-term.

## Output Format
```
Vonis (1–2 kalimat)
Campaign | Spend | Hasil | Biaya/hasil | Frekuensi | Status | Sumber
Angka platform vs rekap (bila ada) + pegangan
Rekomendasi: # | Apa | Kenapa (angka) | Dampak Rp/bulan | Pantau | Pelaksana | Level
Keterbatasan data | Tanggal cek ulang

Blok persetujuan (satu per perubahan):
Perubahan   : <nama persis di akun iklan>
Biaya kini  : Rp… per bulan (Rp… per hari)
Sesudah     : Rp… per bulan (Rp… per hari)
Selisih     : +/− Rp… per bulan; dugaan dampak ke hasil (termasuk hasil yang hilang bila dijeda)
Bisa batal? : Ya/Tidak, dan caranya
Level       : L2 / L3
Setuju?
```

## Guardrails & Pitfalls
- Rekomendasi = L1; menjalankan = L2 per perubahan; menambah total anggaran = L3.
- Dilarang: ROAS tanpa nilai penjualan; satu angka ROI gabungan; persentase tanpa rupiah; menyarankan tambah uang ke campaign yang biaya per hasilnya terus naik; menjeda satu-satunya campaign yang menghasilkan tanpa menyebutnya.
- Penyebab selalu "dugaan".
- Kesalahan umum: membaca dua minggu naik-turun sebagai tren; mengganti iklan padahal masalahnya di halaman tujuan; menaikkan anggaran dua kali lipat sekaligus.

## Verification
- [ ] Minimum data dicek dan disebut; rekomendasi di bawah minimum ditahan.
- [ ] Setiap rekomendasi punya dampak rupiah, metrik pantau, pelaksana, level.
- [ ] Satu blok persetujuan per perubahan; total ≤ anggaran disetujui kecuali ditandai L3.
