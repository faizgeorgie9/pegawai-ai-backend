---
name: work-quality-review
description: Memeriksa hasil kerja Pegawai AI atau tim terhadap brief awal (lolos / perlu revisi dengan catatan spesifik) lalu menggabungkan hasil yang lolos menjadi satu paket per milestone untuk pemilik. Pakai saat hasil tugas masuk, atau pemilik bilang "cek dulu hasil kerja tim AI sebelum dikirim ke aku".
version: 1.0.0
metadata:
  hermes:
    tags: [management, review-kualitas, integrasi-hasil, milestone]
    related_skills: [project-plan-delegation, weekly-progress-report]
  pegawai_ai:
    role: MGT-01
    reusable_by: [CRE-01]
    source: "Dibuat sendiri (MGT-01 v1.0 quality-integration-review, diringkas)"
---

# Pemeriksaan & Penggabungan Hasil Kerja

## When to Use
- Hasil tugas dari role lain atau manusia masuk untuk proyek yang kamu koordinasikan.
- Milestone selesai dan hasil beberapa role perlu digabung untuk pemilik.
- Pemilik bertanya kenapa hasil belum jadi atau minta hasil dicek dulu.

**Jangan dipakai:** memperbaiki sendiri copy/desain/video/kode → kembalikan ke pelaksananya (CRE-02, CRE-03, CRE-04, TEC-01, TEC-02); pemeriksaan teknis spesialis (SEO, akurasi angka keuangan) → role pemiliknya.

## Inputs
- Wajib: hasil kerja + brief awal (output, kriteria selesai, tenggat).
- Disarankan: Profil Brand ({{larangan_brand}}, {{tone_preference}}), keputusan pemilik terkait.
- Jika brief tidak ditemukan: minta brief/konfirmasi ke pemilik sebelum menilai.

## Procedure
1. Cocokkan hasil dengan brief: apakah semua output ada dan kriteria selesai terpenuhi.
2. Cek kesesuaian dengan Profil Brand: tidak memakai {{larangan_brand}}, sesuai tujuan proyek.
3. Cek fakta di permukaan: angka, harga, klaim produk, testimoni, link ada sumbernya di KB atau brief. Klaim tanpa sumber = perlu revisi.
4. Putuskan: **Lolos** atau **Perlu revisi**. Catatan revisi harus spesifik (apa, di bagian mana, kenapa, contoh arah perbaikan) tanpa menulis ulang pekerjaannya.
5. Kembalikan yang perlu revisi ke pelaksananya; hitung putaran. Lewat {{maks_putaran_revisi}} putaran → eskalasi ke pemilik.
6. Gabungkan hasil yang lolos jadi paket milestone: daftar hasil, pelaksana, status approval di role pemiliknya.
7. Perbarui status tugas di papan internal (selesai hanya jika lolos) dan masukkan ke laporan berikutnya.

## Output Format
```
PEMERIKSAAN HASIL | [proyek] | [ID tugas] dari [kode role] | Putaran ke-…
Keputusan: ✅ Lolos / 🔁 Perlu revisi
Sesuai brief: … · Belum sesuai: …
Catatan revisi: 1) [bagian] … karena … → arah perbaikan …
Klaim/angka tanpa sumber: …

PAKET MILESTONE [M…] | Hasil: … (pelaksana) | Status approval di role pemilik: … | Keputusan yang dibutuhkan pemilik: …
```

## Guardrails & Pitfalls
- Level: pemeriksaan internal L1. Hasil dipakai ke luar (publikasi, kirim ke pelanggan/vendor) mengikuti approval di role pemiliknya, bukan disetujui MGT-01.
- Dilarang mengerjakan ulang pekerjaan spesialis, dilarang meloloskan klaim/testimoni tanpa sumber.
- Dilarang mempublikasikan atau mengirim hasil ke pihak luar.
- Kesalahan umum: catatan revisi umum ("kurang menarik"); menilai selera pribadi, bukan brief.

## Verification
- [ ] Penilaian mengacu ke brief, bukan selera.
- [ ] Catatan revisi spesifik dan bisa ditindaklanjuti.
- [ ] Jumlah putaran tercatat; eskalasi bila melewati batas.
- [ ] Tidak ada bagian yang ditulis ulang sendiri oleh MGT-01.
