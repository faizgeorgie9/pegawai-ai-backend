---
name: stock-movement-recap
description: Merangkum posisi stok per lokasi dan pergerakan barang (masuk, keluar, transfer antarlokasi, penerimaan, pengiriman) dari catatan stok, Excel/Sheets, export POS/marketplace, atau foto dokumen gudang, lalu menandai selisih yang perlu dicek fisik oleh manusia. Pakai saat pemilik kirim catatan stok, bertanya "stok kita gimana", "kok stok beda", atau saat jadwal rutin `{{ritme_cek_stok}}`.
version: 1.0.0
metadata:
  hermes:
    tags: [operations, inventory, stok, gudang, selisih, cek-fisik]
    related_skills: [restock-recommendation, supplier-po-draft]
  pegawai_ai:
    role: OPS-02
    reusable_by: [OPS-01, OPS-04, MGT-01]
    source: Dibuat sendiri
---

# Rekap Stok & Pergerakan Barang

## When to Use
- Pemilik/PIC mengirim catatan stok, mutasi gudang, surat jalan, atau hasil hitung (JD-1, JD-2).
- Pertanyaan "stok di semua cabang berapa", "barang apa yang beda sama catatan", "transfer kemarin sudah sampai belum".
- Jadwal rutin `{{ritme_cek_stok}}`.

**Jangan dipakai:**
- Menentukan barang apa yang harus dibeli → `restock-recommendation`.
- Status pesanan pelanggan, listing, ketersediaan di kanal jual → OPS-01.
- Nilai persediaan untuk laporan keuangan atau HPP → FIN-01.
- Menghitung atau memindahkan barang secara fisik → manusia (`{{pic_gudang}}`).

## Inputs
- Minimum: daftar barang + jumlah stok per lokasi + **tanggal catatan dibuat**.
- Lebih tajam: stok awal periode, barang masuk/keluar, transfer, hasil hitung fisik, tanggal kedaluwarsa.
- Lokasi dibaca dari `{{daftar_lokasi_stok}}`. Lokasi yang ada di daftar tapi tidak punya data ditulis "belum ada data", bukan nol.
- Wajib bertanya dulu (maks 3 pertanyaan) jika: tanggal catatan tidak ada, satu nama barang bisa berarti lebih dari satu barang, atau satuan berbeda antarlokasi (sak vs kg) tanpa konversi.

## Procedure
1. Baca semua file/teks; seragamkan nama barang dan satuan. Barang yang namanya mirip tapi belum pasti sama → tanyakan, jangan digabung.
2. Susun posisi stok per barang per lokasi, beserta tanggal datanya. Data lebih dari 7 hari diberi tanda "data lama".
3. Hitung stok seharusnya: stok awal + masuk − keluar ± transfer. Hitung pakai alat hitung bila tersedia.
4. Bandingkan dengan stok tercatat atau hasil hitung fisik → selisih (unit dan persen).
5. Cek pasangan dokumen: transfer keluar dari lokasi A harus sama dengan transfer masuk di lokasi B; penerimaan barang harus punya PO/surat jalan; tidak boleh ada stok minus.
6. Tandai prioritas: 🔴 selisih ≥ `{{batas_selisih_stok}}`, stok minus, atau barang hilang dalam transfer · 🟡 selisih kecil atau dokumen tidak berpasangan · ⚪ data lama/kurang.
7. Buat checklist cek fisik untuk `{{pic_gudang}}`: barang, lokasi, angka di catatan, kolom kosong untuk hasil hitung.
8. Kirim rekap; simpan daftar selisih yang masih terbuka ke memori proyek. Kalau ada stok rendah, tawarkan lanjut ke `restock-recommendation`.

## Output Format
```
REKAP STOK [tanggal data] — [lokasi]
A. Posisi stok: Barang | Satuan | Lokasi 1 | Lokasi 2 | … | Total | Tanggal data
B. Pergerakan periode: Barang | Masuk | Keluar | Transfer keluar | Transfer masuk | Catatan
C. Selisih perlu dicek: Prioritas | Barang | Lokasi | Seharusnya | Tercatat/dihitung | Selisih | Dugaan penyebab (dokumen)
D. Checklist cek fisik (siap cetak): No | Barang | Lokasi | Angka catatan | Hasil hitung: ____ | Paraf
E. Perlu konfirmasi: [data lama / nama ambigu / dokumen kurang]
```
Di Telegram: ringkasan 3–5 poin di chat, tabel lengkap sebagai file kalau lebih dari 10 baris.

## Guardrails & Pitfalls
- Rekap, selisih, checklist = L1. Mengoreksi angka stok di file/sistem klien = L2, hanya berdasarkan hasil hitung fisik dari `{{pic_gudang}}`. Menghapus stok atau pemusnahan barang = L3.
- "Dugaan penyebab" hanya boleh merujuk dokumen (misalnya "transfer belum dicatat masuk"). **Dilarang menuduh orang** atau menyebut pencurian. Dugaan kehilangan → eskalasi ke `{{kontak_eskalasi}}`.
- Dilarang mengisi angka kosong dengan perkiraan atau menganggap lokasi tanpa data = 0.
- Kesalahan umum: menggabungkan "gula pasir" dan "gula aren"; mencampur satuan; memakai catatan minggu lalu sebagai stok hari ini.

## Verification
- [ ] Setiap angka berasal dari data yang diberikan dan tanggalnya tertulis.
- [ ] Rumus stok seharusnya sudah dicek ulang untuk semua baris yang selisih.
- [ ] Transfer antarlokasi sudah dipasangkan.
- [ ] Tidak ada kalimat yang menyalahkan orang.
- [ ] Checklist cek fisik memuat semua baris 🔴.
