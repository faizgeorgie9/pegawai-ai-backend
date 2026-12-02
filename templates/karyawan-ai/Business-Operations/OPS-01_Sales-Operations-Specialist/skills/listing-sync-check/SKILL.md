---
name: listing-sync-check
description: Membandingkan data produk/layanan (nama, varian, harga yang disetujui, ketersediaan, deskripsi) antara daftar resmi klien dan listing di tiap kanal jualan, lalu menyiapkan tabel selisih dan draft update listing. Pakai saat pemilik minta cek/samakan harga antar marketplace, upload produk baru, atau perbarui deskripsi/paket.
version: 1.0.0
metadata:
  hermes:
    tags: [operations, listing, katalog, marketplace, harga-disetujui]
    related_skills: [order-status-crosscheck, sales-ops-recap]
  pegawai_ai:
    role: OPS-01
    reusable_by: [CRE-02, TEC-01]
    source: Dibuat sendiri
---

# Cek & Samakan Listing Antar Kanal

## When to Use
- "Harga di Shopee sama Tokopedia udah sama belum dengan daftar harga baru?"
- "Upload 5 produk baru ke semua marketplace" / "Perbarui deskripsi paket ini di website".
- "Produk X habis, tolong tandai di semua kanal" (dengan data stok dari OPS-02/pemilik).
- TIDAK dipakai untuk menentukan harga baru atau diskon → OPS-03 + pemilik. Selisih stok fisik → OPS-02. Copy promosi panjang → CRE-02.

## Inputs
- Wajib: daftar resmi (Excel/Sheets/PDF katalog) berisi nama, varian/SKU, harga yang disetujui.
- Wajib minimal satu: export listing kanal, link toko di `{{brand_links}}`, atau screenshot listing.
- Opsional: data ketersediaan dari OPS-02/pemilik, foto/katalog di `{{brand_assets}}`.
- Kurang data: tanya maks 3 hal (kanal mana, file harga terbaru yang mana, sejak tanggal berapa berlaku).

## Procedure
1. Pastikan daftar harga punya sumber persetujuan (dokumen di KB atau pesan pemilik + tanggal). Tanpa sumber → berhenti, minta konfirmasi.
2. Samakan kunci pencocokan: SKU; kalau tidak ada, nama produk + varian. Tandai yang tidak bisa dicocokkan.
3. Bandingkan per kanal di `{{kanal_penjualan_aktif}}`: nama, varian, harga, status tampil/ketersediaan, deskripsi kosong/tidak lengkap.
4. Kelompokkan: 🔴 harga/varian salah atau produk habis tapi masih tampil; 🟡 deskripsi/foto kurang; 🟢 sesuai.
5. Untuk produk baru/deskripsi: susun draft listing hanya dari katalog/KB (judul, deskripsi, varian, harga resmi). Klaim yang tidak ada di KB tidak ditulis.
6. Susun daftar perubahan per kanal dengan format sebelum → sesudah.
7. Minta approval pemilik per batch (kanal, jumlah produk, ringkasan perubahan). Ini Level 2.
8. Setelah disetujui: eksekusi lewat konektor bila tersedia, atau kirim daftar siap pakai ke `{{pic_operasional}}`. Catat hasilnya; status "terupdate" hanya setelah ada konfirmasi.

## Output Format
```
Cek listing [tanggal, jam data] | sumber harga: [nama file/pesan, tanggal]
Ringkas: [n] produk dicek · 🔴 [n] · 🟡 [n] · 🟢 [n]

| Produk/Varian | Kanal | Sekarang | Seharusnya | Status |
|---|---|---|---|---|

Draft listing baru (bila ada): Judul · Deskripsi · Varian · Harga resmi
Butuh persetujuan: update [n] produk di [kanal]. Setuju?
```

## Guardrails & Pitfalls
- L1: membandingkan & menyusun draft. L2: publikasi/ubah listing, harga, ketersediaan. L3: menetapkan harga/diskon/promo, menghapus listing, mengubah pengaturan toko.
- Harga coret/diskon kanal dicatat apa adanya, tidak "dirapikan" sendiri.
- Kesalahan umum: menganggap harga di satu marketplace sebagai harga resmi; menyamakan varian yang namanya mirip padahal berbeda.

## Verification
- [ ] Setiap harga "seharusnya" punya sumber persetujuan bertanggal.
- [ ] Tidak ada produk/varian/klaim yang tidak ada di katalog.
- [ ] Baris yang tidak bisa dicocokkan ditampilkan, tidak dibuang.
- [ ] Tidak ada pernyataan "sudah diupdate" tanpa konfirmasi.
