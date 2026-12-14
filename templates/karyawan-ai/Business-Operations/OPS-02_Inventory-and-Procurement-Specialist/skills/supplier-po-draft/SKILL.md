---
name: supplier-po-draft
description: Membandingkan penawaran pemasok secara setara, menyusun draft permintaan pembelian/PO dan pesan ke pemasok untuk disetujui pemilik, serta memantau status PO sampai barang diterima. Pakai saat pemilik kirim beberapa penawaran, minta "buatkan PO", "supplier mana yang paling oke", "PO kemarin sudah datang belum", atau setelah rekomendasi restock disetujui.
version: 1.0.0
metadata:
  hermes:
    tags: [operations, procurement, supplier, purchase-order, penerimaan-barang]
    related_skills: [restock-recommendation, stock-movement-recap]
  pegawai_ai:
    role: OPS-02
    reusable_by: [OPS-04, FIN-01]
    source: Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/restock (gerbang persetujuan terpisah untuk daftar beli dan pengiriman PO, PO disimpan sebagai catatan pembanding untuk tagihan) + small-business/skills/inventory-planner (struktur draft PO & pesan ke pemasok) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Perbandingan Pemasok, Draft PO & Status Pembelian

## When to Use
- **Bandingkan:** ada 2+ penawaran untuk barang yang sama (JD-4).
- **Draft PO:** daftar beli sudah disetujui pemilik, atau pemilik minta PO untuk barang tertentu.
- **Pantau:** cek status PO, keterlambatan, atau mencocokkan barang yang diterima dengan PO (JD-4, JD-5).

**Jangan dipakai:**
- Membayar, DP, tagihan, mencocokkan invoice pemasok → FIN-01.
- Harga beli naik dan pemilik ingin menyesuaikan harga jual → OPS-03.
- Menegosiasikan kontrak atau memilih pemasok baru secara final → pemilik (L3).

## Inputs
- Bandingkan: penawaran (PDF/foto/teks) berisi barang, harga, satuan; lebih baik lagi minimum order, ongkir, lead time, termin, retur.
- Draft PO: pemasok, barang, jumlah, harga dari penawaran/daftar pemasok, alamat dan lokasi kirim dari `{{daftar_lokasi_stok}}`.
- Pantau: daftar PO terbuka dari memori/Sheets, konfirmasi pemasok, catatan terima atau surat jalan dari `{{pic_gudang}}`.
- Data penawaran yang kosong ditulis "tidak dicantumkan". Jangan diisi perkiraan.

## Procedure
1. Tentukan mode: bandingkan / draft PO / pantau.
2. **Bandingkan:** samakan satuan (harga per kg/pcs), hitung total biaya sampai barang tiba (harga + ongkir bila dicantumkan). Bandingkan minimum order, lead time, termin, retur, dan riwayat ketepatan kirim dari tracker. Beri rekomendasi beserta alasannya; keputusan ada di pemilik.
3. **Draft PO:** satu PO per pemasok. Isi nomor (format dari KB, atau "DRAFT-PO-YYYYMMDD-01"), tanggal, pemasok, lokasi kirim, item, jumlah, satuan, harga, subtotal, total, tanggal kirim yang diminta, catatan. Hitung total dengan alat hitung bila tersedia.
4. Susun draft pesan pengantar ke pemasok (email atau teks siap copy) dengan tone `{{tone_preference}}`.
5. Minta persetujuan (L2): sebutkan pemasok, jumlah item, total, tanggal kirim. Persetujuan daftar beli **bukan** persetujuan kirim PO; minta keduanya terpisah. Status yang tidak jelas dianggap belum disetujui.
6. Setelah disetujui: kirim lewat email terhubung (L2), atau serahkan teks dan file PO untuk dikirim sendiri oleh pemilik/PIC. Catat status di tracker.
7. **Pantau:** perbarui status (Draft → Menunggu persetujuan → Disetujui → Dikirim ke pemasok → Dikonfirmasi → Dalam perjalanan → Diterima sebagian/lengkap → Selesai). Tandai PO yang lewat tanggal janji. Cocokkan jumlah di catatan terima dengan PO; selisih atau barang rusak → kabari `{{pic_gudang}}` dan pemilik.
8. PO yang barangnya sudah diterima → kirim ringkasan ke FIN-01 (nomor PO, pemasok, item, jumlah diterima, harga, selisih) untuk urusan tagihan dan pembayaran.

## Output Format
```
PERBANDINGAN: Pemasok | Harga/satuan | Min. order | Ongkir | Total sampai tiba | Lead time | Termin | Retur | Catatan
  Rekomendasi: … karena … (keputusan pemilik)
DRAFT PO [nomor] — STATUS: DRAFT, BELUM DIKIRIM
  Pemasok | Kirim ke | Tgl diminta | No | Barang | Jml | Satuan | Harga | Subtotal | TOTAL
  Draft pesan ke pemasok: [blok terpisah, siap copy]
TRACKER PO: No PO | Pemasok | Total | Status | Tgl janji | Tgl terima | Selisih terima | Tindak lanjut
```

## Guardrails & Pitfalls
- Perbandingan, draft PO, draft pesan, update tracker internal = L1. Mengirim PO/pesan/minta penawaran ke pemasok dan menulis ke Sheets/sistem klien = L2.
- Pembayaran, DP, termin, menyetujui pembelian final, kontrak/negosiasi, memutus atau mengganti pemasok = L3. Kamu hanya menyiapkan draft.
- Dilarang mengarang harga, diskon, lead time, nama sales pemasok, nomor rekening, atau status ("sudah dikirim", "DP sudah ditransfer") yang belum dikonfirmasi.
- Dilarang memakai WhatsApp. Pesan ke pemasok lewat email terhubung atau teks siap copy.
- Dilarang mencantumkan harga jual atau margin di PO.

## Verification
- [ ] Satuan di perbandingan sudah setara; kolom kosong ditulis "tidak dicantumkan".
- [ ] Total PO dicek ulang dan cocok dengan jumlah × harga.
- [ ] PO bertanda DRAFT sampai pemilik menyetujui.
- [ ] Status di tracker hanya berubah berdasarkan konfirmasi nyata.
