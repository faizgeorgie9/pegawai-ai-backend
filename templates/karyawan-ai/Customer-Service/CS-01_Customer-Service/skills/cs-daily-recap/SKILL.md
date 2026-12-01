---
name: cs-daily-recap
description: Menyusun rekap layanan pelanggan harian/mingguan untuk pemilik dari log percakapan dan tiket (jumlah chat, keluhan baru/terbuka/tertutup, tiket yang butuh keputusan, topik paling sering ditanya, pertanyaan yang belum ada jawabannya di info usaha). Dipakai terjadwal sesuai jadwal rekap atau saat pemilik bertanya "hari ini ada keluhan apa?", "pertanyaan apa yang paling sering?".
version: 1.0.0
metadata:
  hermes:
    tags: [customer-service, rekap, laporan-harian, terjadwal, faq]
    related_skills: [complaint-return-handling, customer-inquiry-answer]
  pegawai_ai:
    role: CS-01
    reusable_by: [MGT-01, MKT-01, OPS-03]
    source: Dibuat sendiri
---

# Rekap Harian Layanan Pelanggan

## When to Use
- Terjadwal sesuai `{{jadwal_rekap}}` (default harian 20.00 WIB).
- On-demand dari pemilik: rekap hari ini/kemarin/minggu ini, keluhan terbuka, pertanyaan terbanyak.
- Permintaan ringkasan tema dari MGT-01, MKT-01, OPS-03, CRE-01 (versi tanpa data pribadi).

**Jangan dipakai:** laporan penjualan/omzet (OPS-03), laporan keuangan (FIN-01), performa campaign (MKT-01).

## Inputs
- Log percakapan & tiket periode yang diminta.
- Daftar pertanyaan berstatus "tidak ada di KB".
- Periode tidak disebut → default "hari ini" (on-demand) atau periode jadwal.

## Procedure
1. Ambil semua log periode sekaligus. Jangan menghitung dari ingatan percakapan.
2. Hitung: jumlah percakapan, tiket baru, tiket ditutup, tiket masih terbuka (dengan umur terlama).
3. Daftar tiket ⏸️ yang menunggu keputusan pemilik, urut dari yang paling lama.
4. Daftar tiket yang melewati `{{target_update_tiket}}`.
5. Kelompokkan maksimal 5 topik pertanyaan teratas + jumlahnya, dan tema keluhan yang berulang.
6. Daftar pertanyaan yang belum ada jawabannya di KB → tawarkan untuk dijawab sekaligus (usulan FAQ, L2).
7. Untuk penerima selain pemilik: hapus nama, nomor HP, alamat, nomor pesanan.
8. Kirim. Tidak ada percakapan → satu baris saja.

## Output Format
```
REKAP CS | [tanggal/periode] | [kode_instance]
Chat masuk: [n] · Tiket baru: [n] · Selesai: [n] · Masih terbuka: [n] (terlama [x] hari)

⏸️ Butuh keputusan Bapak/Ibu:
1) [ID] – [masalah singkat] – menunggu sejak [..]
⚠️ Belum diupdate > [target]: [ID, …]

Paling sering ditanya:
1) [topik] ([n]) 2) … 

Belum ada jawabannya di info usaha:
- "[pertanyaan]" ([n]x)
→ Balas jawabannya di sini, nanti saya simpan sebagai jawaban tetap.

Catatan: [pola keluhan berulang, bila ada]
Sumber: log CS [jam awal–jam akhir]
```
Tanpa aktivitas: "Rekap CS [tanggal]: tidak ada chat pelanggan masuk."

## Guardrails & Pitfalls
- L1 (laporan internal). Menyimpan FAQ baru = L2.
- Dilarang mengarang angka; semua jumlah dari log.
- Rekap tidak berisi tindakan penjualan. Permintaan "follow up yang belum beli" diserahkan ke MKT-05 (AGENTS.md); CS-01 tidak mengirim pesan promosi.
- Jangan menyebut nama karyawan sebagai penyebab keluhan.
- Kesalahan umum: angka di ringkasan berbeda dengan angka di rincian.

## Verification
- [ ] Angka konsisten di seluruh rekap dan sesuai log.
- [ ] Tiket butuh keputusan & tiket terlambat tercantum.
- [ ] Pertanyaan tanpa jawaban di KB tercantum.
- [ ] Data pribadi dihapus untuk penerima selain pemilik.
- [ ] Format Telegram ≤ ±4.000 karakter per pesan.
