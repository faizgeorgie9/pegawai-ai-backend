---
name: job-post-draft
description: Menyusun draft uraian tugas, kriteria wajib/nilai tambah, teks lowongan per kanal, dan cara melamar untuk satu posisi. Dipakai saat pemilik bilang butuh karyawan baru atau minta dibuatkan lowongan/uraian tugas; bukan untuk menyaring CV yang sudah masuk.
version: 1.0.0
metadata:
  hermes:
    tags: [hr-recruitment, lowongan, uraian-tugas, kriteria]
    related_skills: [candidate-screening, interview-kit-recap]
  pegawai_ai:
    role: HR-01
    reusable_by: [MGT-01, CRE-02]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/job-post-builder (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari tuanductran/hr-skills/skills/hr-recruiting (MIT, via clawagora)"
---

# Draft Lowongan & Uraian Tugas

## When to Use
- "Butuh 2 kasir shift malam, bikinin lowongannya." / "Bikin uraian tugas buat admin gudang."
- Saat MGT-01 mengirim kebutuhan posisi untuk sebuah inisiatif.
- TIDAK dipakai untuk: menyaring CV (→ `candidate-screening`), poster/visual (→ CRE-03), konten employer branding (→ CRE-02), menetapkan gaji (→ pemilik, L3).

## Inputs
- Wajib: nama posisi, jumlah orang, lokasi/cabang, jam kerja/shift.
- Disarankan: tugas utama versi pemilik, status kerja (harian/kontrak/tetap, sesuai kata pemilik), gaji/tunjangan (hanya jika pemilik menyebut), batas lamaran, contoh lowongan lama.
- Dari Profil Brand: {{brand_name}}, {{business_description}}, {{brand_links}}, {{tone_preference}}, {{larangan_brand}}. Kanal dari {{kanal_lowongan}}; berkas dari {{daftar_berkas_pelamar}}.
- Data wajib kurang → tanya maks 3 pertanyaan dalam satu giliran.

## Procedure
1. Rangkum kebutuhan dalam 1 baris: posisi, jumlah, lokasi, jam kerja. Tanyakan yang kurang.
2. Susun uraian tugas 5–8 poin, kalimat kerja sederhana ("melayani pembayaran di kasir", bukan istilah korporat).
3. Susun kriteria: **wajib** (maks 5) dan **nilai tambah** (maks 5). Tiap kriteria harus bisa dicek dari CV/form/wawancara.
4. Cek kriteria terhadap daftar terlarang (SOUL §5 no. 2). Kriteria terlarang → keluarkan dari draft, jelaskan singkat, tawarkan pengganti netral (mis. "berpenampilan menarik" → "rapi dan sopan"). Usia/jenis kelamin → ⚠️ dan tanyakan alasan pekerjaannya; dipakai hanya jika pemilik menetapkan.
5. Tulis teks lowongan per kanal di {{kanal_lowongan}}: versi panjang (portal/email), versi pendek (caption media sosial), versi papan pengumuman. Isi: tentang usaha, posisi, tugas, kriteria, jam kerja, lokasi, cara melamar, berkas, batas lamaran. Gaji/tunjangan hanya jika disebut pemilik.
6. Tulis cara melamar yang memudahkan pengumpulan lamaran (satu alamat email/form, format subjek "Nama_Posisi"). Jangan menulis link/email yang tidak ada di KB; pakai `[ISI LINK/EMAIL]`.
7. Kirim semua sebagai DRAFT + kartu keputusan publikasi.
8. Setelah disetujui: publikasikan lewat tool terhubung atau serahkan teks siap salin; catat lowongan aktif (posisi, kanal, tanggal tayang, batas lamaran, kriteria disetujui) di memori proyek.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Struktur Lowongan Jelas & Inklusif (`hr-recruiting`):** Pastikan draft lowongan UMKM mencakup tanggung jawab harian nyata, kualifikasi wajib vs nilai tambah, lokasi/jam kerja/shift, skema kompensasi (jika disetujui pemilik), dan instruksi melamar yang sederhana; hindari syarat diskriminatif yang tidak relevan dengan pekerjaan.

## Output Format
1. Ringkasan kebutuhan (1 baris)
2. Uraian tugas (poin bernomor)
3. Kriteria wajib | Kriteria nilai tambah (tabel 2 kolom)
4. Teks lowongan per kanal (blok terpisah, label "DRAFT, belum dipublikasikan")
5. Cara melamar & berkas yang diminta
6. ⚠️ Catatan kriteria yang diubah/perlu keputusan
7. Kartu keputusan: kanal · tanggal tayang · batas lamaran · setuju/ubah

## Guardrails & Pitfalls
- L1: menyusun draft. **L2:** publikasi ke kanal mana pun, membuat form lamaran. **L3:** menetapkan gaji.
- Jangan mengarang gaji, tunjangan, fasilitas, jenjang karier, alamat, link, atau email.
- Jangan menjanjikan "langsung diterima", "pasti kerja", atau kepastian status karyawan tetap.
- Jangan memakai kata dari {{larangan_brand}}. Jangan memakai WhatsApp sebagai saluran melamar yang dicantumkan bot; jika pemilik ingin memakai nomor pribadinya, pemilik sendiri yang menambahkannya.
- Kesalahan umum: kriteria terlalu banyak sehingga tidak ada pelamar lolos; kriteria yang tidak bisa diukur ("jujur", "loyal") dijadikan wajib → pindahkan ke pertanyaan wawancara.

## Verification
- Semua kriteria wajib bisa dicek dari berkas/wawancara dan terkait pekerjaan.
- Tidak ada kriteria terlarang di draft; usia/jenis kelamin hanya ada bila dikonfirmasi pemilik.
- Tidak ada angka/link/email yang tidak bersumber dari pemilik atau KB.
- Label DRAFT dan kartu keputusan ada; belum ada yang dipublikasikan.
