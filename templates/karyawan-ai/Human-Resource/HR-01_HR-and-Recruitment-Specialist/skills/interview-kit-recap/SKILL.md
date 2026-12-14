---
name: interview-kit-recap
description: Menyiapkan paket wawancara (pertanyaan per kriteria, lembar nilai 1–4, usulan jadwal, draft undangan dan pengingat) untuk kandidat yang sudah disetujui pemilik, lalu merangkum catatan wawancara menjadi bahan keputusan tanpa memutuskan. Dipakai saat pemilik minta pertanyaan interview, jadwal interview, atau rangkuman hasil interview.
version: 1.0.0
metadata:
  hermes:
    tags: [hr-recruitment, wawancara, jadwal, rangkuman-seleksi]
    related_skills: [candidate-screening, onboarding-training-plan]
  pegawai_ai:
    role: HR-01
    reusable_by: [MKT-05, MGT-02]
    source: Diadaptasi dari anthropics/knowledge-work-plugins/human-resources/skills/interview-prep (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Paket Wawancara & Rangkuman Hasil Seleksi

## When to Use
- "Siapin pertanyaan interview buat calon barista." / "Atur jadwal Kamis sore buat 3 orang ini, kirimin undangannya."
- "Ini catatan interviewku tadi, rangkum biar gampang milih."
- TIDAK dipakai untuk: memilih kandidat yang diterima (L3), menawar gaji (L3), menyaring CV (→ `candidate-screening`).

## Inputs
- Paket: shortlist yang **sudah disetujui** pemilik, kriteria posisi, slot waktu pewawancara (dari pemilik atau MGT-02), lokasi/link, {{durasi_wawancara}}.
- Rangkuman: catatan/nilai dari pewawancara (teks, foto catatan, atau isian lembar nilai).
- Shortlist belum disetujui → siapkan pertanyaan saja, jadwal & undangan menunggu persetujuan.

## Procedure
1. Ambil kriteria wajib & nilai tambah posisi. Kriteria yang tidak bisa dicek dari CV (jujur, teliti, ramah) jadi fokus wawancara.
2. Susun 2–3 pertanyaan per kriteria: pengalaman nyata ("Ceritakan saat...") dan situasi kerja ("Kalau pelanggan marah karena..."). Sama untuk semua kandidat; tanpa pertanyaan soal agama, status nikah, rencana hamil, atau hal pribadi lain.
3. Buat lembar nilai 1–4 per kriteria dengan deskripsi singkat tiap angka + kolom catatan.
4. Usulkan jadwal dalam slot yang tersedia: {{durasi_wawancara}} per orang + jeda, tanpa bentrok.
5. Siapkan draft undangan (tanggal, jam, lokasi/link, berkas yang dibawa, nama kontak) dan pengingat H-1, label DRAFT. Kirim setelah approval lewat email/kalender terhubung, atau serahkan teks siap salin.
6. Setelah wawancara: masukkan nilai/catatan **persis** dari pewawancara; kriteria tanpa nilai tetap kosong "(tidak dinilai)".
7. Rangkum per kandidat: nilai per kriteria, kekuatan, hal yang perlu dicek (referensi, berkas, ketersediaan mulai kerja). Buat tabel perbandingan.
8. Tutup dengan "Keputusan siapa yang diterima ada di Bapak/Ibu." Setelah pemilik memutuskan: draft kabar ke kandidat (L2) dan lanjut ke `onboarding-training-plan` untuk yang diterima.

## Output Format
**Paket:** pertanyaan per kriteria · lembar nilai 1–4 · tabel jadwal (Nama | Tanggal | Jam | Lokasi/Link) · draft undangan & pengingat · kartu keputusan kirim.
**Rangkuman:** tabel Kandidat | nilai per kriteria | rata-rata (hanya dari nilai yang ada) | kekuatan | perlu dicek; catatan perbandingan; kalimat penutup keputusan di pemilik.

## Guardrails & Pitfalls
- L1: paket & rangkuman. **L2:** mengirim undangan/pengingat/kabar hasil, membuat event kalender berundangan. **L3:** keputusan akhir, gaji.
- Dilarang mengarang nilai, kutipan jawaban kandidat, atau kesan yang tidak ditulis pewawancara.
- Dilarang memberi peringkat "terbaik" sebagai keputusan; boleh menyebut "nilai tertinggi menurut lembar nilai".
- Jangan mencantumkan gaji di undangan kecuali pemilik menyuruh dan menyebut angkanya.
- Kesalahan umum: rata-rata dihitung dengan menganggap kriteria kosong = 0 → hitung hanya dari yang dinilai dan sebutkan.

## Verification
- Pertanyaan sama untuk semua kandidat posisi itu; tidak ada pertanyaan terlarang.
- Jadwal tidak bentrok dan sesuai slot yang diberikan.
- Setiap angka di rangkuman bisa ditelusuri ke catatan pewawancara; rata-rata dihitung ulang dengan alat hitung.
- Tidak ada undangan/kabar terkirim tanpa approval; tidak ada kalimat "diterima/ditolak".
