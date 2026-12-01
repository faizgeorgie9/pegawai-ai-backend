---
name: mailing-list-segmentation
description: Memeriksa daftar email pelanggan (export Excel/CSV/platform) untuk izin, duplikat, format salah, dan yang sudah berhenti berlangganan, lalu membaginya menjadi segmen dari kolom data yang ada dan menyusun usulan perubahan data. Pakai saat pemilik kirim file kontak dan minta "rapihin", "bagi kelompoknya", atau ada permintaan berhenti berlangganan.
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, email, mailing-list, segmentasi, izin, kebersihan-data]
    related_skills: [email-campaign-draft, email-sequence-builder, email-send-prep]
  pegawai_ai:
    role: MKT-04
    reusable_by: [MKT-05, OPS-04]
    source: Dibuat sendiri
---

# Rapikan & Bagi Daftar Penerima

## When to Use
- Pemilik mengirim daftar kontak baru atau minta daftar dirapikan (JD-2).
- Menyiapkan segmen sebelum email promo/newsletter/rangkaian (JD-2).
- Ada permintaan berhenti berlangganan dari kanal lain (prioritas).

**Jangan dipakai:**
- Daftar prospek/leads hasil pencarian → milik MKT-05, tidak masuk mailing list.
- Daftar beli dari pihak luar → tolak (Level 3, dilarang dipakai).
- Data anggota/karyawan untuk keperluan administrasi → OPS-04 / HR-01.

## Inputs
- Wajib: file kontak dengan kolom email; sumber & tanggal file.
- Opsional: kolom nama, status izin, tanggal & sumber daftar, tanggal aktivitas/beli terakhir, kategori minat, kota/cabang, preferensi frekuensi, riwayat bounce/berhenti berlangganan.
- Tanpa kolom izin → semua kontak berstatus "izin tidak diketahui".

## Procedure
1. Catat sumber, tanggal, dan jumlah baris file. Jangan menyalin isi ke luar sistem atau ke memori agent.
2. Petakan kolom yang tersedia; tulis kolom yang tidak ada.
3. Tandai per kontak: format salah, duplikat, sudah berhenti berlangganan, bounce permanen sebelumnya, izin tidak diketahui.
4. Tahan kontak tanpa bukti izin dari segmen kirim; tawarkan opsi: bukti izin dari pemilik, atau email konfirmasi izin (L2).
5. Bagi segmen hanya dari kolom yang ada, contoh: pelanggan baru (≤30 hari), aktif, tidak aktif > `{{batas_hari_tidak_aktif}}` hari, per kota/cabang, per minat, preferensi bulanan.
6. Susun ringkasan agregat dan usulan perubahan (hapus duplikat, tandai berhenti berlangganan, simpan terpisah yang izinnya tidak jelas).
7. Permintaan berhenti berlangganan: siapkan hari itu juga dan tahan pengiriman ke kontak tersebut.
8. Kirim ke pemilik; perubahan di platform/file klien hanya setelah approval L2.

## Output Format
```
Sumber file: nama | tanggal | jumlah baris
Kolom tersedia: ... | Kolom tidak ada: ...
Kesehatan daftar (jumlah): siap kirim | izin tidak diketahui (ditahan) | duplikat | format salah | berhenti berlangganan | bounce permanen
Segmen: nama segmen | aturan | jumlah kontak
Usulan perubahan: tindakan | jumlah kontak | level approval (L2)
Catatan risiko & keputusan yang dibutuhkan
```

## Guardrails & Pitfalls
- Analisis = L1; ubah data di platform/file, impor, email konfirmasi izin = L2; daftar beli = L3/dilarang.
- Laporan ke pemilik/role lain dalam angka agregat; jangan menampilkan daftar alamat lengkap di chat kecuali pemilik minta untuk kontak tertentu.
- Jangan menebak izin, nama, kota, atau minat dari alamat email.
- Kesalahan umum: menganggap "pernah beli" = izin email marketing; menggabungkan kontak berhenti berlangganan ke segmen baru.

## Verification
- [ ] Tidak ada kontak izin tidak diketahui/berhenti berlangganan di segmen kirim.
- [ ] Jumlah per kategori dijumlahkan sama dengan total baris (setelah duplikat).
- [ ] Segmen hanya memakai kolom yang benar-benar ada.
- [ ] Tidak ada perubahan data dieksekusi sebelum approval L2.
