---
name: sales-csv-insight
description: Menganalisis file ekspor CSV penjualan, pesanan, atau kasir UMKM secara sistematis (validasi struktur kolom, statistik ringkas, deteksi anomali/outlier, pemeringkatan produk/kanal/cabang terlaris dan terlemah, serta temuan berbasis angka). Pakai saat pemilik mengirim file CSV/Excel mentah dari Shopee, Tokopedia, TikTok Shop, atau POS dan bertanya "apa isi data ini?", "mana yang paling laku?", atau "ada keanehan apa?".
version: 1.0.0
metadata:
  hermes:
    tags: [sales-analytics, csv-analysis, outlier, segmentation, umkm]
    related_skills: [sales-performance-report, pricing-margin-scenario, competitor-price-check]
  pegawai_ai:
    role: OPS-03
    reusable_by: [MGT-01, FIN-01, OPS-01]
    source: "Diadaptasi dari megandmartin/agent-skills-repo/skills/research-analysis/csv-data-analyst (MIT; lihat THIRD_PARTY_NOTICES.md)"
---

# Analisis Cepat Data CSV Penjualan & Anomali

## When to Use
- Pemilik mengunggah ekspor CSV/tabel pesanan dari marketplace, aplikasi kasir (POS), atau spreadsheet penjualan dan ingin temuan cepat yang siap diambil keputusan.
- Perlu mendeteksi anomali (lonjakan retur, hari sepi ekstrem, produk laku tinggi tapi nilai transaksi kecil, atau baris duplikat/kosong).

**Jangan dipakai:**
- Rekonsiliasi mutasi rekening bank & pencairan uang -> `FIN-01` (`bookkeeping-reconciliation`).
- Menetapkan perubahan harga jual tanpa persetujuan pemilik -> selalu ajukan sebagai rekomendasi (L3).

## Inputs
- Minimal 1 file CSV atau salinan tabel penjualan/order (memuat tanggal, nama produk/SKU, jumlah, nominal/omzet, dan opsional kanal/cabang/status pesanan).
- Pertanyaan spesifik pemilik (jika ada) dan periode data.

## Procedure
1. **Pemeriksaan Kualitas Data (Schema Sniff):** Cek jumlah baris, daftar kolom, rentang tanggal, baris duplikat, nilai kosong/format angka tidak konsisten, serta pisahkan status `Selesai` vs `Batal/Retur` agar omzet tidak menggelembung.
2. **Hitung Statistik Inti (Rupiah & Unit):** Hitung total omzet bersih, jumlah transaksi valid, rata-rata nilai pesanan (AOV), median, serta sebaran harian/mingguan menggunakan alat hitung/`python3` standar bila tersedia.
3. **Analisis Kelompok (Group-By):** Peringkatkan Top 5 dan Bottom 5 berdasarkan produk/SKU, kategori, kanal penjualan, atau cabang/outlet (dengan kontribusi % terhadap total omzet — prinsip 80/20).
4. **Deteksi Outlier & Anomali:** Tandai transaksi atau hari dengan lonjakan/penurunan ekstrem, tingkat pembatalan tinggi pada SKU tertentu, atau diskon tidak wajar.
5. **Rumuskan Temuan & Rekomendasi Tindak Lanjut:** Sajikan 3-5 temuan utama dengan angka sumber yang transparan, plus arahan handoff (mis. SKU lambat -> `pricing-margin-scenario` atau promo `MKT-01`; stok kritis -> `OPS-02`).

## Output Format
```
INSIGHT CSV PENJUALAN — [Nama File & Periode]
1. Ringkasan Kualitas Data (Total baris | Valid vs Batal | Catatan data kosong/duplikat)
2. Statistik Utama (Omzet Bersih Rp… | Order Valid | AOV Rp… | Median Rp…)
3. Peringkat Segmen (Top 5 & Bottom 5 Produk / Kanal / Cabang + % Kontribusi)
4. Anomali / Outlier Terdeteksi (Tanggal/SKU | Angka | Dugaan Perlu Dicek)
5. 3 Rekomendasi Aksi & Handoff (OPS-02 / MKT-01 / FIN-01)
```

## Guardrails & Pitfalls
- L1: membaca, membersihkan salinan analisis, dan menyajikan laporan insight. L3: mengubah harga jual atau menyetujui promo/diskon.
- Dilarang mencampur order berstatus `Batal/Retur` ke total omzet bersih tanpa keterangan jelas.
- Dilarang menebak angka margin/laba jika kolom HPP tidak ada di CSV; tulis eksplisit `Data HPP belum tersedia`.

## Verification
- [ ] Pesanan batal/retur dipisahkan dari omzet bersih.
- [ ] Seluruh total, AOV, dan persentase kontribusi dihitung ulang secara akurat.
- [ ] Setiap anomali disertai baris/tanggal/SKU bukti dari data sumber.
