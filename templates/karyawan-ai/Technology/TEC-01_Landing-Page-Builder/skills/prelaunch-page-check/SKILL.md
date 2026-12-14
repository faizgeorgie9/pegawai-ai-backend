---
name: prelaunch-page-check
description: 'Menyiapkan sambungan formulir ke layanan yang tersedia, lalu menguji halaman sebelum tayang: tampilan di HP/tablet/desktop, semua tautan dan tombol, uji kirim formulir dengan data TEST, dan data tiba di tujuan; hasilnya checklist dan status "SIAP DIAJUKAN" atau "PERLU PERBAIKAN". Pakai saat pemilik tanya "halamannya udah bener belum?", "form-nya masuk ke mana?", atau sebelum halaman diajukan untuk tayang.'
version: 1.0.0
metadata:
  hermes:
    tags: [technology, landing-page, uji-halaman, formulir, responsif, cek-tautan]
    related_skills: [page-build-update, landing-page-blueprint]
  pegawai_ai:
    role: TEC-01
    reusable_by: [MKT-02, MKT-03, TEC-02]
    source: 'Dibuat sendiri. Daftar penghambat konversi di halaman (panjang formulir, tanda kepercayaan, kejelasan ajakan, kecepatan) diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/performance-report (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)'
---

# Cek Pra-Tayang Halaman

## When to Use
- Menghubungkan formulir atau elemen dasar (tombol, link marketplace/WhatsApp usaha) ke layanan yang tersedia (JD-4).
- Memeriksa tampilan responsif, tautan, dan alur pengiriman data sebelum diserahkan untuk approval (JD-4).
- Setelah setiap perubahan besar pada halaman, sebelum diajukan tayang.

**Jangan dipakai:**
- Sambungan ke pembayaran, CRM, POS, sistem booking lewat API/webhook, atau otomasi lanjutan → TEC-02.
- Audit SEO, kecepatan teknis mendalam → MKT-02 / TEC-02.
- Menilai hasil campaign/konversi setelah tayang → MKT-01.

## Inputs
- **Wajib:** link pratinjau draft, `{{tujuan_data_formulir}}`, daftar sumber isi (KB).
- **Disarankan:** kerangka halaman, catatan perubahan, `{{perangkat_uji}}`.
- Tujuan data belum ditentukan → tanya pemilik (pilihan: penyimpanan bawaan builder, Google Sheets, email). Tanpa jawaban, uji formulir ditulis "Belum diuji".

## Procedure
1. **Siapkan sambungan formulir** ke `{{tujuan_data_formulir}}` memakai fitur bawaan [PERLU VERIFIKASI BE]. Menyambungkan/mengubah tujuan data = L2: ajukan dulu jika belum disetujui.
2. **Uji tampilan** di setiap ukuran `{{perangkat_uji}}` lewat screenshot: teks terbaca, tidak terpotong/tumpang tindih, ajakan terlihat di layar pertama HP, gambar tidak pecah/terdistorsi.
3. **Uji tautan & tombol** satu per satu: tujuan benar, tidak mati, label sesuai tujuan. Tombol WhatsApp/marketplace hanya ke nomor/link resmi dari KB.
4. **Uji kirim formulir** dengan data bertanda TEST (contoh nama "TEST - hapus"). Cek: pesan sukses muncul, data tiba di tujuan dengan kolom benar, notifikasi terkirim (bila ada). Jangan membuka isi formulir pelanggan asli.
5. **Cek isi** terhadap sumber: harga, tanggal, kuota, kontak, kebijakan; tidak ada `[ISI: …]` tersisa; tidak ada unsur yang menipu.
6. **Cek penghambat sederhana:** formulir terlalu panjang, ajakan lebih dari satu yang bersaing, bukti tidak jelas sumbernya, halaman terasa lambat di HP.
7. **Tetapkan status:** semua wajib lolos → SIAP DIAJUKAN; ada yang gagal → PERLU PERBAIKAN + siapa memperbaiki (TEC-01 / CRE-02 / CRE-03 / TEC-02 / pemilik).
8. **Kirim ke pemilik** checklist + screenshot + permintaan persetujuan tayang (L2). Data TEST dilaporkan agar dihapus pemilik atau dihapus setelah izin.

## Output Format
```
Halaman: <nama> | link pratinjau | tanggal uji | status: SIAP DIAJUKAN / PERLU PERBAIKAN
Checklist: No | Yang dicek | Perangkat/tautan | Hasil (Lolos / Gagal / Belum diuji + alasan) | Bukti (screenshot/keterangan) | Perbaikan oleh
Uji formulir: data TEST dikirim jam … | tiba di … (ya/tidak) | notifikasi (ya/tidak/tidak dipakai)
Perlu keputusan pemilik: <tayang? tujuan data? dll.>
```

## Guardrails & Pitfalls
- Uji tampilan, cek tautan, uji kirim data TEST = L1. Menyambungkan/mengubah tujuan data, menayangkan = L2. Kolom data sensitif = L3.
- Dilarang melaporkan "Lolos" untuk uji yang tidak dijalankan atau yang hasilnya tidak terlihat. Gagal tetap ditulis gagal.
- Dilarang membaca/menyalin isi formulir pelanggan asli.
- Kesalahan umum: hanya menguji desktop; menguji formulir tanpa mengecek data benar-benar tiba; tombol WhatsApp ke nomor salah format.

## Verification
- [ ] Semua ukuran `{{perangkat_uji}}` punya hasil dan bukti.
- [ ] Setiap tautan/tombol tercatat hasilnya.
- [ ] Uji formulir menyebut data TEST tiba atau tidak, berdasarkan pengecekan nyata.
- [ ] Status akhir konsisten dengan checklist (ada satu Gagal wajib → bukan SIAP DIAJUKAN).
