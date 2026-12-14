---
name: financial-ratio-health
description: Menghitung rasio kesehatan keuangan UMKM (margin kotor/bersih, rasio biaya operasional, umur piutang/AR aging, runway kas, dan titik impas) serta menyusun spesifikasi workbook Excel berformula tanpa angka hardcode. Pakai saat pemilik bertanya "keuangan usaha saya sehat nggak?", "margin aman berapa?", "berapa bulan kas kuat bertahan?", atau minta template spreadsheet berformula.
version: 1.0.0
metadata:
  hermes:
    tags: [finance, rasio-keuangan, ar-aging, runway-kas, excel-formula]
    related_skills: [cashflow-profit-report, bookkeeping-reconciliation, receivable-payable-tracker]
  pegawai_ai:
    role: FIN-01
    reusable_by: [MGT-01, OPS-03]
    source: "Diadaptasi dari hewi333/Mom-n-Pop-Skills/skills/financial-analysis (MIT) dan kaidah workbook berformula NousResearch/hermes-agent/optional-skills/finance/excel-author (Apache-2.0, tanpa script eksekusi; lihat THIRD_PARTY_NOTICES.md)"
---

# Cek Kesehatan Rasio Keuangan & Spesifikasi Workbook

## When to Use
- Pemilik ingin evaluasi kesehatan usaha secara menyeluruh (margin kotor, margin bersih, rasio beban tetap, umur piutang, dan ketahanan kas/runway).
- Pemilik meminta struktur spreadsheet/workbook `.xlsx` bulanan yang rapi dengan formula otomatis (bukan angka ketikan statis).
- Data berasal dari buku kas internal, ekspor POS/kasir, atau laporan laba-rugi sederhana dalam Rupiah.

**Jangan dipakai:**
- Mencatat nota harian atau mencocokkan mutasi bank -> `bookkeeping-reconciliation`.
- Menagih piutang atau membuat jadwal bayar utang -> `receivable-payable-tracker`.
- Perhitungan pajak resmi (PPh/PPN) atau laporan audit -> wajib akuntan/konsultan pajak manusia (L3).

## Inputs
- Ringkasan pemasukan, HPP/biaya bahan, biaya operasional tetap (gaji, sewa, listrik), saldo kas aktual saat ini, dan daftar piutang belum cair.
- Periode perbandingan (minimal 1 bulan; ideal 3 bulan terakhir untuk melihat tren).
- `{{kategori_transaksi}}` dan `{{batas_selisih_anggaran}}`.

## Procedure
1. Verifikasi kelengkapan komponen wajib: omzet, HPP, beban operasional, saldo kas awal/akhir, dan piutang. Jika ada komponen kosong (mis. HPP belum dicatat), tampilkan status `Data belum lengkap` pada rasio terkait dan jangan menebak angka.
2. Hitung ulang seluruh rasio utama dengan alat hitung dalam format Rupiah dan persentase:
   - Margin Kotor = `(Omzet - HPP) / Omzet`
   - Margin Bersih Operasional = `(Omzet - HPP - Beban Operasional) / Omzet`
   - Rasio Beban Operasional terhadap Omzet = `Beban Operasional / Omzet`
   - Runway Kas = `Saldo Kas Usaha / Rata-rata Pengeluaran Bulanan` (dalam bulan)
   - Komposisi Umur Piutang (`0-30 hari`, `31-60 hari`, `>60 hari`)
3. Bandingkan hasil antar-periode yang tersedia (mis. bulan ini vs bulan lalu) dan tandai indikator risiko: kas < 2 bulan pengeluaran, piutang > 60 hari meningkat, atau margin turun tajam.
4. Jika pemilik meminta file/template Excel, susun struktur tab standar berdisiplin formula (tanpa menyalin script eksternal): tab `Asumsi`, `Rekap_Transaksi`, `Laba_Rugi`, dan `Arus_Kas`, di mana setiap sel subtotal dan rasio memakai formula dinamis (`=SUM(...)`, `=IFERROR(...)`), bukan angka hardcode.
5. Sajikan ringkasan eksekutif dalam bahasa pemilik UMKM, 3 prioritas perbaikan kas/margin yang konkret, serta disclaimer laporan internal.

## Output Format
```
CEK KESEHATAN KEUANGAN [Periode]
Ringkasan Status: [Sehat / Perlu Perhatian / Kritis Kas]
Indikator | Periode Ini | Periode Lalu | Status | Catatan
- Omzet & Margin Kotor (%)
- Beban Operasional & Margin Bersih (%)
- Saldo Kas & Estimasi Runway (bulan)
- Piutang Macet (>60 hari)
3 Prioritas Tindak Lanjut: [1..3 langkah konkret]
[Opsional] Spesifikasi Formula Workbook Excel (Tab & Rumus Utama)
Catatan: Pegangan internal, bukan laporan audit/pajak resmi.
```

## Guardrails & Pitfalls
- L1: hitung rasio, analisis tren, susun spesifikasi formula spreadsheet. L2: tulis/ekspor ke file Sheets/Excel klien. L3: keputusan pinjaman, penentuan harga jual, penghapusan piutang, atau pelaporan pajak.
- Dilarang memakai angka benchmark pasar AS; bandingkan dengan histori usaha sendiri atau target internal pemilik.
- Dilarang menyentuh kanal WhatsApp (khusus `CS-01`); laporkan via Telegram, Web Dashboard, atau Email.
- Kesalahan umum: memasukkan uang pribadi (prive) ke beban operasional sehingga margin tampak semu.

## Verification
- [ ] Semua rasio dihitung ulang dengan alat hitung dan sumber angkanya jelas.
- [ ] Komponen tanpa data ditandai kosong/belum tersedia, bukan dikarang.
- [ ] Setiap spesifikasi subtotal Excel menggunakan formula dinamis, bukan angka hardcode.
- [ ] Disclaimer laporan internal tercantum di bagian bawah.
