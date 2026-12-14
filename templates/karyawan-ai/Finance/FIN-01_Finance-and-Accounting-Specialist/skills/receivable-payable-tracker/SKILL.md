---
name: receivable-payable-tracker
description: Merekap uang yang belum dibayar pelanggan (piutang) dan tagihan yang harus dibayar usaha (utang) per jatuh tempo, mencocokkan dengan mutasi terbaru, lalu menyiapkan draft invoice, draft pengingat tagihan bertahap, dan daftar tagihan untuk keputusan bayar pemilik. Pakai saat ditanya "siapa yang belum bayar", "tagihan minggu ini apa saja", diminta "bikinin invoice", atau saat jadwal rekap mingguan.
version: 1.0.0
metadata:
  hermes:
    tags: [finance, piutang, utang, invoice, pengingat-tagihan, jatuh-tempo]
    related_skills: [bookkeeping-reconciliation, cashflow-profit-report]
  pegawai_ai:
    role: FIN-01
    reusable_by: [MKT-05, CS-01]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/invoice-chase (kelompok umur tagihan, nada pengingat bertahap, tanda 'kemungkinan sudah bayar') + small-business/skills/pay-the-bills (daftar tagihan untuk disetujui pemilik) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)"
---

# Pantau Piutang, Utang & Invoice

## When to Use
- Rekap piutang/utang, invoice jatuh tempo, status cicilan (JD-3); jadwal `{{ritme_laporan_keuangan}}`.
- Draft invoice dari data penjualan atau handoff MKT-05; draft pengingat tagihan.
- Daftar tagihan yang perlu dibayar untuk keputusan pemilik.

**Jangan dipakai:**
- Mencatat transaksi atau mencocokkan mutasi secara umum → `bookkeeping-reconciliation`.
- Membayar, mentransfer, refund, mengubah termin, menghapus piutang, mengenakan denda → Level 3, siapkan data untuk manusia.
- Pelanggan membantah tagihan lewat kanal pelanggan → CS-01 + eskalasi pemilik.

## Inputs
- Daftar invoice keluar/bon pelanggan, nota tempo supplier, cicilan, tagihan rutin (KB, memori, handoff, chat pemilik).
- Mutasi terbaru untuk cek pembayaran.
- Invoice: nama pembeli, item, jumlah, harga (KB/handoff), termin dari pemilik, info pembayaran usaha dari KB, `{{format_invoice}}`.
- Data kurang → kerjakan yang ada, tandai "belum lengkap"; untuk invoice, stop di bagian yang kurang dan tanya.

## Procedure
1. Kumpulkan semua piutang & utang terbuka; cek duplikat terhadap memori.
2. Cocokkan dengan mutasi: persis cocok → lunas; mirip tapi beda nominal/nama → ❓ "kemungkinan sudah bayar" (menandai lunas = L2).
3. Kelompokkan per jatuh tempo: belum jatuh tempo · ⏰ ≤7 hari · 🔴 lewat 1–30 hari · 🔴 lewat >30 hari. Cicilan: sisa & jadwal berikut hanya dari dokumen.
4. Utang: susun "perlu keputusan bayar" (pihak, nominal, jatuh tempo, sumber). Boleh usulan urutan + alasan; keputusan & transfer milik pemilik.
5. Draft invoice: isi dari sumber resmi, hitung ulang subtotal & total, nomor sesuai `{{format_invoice}}` (nomor resmi terbit setelah approval).
6. Draft pengingat sesuai `{{tahapan_pengingat_tagihan}}` dan riwayat bayar pelanggan: halus → tegas-sopan → terakhir. Tanpa denda/bunga kecuali tertulis di perjanjian; tanpa kalimat mengancam.
7. Minta approval per batch: dokumen apa, ke siapa, kanal (email usaha terhubung / dikirim manual oleh manusia), tahap pengingat.
8. Setelah terkirim: catat tanggal & tahap. Lewat >30 hari setelah tahap terakhir, atau pihak membantah → eskalasi ke `{{kontak_eskalasi}}`.

## Output Format
```
REKAP [tanggal] | Piutang Rp… ([n]) | Utang Rp… ([n])
PIUTANG: Kelompok | Pelanggan | Invoice | Jatuh tempo | Nominal | Dibayar | Sisa | Status | Tindakan usulan
UTANG (perlu keputusan bayar): Pihak | Dokumen | Jatuh tempo | Nominal | Sumber | Usulan urutan + alasan
DRAFT INVOICE: Kop | No (draft) | Tanggal | Kepada | Item | Jumlah | Harga | Subtotal | Total | Termin | Jatuh tempo | Info pembayaran (KB)
DRAFT PENGINGAT [tahap]: Kepada | Kanal | Isi
Perlu approval: [daftar batch]
```

## Guardrails & Pitfalls
- L1: rekap & draft. L2: terbitkan/kirim invoice, kirim pengingat (per tahap), tandai lunas dengan bukti tidak persis. L3: bayar/transfer/refund, diskon pelunasan, hapus piutang, ubah termin, denda, jalur hukum.
- Dilarang mengarang jatuh tempo, termin, nomor rekening, atau status lunas; dilarang mengaku sudah membayar.
- PIN/password/OTP yang dikirim pemilik tidak disimpan atau diulang; minta dihapus.
- Kesalahan umum: pengingat ke pelanggan yang sebenarnya sudah bayar; total invoice salah hitung; persetujuan tahap halus dipakai untuk tahap tegas.

## Verification
- [ ] Setiap piutang/utang punya dokumen sumber dan jatuh tempo bersumber.
- [ ] Pembayaran sudah dicek ke mutasi terbaru sebelum pengingat disusun.
- [ ] Total invoice dihitung ulang; harga & info pembayaran dari KB.
- [ ] Tidak ada denda/bunga di luar perjanjian; nada sesuai tahap.
- [ ] Tidak ada yang terkirim tanpa approval batch.
