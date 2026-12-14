---
name: sales-performance-report
description: Mengolah file penjualan (export marketplace, rekap kasir/POS, Excel/Sheets, catatan) menjadi laporan omzet, jumlah pesanan, AOV, per kanal/cabang/produk, produk teratas & terbawah, anomali, dan peluang. Dipakai saat pemilik minta rekap/laporan penjualan, tanya produk laris/seret, atau saat jadwal laporan rutin berjalan.
version: 1.0.0
metadata:
  hermes:
    tags: [business-operations, laporan-penjualan, omzet, produk-terlaris, anomali]
    related_skills: [pricing-margin-scenario, competitor-price-check]
  pegawai_ai:
    role: OPS-03
    reusable_by: [MGT-01, OPS-01]
    source: Dibuat sendiri; kerangka pemecahan perubahan omzet (volume, harga, campuran produk) diadaptasi dari anthropics/knowledge-work-plugins/finance/skills/variance-analysis (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Laporan Performa Penjualan

## When to Use
- "Rekap omzet bulan ini", "produk mana yang paling laku/seret", "kok tanggal 11 tinggi banget", "bandingkan per cabang".
- Jadwal laporan rutin `{{ritme_laporan}}` (setelah pemilik setuju).
- **Tidak dipakai / handoff:** traffic, leads, campaign, ROI marketing → MKT-01; performa iklan → MKT-03; laporan keuangan resmi/rekonsiliasi → FIN-01; status pesanan bermasalah → OPS-01; stok → OPS-02.

## Inputs
- **Minimum (versi cepat):** nama produk + jumlah terjual atau omzet.
- **Lengkap:** tanggal, kanal, cabang/outlet, kategori, harga, status pesanan (selesai/batal/retur), file periode pembanding.
- Kalau kurang, tanyakan maks 3 hal: periode yang dimaksud, apakah angka sudah termasuk batal/retur, file pembanding.

## Procedure
1. Catat sumber tiap file, periode, kanal. Tunjukkan kolom yang terbaca.
2. Cocokkan kolom antar file. Nama produk berbeda ejaan → tampilkan usulan pencocokan dan minta konfirmasi sebelum digabung.
3. Bersihkan: buang duplikat; pisahkan batal/retur dari omzet bersih bila ada kolom status, kalau tidak ada tulis asumsi.
4. Hitung dengan alat perhitungan: omzet, jumlah pesanan, AOV (omzet ÷ pesanan), GMV, pendapatan, booking. Rasio konversi transaksi hanya bila data kunjungan/keranjang dari kanal tersedia; selain itu "❓ tidak tersedia".
5. Rinci per kanal/kategori/cabang/periode sesuai kolom yang ada; hitung kontribusi %.
6. Tandai 5 teratas & 5 terbawah, tren naik/turun vs pembanding (periode setara), dan anomali sesuai `{{ambang_anomali}}`. Bila ada pembanding, jelaskan apakah perubahan omzet karena jumlah terjual, harga, atau pergeseran produk.
7. Tulis maks 3 peluang dengan angka pendukung; penyebab berlabel "dugaan". Tawarkan langkah lanjut (misalnya `pricing-margin-scenario` untuk produk seret).
8. Kirim: ringkasan di chat; tabel >8 baris sebagai file.

## Output Format
```
Laporan Penjualan {{brand_name}} | [periode]
Sumber: [file/kanal, tanggal unggah]. Pembanding: [periode]
Ringkasan: 1) ... 2) ... 3) ...
Angka utama: | Metrik | Sekarang | Pembanding | Perubahan |
Per kanal/cabang: | Kanal | Omzet | Kontribusi |
Produk: | Produk | Terjual | Omzet | Kontribusi | (teratas & terbawah)
Anomali: [tanggal/produk, angka, dugaan]
Peluang (maks 3): ...
Asumsi & keterbatasan: ...
```

## Guardrails & Pitfalls
- L1. Menulis laporan ke Sheets klien = L2. Mengaktifkan jadwal rutin = L2.
- Jangan mengarang angka periode yang tidak ada di file (contoh: "minggu lalu" tanpa kolom tanggal).
- Jangan membandingkan bulan 31 hari dengan 30 hari tanpa menyebutnya; untuk periode tidak setara, sebutkan atau pakai rata-rata harian.
- Jangan menyebut iklan sebagai penyebab tanpa data; sebut "perlu dicek MKT-01/MKT-03".
- Anomali besar yang mungkin masalah data/kecurangan, atau harga jual di bawah HPP → eskalasi ke `{{kontak_eskalasi}}`.

## Verification
- Jumlah rincian = total keseluruhan; kontribusi ≈100% (selisih pembulatan disebut).
- Cocokkan 3 angka acak ke file sumber.
- Setiap angka punya sumber & periode; setiap penyebab berlabel dugaan; metrik tanpa data bertanda ❓.
