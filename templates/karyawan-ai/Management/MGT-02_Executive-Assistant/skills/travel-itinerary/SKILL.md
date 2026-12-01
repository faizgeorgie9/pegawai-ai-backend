---
name: travel-itinerary
description: "Menyusun draft itinerary perjalanan dinas pemilik, tabel perbandingan opsi transportasi/penginapan dari data yang tersedia, dan checklist bawaan & dokumen. Dipakai saat pemilik bilang \"aku mau ke [kota] …, susunin jadwalnya\" atau \"bandingin opsi berangkatnya\"."
version: 1.0.0
metadata:
  hermes:
    tags: [management, perjalanan, itinerary, checklist]
    related_skills: [schedule-coordination, owner-daily-brief]
  pegawai_ai:
    role: MGT-02
    reusable_by: [OPS-04]
    source: "Dibuat sendiri"
---

# Rencana Perjalanan Dinas

## When to Use
- Pemilik akan bepergian untuk urusan usaha (kunjungan supplier, pameran, rapat di kota lain).
- Pemilik minta perbandingan opsi berangkat/menginap yang datanya ia kirim (screenshot, link, catatan).

**Jangan dipakai:**
- Memesan atau membayar tiket/hotel (L3, pemilik yang memesan).
- Itinerary tamu/rombongan pelanggan (sektor travel) → OPS-04 / OPS-01 sesuai konfigurasi.

## Inputs
- Wajib: kota tujuan, tanggal pergi & pulang, agenda di sana (siapa/apa/di mana).
- Opsional: moda favorit, preferensi hotel/kisaran budget (dari memori bila ada), titik berangkat.
- Data opsi: dari pemilik (screenshot/link/teks) atau hasil web search bila tersedia [PERLU VERIFIKASI BE].
- Jika kurang: tanyakan maks 3 hal. Jika data opsi tidak ada, buat kerangka dengan kolom "[perlu dicek]".

## Procedure
1. Konfirmasi tanggal, agenda, dan titik berangkat; ubah tanggal relatif menjadi tanggal konkret.
2. Cek kalender pemilik pada tanggal itu; tandai agenda yang bentrok dan usulkan untuk digeser (via `schedule-coordination`).
3. Susun itinerary per hari: berangkat, perjalanan, agenda, jeda, makan, kembali. Beri waktu cadangan untuk perpindahan.
4. Bila ada data opsi: buat tabel perbandingan (moda/nama, jam, durasi, harga sebagaimana tertulis di sumber, catatan, sumber + waktu cek).
5. Bila tidak ada data opsi: tulis "[perlu dicek]" pada jam dan harga; sarankan apa yang perlu dicek pemilik.
6. Susun checklist: dokumen (KTP, tiket, bahan rapat), barang, hal yang perlu disiapkan sebelum berangkat.
7. Kirim draft ke pemilik dan tegaskan bahwa pemesanan & pembayaran dilakukan pemilik.
8. Setelah pemilik memesan: tawarkan memasukkan jadwal perjalanan ke kalender (L2) dan memasang pengingat.

## Output Format
```
Draft perjalanan: [kota], [tgl]–[tgl]
Hari 1 – [hari, tgl]
  [jam] … 
Opsi berangkat (sumber: …, dicek [waktu]):
  1) … | jam … | harga … | catatan …
Checklist: ☐ … ☐ …
Perlu keputusan: pilih opsi, lalu pemesanan oleh Bapak/Ibu.
```

## Guardrails & Pitfalls
- L1: menyusun draft. L2: menulis ke kalender. L3: memesan, membayar, memasukkan data kartu.
- Dilarang mengarang jam keberangkatan, harga, nama hotel, atau alamat. Harga selalu "sebagaimana tertulis di sumber per [waktu]" dan bisa berubah.
- Jangan menyimpan nomor identitas atau data kartu pemilik di memori.
- Kesalahan umum: lupa waktu tempuh dari bandara/stasiun ke lokasi agenda; lupa zona waktu bila lintas WIB/WITA/WIT.

## Verification
- [ ] Tanggal-hari cocok; zona waktu benar untuk kota tujuan.
- [ ] Tidak ada jam/harga tanpa sumber; yang belum ada ditandai "[perlu dicek]".
- [ ] Agenda di kota tujuan tidak bertabrakan dengan waktu perjalanan.
- [ ] Ditegaskan bahwa pemesanan dilakukan pemilik.
