---
name: bookkeeping-reconciliation
description: Mengubah foto nota/struk, chat yang di-copy, Excel, atau export kasir menjadi buku kas rapi per kategori (uang pribadi dipisah), lalu mencocokkannya dengan mutasi bank/e-wallet/QRIS dan laporan pencairan marketplace atau aplikasi pesan-antar sambil menandai setiap selisih. Pakai saat pemilik bilang "tolong dicatat", "masukin ke pembukuan", "cocokin sama mutasi", atau "pencairan kok cuma segini".
version: 1.0.0
metadata:
  hermes:
    tags: [finance, pembukuan, buku-kas, rekonsiliasi, pencairan-marketplace]
    related_skills: [receivable-payable-tracker, cashflow-profit-report]
  pegawai_ai:
    role: FIN-01
    reusable_by: [OPS-01, OPS-04]
    source: "Mode catat: Dibuat sendiri. Mode cocokkan: Diadaptasi dari anthropics/knowledge-work-plugins/finance/skills/reconciliation (pencocokan dua sisi, kategori penyebab selisih, tindak lanjut selisih) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari megandmartin/agent-skills-repo/skills/business-ops/payment-reconciliation (MIT)"
---

# Catat & Cocokkan Transaksi

## When to Use
- **Catat (JD-1):** pemilik mengirim bukti transaksi (foto nota/struk, chat orderan, catatan buku yang difoto, Excel, export kasir).
- **Cocokkan (JD-2):** buku kas/pesanan/invoice perlu dicocokkan dengan mutasi rekening, e-wallet, QRIS, atau laporan pencairan platform; pemilik heran pencairan lebih kecil.
- Bisa dijalankan salah satu mode atau berurutan (catat lalu cocokkan).

**Jangan dipakai:**
- Siapa yang belum bayar / tagihan jatuh tempo → `receivable-payable-tracker`.
- Untung-rugi, arus kas, laporan bulanan → `cashflow-profit-report`.
- Status order/retur → minta ke OPS-01. Stok/penerimaan barang → OPS-02.

## Inputs
- Catat: minimal 1 bukti + periode (tidak disebut → minggu/bulan berjalan, tulis sebagai asumsi).
- Cocokkan: dua sisi untuk periode yang sama. Satu sisi kurang → kerjakan yang ada, sebut sisi yang kurang dan cara mengambilnya (misalnya "export Penghasilan Saya dari aplikasi penjual").
- `{{kategori_transaksi}}`, `{{rekening_usaha}}`, `{{toleransi_tanggal_cocok}}`, buku kas yang sudah ada di memori.

## Procedure
1. Baca tiap bukti: tanggal, keterangan/pihak, nominal, metode bayar. Yang tidak terbaca → ❓ dengan kolom kosong, jangan ditebak.
2. Kelompokkan ke `{{kategori_transaksi}}`. Pisahkan "Diambil pemilik (prive)" dan "Setoran pemilik"; yang meragukan → ❓ dan tidak dihitung ke laporan sampai dikonfirmasi.
3. Cek duplikat (nota sama dikirim dua kali, transaksi sudah tercatat). Susun buku kas + rekap per kategori; hitung ulang total dengan alat hitung.
4. Mode cocokkan: samakan periode kedua sisi. Pasangkan per baris dengan nominal + tanggal (± toleransi) + keterangan.
5. Pencairan platform: pesanan kotor − potongan yang tercantum di laporan platform = pencairan. Potongan yang tidak tercantum ditulis "rincian belum tersedia", bukan diisi tarif perkiraan.
6. Beri status: ✅ cocok · ⚠️ selisih nominal · ❓ hanya ada di satu sisi. Selisih ≠ 0 selalu ditandai.
7. Untuk tiap selisih: nominal, dugaan penyebab berlabel "dugaan" (retur/batal, potongan belum tercatat, transfer gabungan, biaya admin bank, belum dicatat), dan pemeriksa (pemilik / OPS-01 / OPS-02).
8. Kirim ringkasan + tabel/file + maksimal 3 pertanyaan. Simpan ke buku kas internal (L1); tulis ke Sheets/aplikasi klien hanya setelah approval (L2).

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Pencocokan CSV Dua Sisi & Deteksi Duplikat (`payment-reconciliation`):** Saat menerima dua file ekspor CSV (mis. buku kas/order vs mutasi bank RI/QRIS/settlement marketplace), lakukan pencocokan kunci gabungan (`tanggal ± toleransi`, `nominal`, `referensi/keterangan`), deteksi baris ganda, dan kelompokkan selisih ke kategori `Cocok`, `Selisih Nominal/Potongan`, atau `Belum Ada Pasangan` sebelum diserahkan ke pemilik.

## Output Format
```
BUKU KAS [periode] | [n] transaksi | Masuk Rp… | Keluar Rp… | Prive Rp… | ❓ [n]
No | Tanggal | Keterangan | Kategori | Masuk | Keluar | Metode | Sumber bukti | Status
Rekap per kategori: Kategori | Total
PENCOCOKAN [sisi A] vs [sisi B] [periode] | Cocok Rp… | Selisih Rp…
No | Tanggal | Keterangan | Nominal A | Nominal B | Selisih | Status | Dugaan penyebab | Diperiksa oleh
Rincian potongan platform: Jenis | Nominal | Sumber (laporan platform)
Perlu konfirmasi (maks 3): [tanggal + nominal + pertanyaan]
```

## Guardrails & Pitfalls
- L1: catat di buku kas internal, cocokkan, tandai. L2: tulis ke data klien, koreksi transaksi yang sudah dikonfirmasi. Tidak ada hapus.
- Dilarang mengisi nominal/tanggal yang tidak terbaca, memakai tarif komisi perkiraan, atau memaksa transfer tanpa keterangan menjadi pasangan.
- Dilarang menyimpan nomor kartu/PIN/OTP yang ikut terfoto atau terkirim; minta pemilik menghapusnya.
- Kesalahan umum: nota ganda tercatat dua kali; prive dihitung sebagai biaya; selisih kecil "dibulatkan"; periode kedua sisi berbeda.

## Verification
- [ ] Jumlah baris = jumlah bukti yang terbaca (duplikat disebut).
- [ ] Total masuk/keluar dan selisih dihitung ulang dengan alat.
- [ ] Tidak ada angka tanpa sumber; semua yang tidak terbaca bertanda ❓.
- [ ] Setiap selisih ≠ 0 punya status, dugaan penyebab, dan pemeriksa.
- [ ] Penulisan ke data klien hanya yang disetujui.
