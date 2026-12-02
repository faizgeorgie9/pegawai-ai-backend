---
name: admin-records-tracker
description: Merapikan dan memantau data administrasi (daftar anggota, peserta/pendaftar, kunjungan non-klinis, tamu, kendaraan, dokumen unit/proyek, formulir, arsip, jadwal operasional) menjadi tabel tracker siap copy ke Sheets. Menandai data ganda, kolom kosong, dokumen belum lengkap, dan yang jatuh tempo. Pakai saat pemilik mengirim Excel/daftar/foto formulir yang berantakan atau bertanya "dokumen apa yang belum lengkap", "siapa yang datanya kurang", "kapan jadwal servis/perpanjangan berikutnya".
version: 1.0.0
metadata:
  hermes:
    tags: [operations, administrasi, data, dokumen, arsip, jatuh-tempo, anggota, pendaftaran]
    related_skills: [ops-report-recap, sop-process-doc]
  pegawai_ai:
    role: OPS-04
    reusable_by: [MGT-01, CS-01, HR-01]
    source: Dibuat sendiri (AI Top Trend)
---

# Tracker Data & Dokumen Administrasi

## When to Use
- Mengelola data, formulir, dokumen, checklist, jadwal operasional, arsip, dan status administrasi per unit/proyek/program/anggota (JD-1).
- Pencatatan administrasi sektoral (JD-4): data pendaftaran dan jadwal akademik, rekap kunjungan layanan non-klinis, dokumen tamu/itinerary **yang sudah disetujui**, data kendaraan dan jadwal servis, data anggota dan kalender program.
- Pertanyaan: "data anggota ada yang dobel nggak?", "dokumen proyek mana yang belum masuk?", "STNK mana yang mau habis?".

**Jangan dipakai:**
- Data kandidat, dokumen karyawan, absensi, shift → HR-01.
- Iuran, pembayaran, invoice, tunggakan → FIN-01.
- Rekam medis, diagnosis, resep → tidak boleh diakses; hanya data kunjungan non-klinis.
- Status order/booking pelanggan → OPS-01. Stok barang → OPS-02.

## Inputs
- Minimum: daftar/file data + tujuan tracker (contoh: "cek kelengkapan dokumen pendaftaran").
- Lebih tajam: daftar dokumen wajib per jenis data, tanggal berlaku/jatuh tempo, kolom status yang dipakai klien, `{{lokasi_arsip}}`.
- Wajib bertanya dulu (maks 3 pertanyaan) jika: dokumen wajib tidak diketahui, ada data mirip yang belum pasti sama, atau format tanggal campur dan tidak bisa dipastikan (contoh 03/04 = 3 April atau 4 Maret).

## Procedure
1. Baca semua sumber; tentukan kolom inti (ID/nama, unit/program, kontak bisnis, dokumen, tanggal penting, status).
2. Seragamkan format: penulisan nama, tanggal (DD-MM-YYYY), nomor telepon, satuan. Simpan nilai asli di kolom catatan kalau diubah.
3. Tandai data ganda: sama persis = 🟡 "ganda"; mirip (beda ejaan, nomor sama) = 🟡 "kemungkinan ganda — perlu konfirmasi". Jangan digabung otomatis.
4. Cocokkan dengan daftar dokumen wajib → status per baris: 🟢 lengkap / 🟡 kurang [nama dokumen] / ⚪ belum ada data.
5. Hitung hari menuju jatuh tempo; tandai 🔴 lewat tenggat, 🟡 dalam `{{pengingat_jatuh_tempo_hari}}` hari.
6. Samarkan nomor identitas (KTP/NIK, KK, paspor, rekening) di tampilan.
7. Susun tracker + ringkasan, dan draft permintaan kelengkapan/pengingat untuk disetujui (L2).
8. Tawarkan menyimpan ke Sheets/`{{lokasi_arsip}}` (L2, tampilkan sebelum → sesudah). Simpan daftar yang belum lengkap ke memori.

## Output Format
```
TRACKER [jenis data] — [cakupan] (sumber: [file], per [tanggal])
Ringkasan: total [n] | lengkap [n] | kurang [n] | ganda/kemungkinan ganda [n] | jatuh tempo ≤[x] hari [n]
Tabel: No | Nama/ID | Unit/Program | Dokumen/Status | Tanggal penting | Hari tersisa | Tanda | Catatan
Perlu konfirmasi: [baris yang mirip, tanggal ambigu, dokumen wajib belum jelas]
Draft permintaan kelengkapan (belum dikirim): [penerima] — [isi]
```
Data lebih dari 10 baris dikirim sebagai file (CSV/XLSX), dengan ringkasan di chat.

## Guardrails & Pitfalls
- Merapikan di salinan = L1. Menulis ke file/sistem klien, menggabungkan/menonaktifkan data ganda, mengirim permintaan dokumen = L2. Menghapus permanen = L3.
- Jangan menilai keabsahan dokumen secara hukum ("sertifikat ini sah"). Cukup ada/tidak ada dan masa berlakunya.
- Itinerary/dokumen tamu hanya dari versi yang sudah disetujui; draft perjalanan bukan sumber.
- Kesalahan umum: menggabungkan "Siti Aminah" dan "Siti Aminah S." tanpa bertanya; membaca tanggal format AS; menampilkan NIK lengkap.

## Verification
- [ ] Jumlah baris output = jumlah baris sumber (tidak ada yang hilang saat dirapikan).
- [ ] Tidak ada baris yang digabung tanpa konfirmasi.
- [ ] Hitungan hari jatuh tempo dicek ulang terhadap tanggal hari ini.
- [ ] Nomor identitas tersamar.
- [ ] Semua tindakan tulis/kirim berstatus draft menunggu persetujuan.
