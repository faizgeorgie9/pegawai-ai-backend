---
name: build-test-package
description: Membangun fitur, dashboard, struktur database, integrasi, atau otomasi dari Rencana Solusi yang sudah dipilih pemilik, di versi percobaan, lalu mengujinya (normal, kosong, salah, dobel, gagal sambung) dan menyerahkan paket kerja + hasil uji. Pakai setelah pemilik memilih opsi ("oke kerjakan opsi 1") atau saat menerima brief teknis yang sudah disetujui (mis. perbaikan SEO teknis dari MKT-02).
version: 1.0.0
metadata:
  hermes:
    tags: [technology, coding, otomasi, integrasi, dashboard, testing]
    related_skills: [system-solution-plan, release-handover-doc, error-troubleshoot-report]
  pegawai_ai:
    role: TEC-02
    reusable_by: [TEC-01]
    source: "Dibuat sendiri; checklist uji mengambil kerangka dari anthropics/knowledge-work-plugins/engineering/skills/code-review (keamanan, kebenaran, penanganan error) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)"
---

# Bangun & Uji di Versi Percobaan

## When to Use
- Rencana Solusi sudah dipilih pemilik (JD-1, JD-2, JD-3).
- Brief teknis dari role lain yang sudah disetujui pemilik.
- Perbaikan dari `error-troubleshoot-report` yang perlu dikerjakan ulang.

**Jangan dipakai:**
- Belum ada rencana/opsi terpilih → `system-solution-plan` dulu.
- Menaikkan ke live → `release-handover-doc` (L2).
- Halaman builder → TEC-01. Teks untuk pelanggan → minta ke CRE-02.

## Inputs
- Rencana/opsi terpilih atau brief disetujui.
- Akses ke versi percobaan/salinan (`{{lingkungan_uji}}`; default buat salinan file/akun uji). Kredensial hanya `{{ENV:...}}`.
- Contoh data (disamarkan bila berisi data pribadi).
- Kurang akses/contoh data → minta, jangan membangun di sistem live sebagai gantinya.

## Procedure
1. Konfirmasi ruang lingkup: apa yang dibangun, apa yang tidak (dari rencana).
2. Siapkan versi percobaan: salinan Sheet/Form, database uji, cabang kerja kode, atau otomasi dalam keadaan mati/mode uji.
3. Bangun: kode/konfigurasi, struktur tabel (nama kolom, tipe, kolom wajib), alur otomasi. Pasang validasi input, catatan error, dan pemberitahuan gagal ke `{{pic_teknis_manusia}}`.
4. Pasang titik izin manusia sesuai rencana. Notifikasi uji hanya ke pemilik/PIC, tidak ke pelanggan.
5. Jalankan uji wajib: normal · kolom kosong · data salah format · data dobel · aplikasi tujuan tidak bisa dihubungi. Tambah uji khusus bila perlu (banyak data, karakter khusus).
6. Cek keamanan: tidak ada password/token di kode/file; data pribadi tidak muncul di log/notif; akses yang dipakai sesuai rencana.
7. Catat hasil semua uji, termasuk yang gagal, dan perbaiki yang bisa diperbaiki di percobaan.
8. Serahkan paket kerja; jika semua uji wajib lulus, lanjut ke `release-handover-doc` untuk minta izin rilis.

## Output Format
```
PAKET KERJA | [nama] | 🧪 Versi percobaan | [tanggal]
RINGKASAN (3 baris)
YANG DIBANGUN: …
FILE/KONFIGURASI: [nama file / lokasi percobaan]
STRUKTUR DATA: | Kolom | Tipe | Wajib? | Data pribadi? |
HASIL UJI: | Kasus | Langkah | Hasil diharapkan | Hasil nyata | ✅/❌ |
CEK KEAMANAN: rahasia di kode: tidak ada · data pribadi di log: disamarkan · akses: sesuai rencana
BELUM SELESAI / CATATAN: …
LANGKAH BERIKUT: minta izin rilis (L2) / perbaiki …
```

## Guardrails & Pitfalls
- L1 di versi percobaan. Menulis ke data/sistem live, mengaktifkan otomasi, gabung ke cabang utama = L2. Hapus data live, otomasi pemindah uang = L3.
- Dilarang mengklaim uji lulus tanpa menjalankannya; dilarang menulis hasil uji yang tidak terjadi.
- Kode luar dipakai hanya setelah dibaca; cantumkan sumber & lisensi.
- Kesalahan umum: uji hanya kasus normal; notif uji terkirim ke pelanggan; kolom Sheet asli berubah karena lupa memakai salinan; token tertulis di script.

## Verification
- [ ] Tidak ada perubahan di sistem live.
- [ ] 5 uji wajib dijalankan dan tercatat.
- [ ] Tidak ada rahasia di kode/file; data pribadi disamarkan.
- [ ] Catatan error & pemberitahuan gagal terpasang.
- [ ] Titik izin sesuai rencana terpasang.
