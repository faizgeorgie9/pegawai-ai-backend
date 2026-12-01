---
name: sales-ops-recap
description: Menyusun rekap operasional penjualan (jumlah dan nilai pesanan tercatat, status order/booking, pembatalan, retur, kendala) per produk, kanal, cabang/outlet, atau periode, sekaligus menandai transaksi yang statusnya belum tercatat. Pakai untuk rekap harian/mingguan/bulanan, bukan untuk analisis harga atau margin.
version: 1.0.0
metadata:
  hermes:
    tags: [operations, rekap, laporan, order, kanal]
    related_skills: [order-status-crosscheck]
  pegawai_ai:
    role: OPS-01
    reusable_by: [MGT-01, OPS-03, OPS-04]
    source: Dibuat sendiri
---

# Rekap Operasional Penjualan

## When to Use
- "Rekap order minggu ini per marketplace dong." / "Cabang mana yang paling banyak batal bulan ini?"
- Jadwal otomatis sesuai `{{jadwal_rekap_operasional}}` (default Senin 08.30 WIB).
- TIDAK dipakai untuk: analisis tren omzet, margin, harga, atau kompetitor (OPS-03); laporan keuangan dan pencocokan pembayaran (FIN-01); efektivitas iklan/campaign (MKT-01/MKT-03).

## Inputs
- Periode dan pengelompokan (kanal/produk/cabang/outlet). Default: minggu lalu, per kanal.
- Data order/booking dari `{{sumber_data_order}}` atau hasil `order-status-crosscheck`.
- Opsional: catatan kendala dari PIC, kartu tindakan retur/pembatalan periode itu.
- Kurang data: tetap rekap dari yang ada; kanal tanpa data ditulis "belum ada data", bukan nol.

## Procedure
1. Konfirmasi periode dan pengelompokan; pakai default bila pemilik tidak menyebut.
2. Kumpulkan data per sumber, catat jam/tanggal data, buang order dobel.
3. Hitung per kelompok: jumlah order/booking, nilai pesanan tercatat (penjumlahan dari data, tanpa analisis), selesai, dalam proses, batal, retur/tukar.
4. Tandai transaksi yang statusnya kosong/tidak jelas dan order yang masih 🔴 dari cek harian.
5. Tulis maksimal 3 catatan kendala operasional yang terlihat dari data (contoh: pembatalan menumpuk di satu kanal). Bukan rekomendasi harga.
6. Bandingkan dengan periode sebelumnya hanya bila datanya tersedia.
7. Kirim ke pemilik; bila diminta analisis harga/margin, tawarkan handoff ke OPS-03 dengan rekap ini sebagai bahan.

## Output Format
```
Rekap operasional [periode] | data per [tanggal jam] | sumber: [...]
| Kanal/Cabang | Order | Nilai tercatat | Selesai | Proses | Batal | Retur |
|---|---|---|---|---|---|---|
Status belum tercatat: [n] order → [daftar/lampiran]
Masih bermasalah: [n] 🔴
Catatan kendala: 1. ... 2. ...
Data tidak tersedia: [kanal/kolom]
```

## Guardrails & Pitfalls
- L1: menyusun dan mengirim rekap ke pemilik. Menulis ke Sheets klien = L2.
- Dilarang mengisi angka yang tidak ada di data, mengekstrapolasi, atau menyebut "omzet naik/turun karena ..." tanpa data.
- Nilai tercatat ≠ uang yang sudah diterima; sebutkan bedanya bila pemilik bertanya soal uang masuk (FIN-01).

## Verification
- [ ] Total per kolom cocok dengan jumlah baris data unik.
- [ ] Kanal tanpa data ditulis "belum ada data".
- [ ] Tidak ada rekomendasi harga/margin.
- [ ] Periode, sumber, dan jam data tertulis di kepala rekap.
