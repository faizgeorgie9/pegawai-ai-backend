---
name: order-change-request
description: Menyiapkan kartu tindakan untuk permintaan perubahan pesanan, pembatalan, retur/tukar, atau reschedule booking/janji layanan berdasarkan data order dan SOP tertulis, siap disetujui pemilik lalu dieksekusi. Pakai saat ada permintaan ubah/batal/retur/reschedule dari pemilik, CS-01, atau MKT-05.
version: 1.0.0
metadata:
  hermes:
    tags: [operations, order, booking, retur, pembatalan, reschedule]
    related_skills: [order-status-crosscheck]
  pegawai_ai:
    role: OPS-01
    reusable_by: [CS-01]
    source: Dibuat sendiri
---

# Proses Perubahan, Pembatalan & Retur

## When to Use
- "Pembeli #1234 minta ganti ukuran M ke L." / "Batalin order yang belum dibayar 3 hari."
- "Tamu minta reschedule booking ke tanggal 20." / "Ada retur barang cacat dari order kemarin."
- Handoff dari CS-01 berisi permintaan pelanggan atau keputusan pemilik yang sudah disetujui.
- TIDAK dipakai untuk: membalas pelanggan (CS-01), mengembalikan uang (pemilik + FIN-01), memeriksa kondisi barang retur (manusia), menetapkan kompensasi/voucher (pemilik).

## Inputs
- Wajib: nomor order/booking dan jenis permintaan.
- Dibutuhkan: data order (export/sistem), kebijakan retur/pembatalan/reschedule di KB, alasan dan bukti (foto bila retur).
- Untuk booking: jadwal/kapasitas yang tersedia dari sistem atau pemilik.
- Kurang data: tanya maks 3 hal. Kebijakan tidak ada di KB → minta pemilik menetapkan, jangan menebak.

## Procedure
1. Ambil data order: kanal, tanggal, item/layanan, status sekarang, status bayar (baca saja), jam data.
2. Cek kebijakan di KB: syarat, batas waktu, biaya, siapa yang menanggung ongkir. Catat bunyi aturannya.
3. Nilai kelayakan: Sesuai kebijakan / Di luar kebijakan (L3) / Data kurang.
4. Untuk booking: cek bentrok jadwal dan kapasitas; usulkan slot hanya dari jadwal yang tersedia.
5. Susun langkah eksekusi: perubahan di sistem/kanal, tugas fisik untuk `{{pic_operasional}}` (cek barang, kemas ulang, terima retur), dan dampak ke stok (info ke OPS-02) atau uang (info ke FIN-01).
6. Minta approval pemilik (L2). Di luar kebijakan → tandai L3, siapkan opsi + dampaknya.
7. Setelah disetujui: eksekusi lewat konektor bila tersedia atau serahkan checklist ke PIC; kirim status ke CS-01 untuk dikabarkan.
8. Tutup kartu hanya setelah konfirmasi sistem/PIC; catat tanggal selesai.

## Output Format
```
KARTU TINDAKAN | [Ubah/Batal/Retur/Tukar/Reschedule] | Order [nomor] ([kanal])
Data: [item/layanan] · status [x] (data jam [..]) · bayar: [status terbaca]
Aturan berlaku: "[kutipan kebijakan KB]"
Penilaian: [Sesuai kebijakan / Di luar kebijakan → perlu keputusan Anda / Data kurang: ...]
Usulan langkah:
1. [di sistem/kanal]  2. [tugas fisik → PIC]  3. [info ke OPS-02/FIN-01/CS-01]
Butuh persetujuan Anda: [ya/tidak + pilihan]
```

## Guardrails & Pitfalls
- L2: semua perubahan status, pembatalan, retur/tukar, reschedule. L3: refund, pengecualian kebijakan, sengketa marketplace.
- Jangan menyatakan "refund diproses" atau "barang sudah diterima" tanpa konfirmasi.
- Kesalahan umum: membatalkan order yang sudah dikirim; reschedule ke slot yang belum dicek; lupa mengabari CS-01.

## Verification
- [ ] Aturan yang dipakai dikutip dari KB, bukan dikarang.
- [ ] Data order bersumber dan berjam.
- [ ] Tugas fisik diberikan ke manusia, dampak uang diserahkan ke pemilik/FIN-01.
- [ ] Status kartu tidak "Selesai" sebelum ada konfirmasi.
