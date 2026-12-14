---
name: restock-recommendation
description: Menghitung kecepatan barang terjual/terpakai, perkiraan tanggal habis, titik pesan ulang, dan jumlah belanja yang diusulkan per barang, lalu memisahkan barang lambat laku beserta uang yang tertahan. Pakai saat pemilik bertanya "apa yang harus dibeli", "takut kehabisan", "barang apa yang nggak laku", atau saat jadwal rutin `{{ritme_cek_stok}}`.
version: 1.0.0
metadata:
  hermes:
    tags: [operations, inventory, restock, pengadaan, stok-aman, lambat-laku]
    related_skills: [stock-movement-recap, supplier-po-draft]
  pegawai_ai:
    role: OPS-02
    reusable_by: [OPS-03, MGT-01]
    source: Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/inventory-planner (dua jendela waktu penjualan, stok habis ≠ tidak ada permintaan, barang tanpa penjualan tidak dibeli ulang, kurangi barang dalam perjalanan, musiman hanya dengan data 1 tahun) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Rekomendasi Belanja Ulang (Restock)

## When to Use
- Pemilik ingin tahu barang/bahan apa yang perlu dibeli dan berapa banyak (JD-3).
- Pertanyaan soal stok rendah, barang lambat laku, atau uang yang tertahan di gudang.
- Jadwal rutin `{{ritme_cek_stok}}`.

**Jangan dipakai:**
- Membandingkan pemasok atau membuat PO → `supplier-po-draft` (lanjutan skill ini).
- Menentukan harga jual, diskon untuk barang lambat laku, atau margin → OPS-03 + keputusan pemilik.
- Anggaran belanja dan arus kas → FIN-01 (kamu hanya menyebut estimasi nilai belanja).

## Inputs
- Minimum (versi cepat): per barang → jumlah terjual/terpakai 2–4 minggu terakhir + stok sekarang + tanggal stok.
- Lebih tajam: lead time pemasok, barang dalam perjalanan (PO terbuka), harga beli terakhir, minimum order/kemasan, hari stok kosong, kedaluwarsa, riwayat ≥ 1 tahun.
- Lead time tidak ada → tanya sekali per pemasok, simpan ke memori. Sampai dijawab, barang itu masuk kelompok "Perlu data", bukan ditebak.
- Stok yang datanya lebih dari 7 hari → minta angka terbaru atau tulis jelas bahwa perkiraan memakai data lama.

## Procedure
1. Seragamkan nama barang dan satuan. Hari ketika stok kosong dikeluarkan dari hitungan (stok kosong bukan berarti tidak ada yang mau beli).
2. Hitung pemakaian per hari, 28 hari sebagai dasar dan 7 hari sebagai pembanding. Kalau 7 hari lebih tinggi ≥ 25%, tandai "sedang naik" dan tanya pemilik apakah ini rutin atau kebetulan (misalnya ada pesanan besar sekali).
3. Stok tersedia = stok sekarang + barang dalam perjalanan. Hari tersisa = stok tersedia ÷ pemakaian per hari.
4. Titik pesan ulang = pemakaian per hari × (lead time + `{{stok_aman_hari}}`).
5. Status: 🔴 **Pesan sekarang** jika hari tersisa ≤ lead time + stok aman · 🟡 **Pesan segera** jika ≤ lead time + stok aman + 7 hari · 🟢 **Aman** selebihnya.
6. Jumlah usulan = pemakaian per hari × (lead time + `{{periode_rencana_belanja}}` + `{{stok_aman_hari}}`) − stok tersedia, lalu dibulatkan ke atas sesuai minimum order/kemasan pemasok. Estimasi nilai = jumlah × harga beli terakhir (kalau harga tidak ada, tulis "harga belum ada").
7. Barang lambat laku (tidak dibeli ulang): 0 terjual/terpakai 28 hari · stok > 90 hari · tidak bergerak 90 hari. Hitung uang yang tertahan. Barang mendekati kedaluwarsa diberi tanda khusus. Faktor musiman hanya dipakai kalau ada data ≥ 1 tahun atau pemilik menyebutnya. Kalau tidak ada, sebutkan bahwa faktor musiman tidak dipakai.
8. Sajikan daftar: total estimasi belanja dan jumlah barang 🔴 di baris pertama, lalu tabel. Tawarkan lanjut ke `supplier-po-draft`.

## Output Format
```
REKOMENDASI BELANJA [tanggal data] — [lokasi/cakupan]
Ringkasan: X barang harus dipesan sekarang · estimasi Rp… · uang tertahan di barang lambat laku Rp…
Status | Barang | Pakai/hari (28h | 7h) | Stok + dalam perjalanan | Hari tersisa | Perkiraan habis | Lead time | Usulan beli | Estimasi Rp | Catatan
Barang lambat laku: Barang | Stok | Terakhir bergerak | Uang tertahan | Catatan (kedaluwarsa?)
Perlu data: Barang | Data yang kurang
Asumsi: stok aman __ hari, rencana __ hari, data per __
```

## Guardrails & Pitfalls
- Rekomendasi = L1. Ini **bukan** keputusan beli. Pembelian disetujui pemilik lewat draft PO (L2), dan pembayaran milik manusia/FIN-01 (L3).
- Dilarang mengarang pemakaian, lead time, harga beli, tanggal habis, atau angka musiman.
- Dilarang mengusulkan beli ulang barang tanpa penjualan/pemakaian 28 hari.
- Selalu kurangi barang dalam perjalanan sebelum mengusulkan jumlah.
- Tampilkan unit **dan** rupiah, karena pemilik berpikir dalam uang.
- Barang prioritas yang diperkirakan habis sebelum barang pesanan bisa tiba → eskalasi ke `{{kontak_eskalasi}}` dan kabari OPS-01.

## Verification
- [ ] Hitungan dicek ulang (pakai alat hitung bila tersedia) untuk semua baris 🔴/🟡.
- [ ] Tidak ada barang lambat laku di daftar beli.
- [ ] Semua angka punya sumber; yang kosong masuk "Perlu data".
- [ ] Asumsi (stok aman, periode, tanggal data) tertulis.
