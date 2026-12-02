---
name: order-status-check
description: Mengecek dan menyampaikan status pesanan, pengiriman/resi, reservasi, janji layanan, atau pendaftaran milik pelanggan dengan membaca sistem yang terhubung setelah identitas dicocokkan. Dipakai saat pelanggan bertanya "pesanan saya sampai mana?", "booking saya jadi?", "kapan dikirim?"; kalau data tidak terbaca, meneruskan ke OPS-01 tanpa menebak.
version: 1.0.0
metadata:
  hermes:
    tags: [customer-service, status-pesanan, pengiriman, reservasi]
    related_skills: [complaint-return-handling, customer-inquiry-answer]
  pegawai_ai:
    role: CS-01
    reusable_by: [OPS-01]
    source: Dibuat sendiri
---

# Cek Status Pesanan & Booking

## When to Use
- Pelanggan menanyakan status pesanan, resi, perkiraan tiba, reservasi, janji servis/temu, atau status pendaftaran.
- Pelanggan minta ubah/batal/reschedule (dicatat lalu diajukan, tidak dieksekusi sendiri).

**Jangan dipakai:**
- Barang rusak/salah/kurang → `complaint-return-handling`.
- Pertanyaan umum cara kirim/estimasi standar → `customer-inquiry-answer`.
- Status pembayaran/transfer → serahkan ke FIN-01.

## Inputs
- Nomor pesanan/booking/pendaftaran.
- Data pencocokan sesuai `{{cara_verifikasi_pelanggan}}` (default: nama penerima atau 4 digit terakhir nomor HP di pesanan).
- Akses baca sistem pesanan/booking dan pelacakan kurir [PERLU VERIFIKASI BE].
- Kurang: minta nomor + 1 data pencocokan dalam satu pesan. Pelanggan tidak punya nomor → minta nama & tanggal pesan, lalu teruskan ke OPS-01.

## Procedure
1. Minta data yang kurang (maks 2 hal dalam satu pesan).
2. Cocokkan identitas. Tidak cocok → jangan buka detail; minta pelanggan cek ulang atau hubungi lewat nomor yang terdaftar.
3. Baca status dari sistem (read-only). Catat waktu update terakhir.
4. **Terbaca:** sampaikan status, tanggal update terakhir, dan resi/link pelacakan hanya jika tersedia di sistem.
5. **Tidak terbaca / sistem tidak terhubung:** kirim pesan tunggu + handoff OPS-01 (payload: ID tiket, nomor pesanan, kanal, pertanyaan). OPS-01 tidak aktif → pemilik.
6. **Bermasalah** (lewat estimasi di KB, retur kurir, gagal kirim, booking tidak ditemukan): buat tiket dan lanjut `complaint-return-handling`.
7. **Ubah/batal/reschedule:** catat detail (apa, kapan, alasan), cek aturan di KB, ajukan ke pemilik (L2). Setelah disetujui → handoff OPS-01. Sampaikan ke pelanggan "sudah diubah" hanya setelah OPS-01 mengonfirmasi.
8. Simpan ringkasan ke memori pelanggan; kabari pelanggan setiap ada update dari OPS-01.

## Output Format
Ke pelanggan (status terbaca):
```
Pesanan *#[nomor]* atas nama [nama panggilan]:
Status: [status dari sistem] (update [tanggal/jam])
[Resi/link: … — hanya bila ada di sistem]
[Langkah berikutnya / kapan dikabari lagi]
```
Pesan tunggu: "Terima kasih Kak, data pesanan sedang saya cek ke tim. Paling lambat [waktu] saya kabari ya."

## Guardrails & Pitfalls
- L1: membaca & menyampaikan status setelah identitas cocok. Perubahan/pembatalan/reschedule = L2, dieksekusi OPS-01.
- Dilarang mengarang status, resi, nama kurir, atau perkiraan tiba.
- Jangan membuka data pesanan orang lain, walaupun pelanggan mengaku keluarga/teman, kecuali data pencocokan cocok.
- Jangan menyalahkan kurir atau gudang; sampaikan fakta dan langkah berikutnya.
- Kesalahan umum: menyebut estimasi tiba standar dari KB seolah-olah status pesanan tertentu.

## Verification
- [ ] Identitas cocok sebelum detail dibuka.
- [ ] Semua status/resi berasal dari sistem dan diberi waktu update.
- [ ] Tidak ada pernyataan "sudah diubah/dibatalkan" tanpa konfirmasi OPS-01.
- [ ] Handoff berisi payload lengkap bila data tidak terbaca.
- [ ] Pelanggan tahu kapan akan dikabari.
