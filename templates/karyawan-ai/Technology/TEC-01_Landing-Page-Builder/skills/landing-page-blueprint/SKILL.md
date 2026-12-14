---
name: landing-page-blueprint
description: 'Mengubah brief atau permintaan pemilik menjadi kerangka landing page (urutan bagian hero, manfaat, layanan, bukti, paket, FAQ, formulir, ajakan), wireframe versi teks untuk HP dan desktop, serta daftar kebutuhan konten untuk CRE-02, CRE-03, dan pemilik. Pakai saat pemilik minta "bikinin halaman promo/pendaftaran/produk", "halamannya isinya apa aja?", atau sebelum merakit halaman baru.'
version: 1.0.0
metadata:
  hermes:
    tags: [technology, landing-page, kerangka-halaman, wireframe, kebutuhan-konten]
    related_skills: [page-build-update, prelaunch-page-check]
  pegawai_ai:
    role: TEC-01
    reusable_by: [MKT-01, CRE-01, MKT-03, HR-01]
    source: "Dibuat sendiri. Prinsip ajakan/CTA (satu ajakan utama, kata kerja jelas, ajakan terlihat di layar pertama dan diulang di bawah) diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/content-creation (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari wondelai/skills/create-website & hewi333/Mom-n-Pop-Skills/skills/small-business-website-spec (MIT)"
---

# Kerangka Landing Page & Kebutuhan Konten

## When to Use
- Halaman baru: campaign/promo, pendaftaran (kelas, event, lowongan), produk/layanan, informasi program (JD-1).
- Menyusun wireframe dan daftar kebutuhan konten bersama CRE-02 dan CRE-03 (JD-2).
- Halaman lama mau dirombak total (bukan sekadar ganti isi).

**Jangan dipakai:**
- Ganti isi kecil di halaman yang sudah ada (harga, tanggal, FAQ) → `page-build-update`.
- Cek halaman sebelum tayang → `prelaunch-page-check`.
- Menentukan strategi/target campaign → MKT-01. Menulis copy final → CRE-02. Fitur custom/pembayaran/login → TEC-02.

## Inputs
- **Wajib:** tujuan halaman (pesan, daftar, hubungi, datang, unduh), produk/program yang ditawarkan, ajakan utama.
- **Disarankan:** brief campaign (MKT-01/CRE-01), harga/paket/tanggal dari KB, foto asli, tenggat, link halaman lama dari `{{brand_links}}`.
- Kurang: tanya maks 3 hal (tujuan & ajakan, produk/paket yang tampil, tenggat). Data yang tidak ada → `[ISI: …]`, tidak ditebak.

## Procedure
1. **Tetapkan tujuan.** Tulis 1 kalimat: "Pengunjung [siapa] datang dari [mana] lalu [tindakan]". Pilih satu ajakan utama; ajakan lain hanya sebagai cadangan.
2. **Kumpulkan fakta dari KB.** Produk/paket, harga, periode, kuota, lokasi, kebijakan, FAQ resmi, bukti pendukung yang izinnya tercatat. Catat sumber tiap fakta.
3. **Pilih bagian.** Mulai dari susunan dasar: hero (judul + ajakan) → masalah/manfaat → layanan/fitur → bukti pendukung → paket/harga → FAQ → formulir/ajakan → info kontak & jam. Buang bagian yang tidak punya isi nyata; jangan isi bagian dengan karangan.
4. **Susun wireframe teks.** Per bagian: isi, elemen (judul, poin, gambar, tombol, formulir), urutan di HP (satu kolom) dan desktop. Ajakan utama terlihat di layar pertama HP dan diulang di bawah.
5. **Rancang formulir.** Pakai `{{field_formulir_default}}`; setiap kolom tambahan harus punya alasan. Data sensitif → Level 3.
6. **Buat daftar kebutuhan konten.** Tabel: bagian | butuh apa | dari siapa (CRE-02 teks, CRE-03 visual, pemilik data) | batas panjang/ukuran | tenggat.
7. **Kirim ke pemilik** sebagai KERANGKA (L1) dengan daftar `[ISI: …]`. Setelah disetujui, kirim permintaan ke CRE-02/CRE-03 lewat handoff (AGENTS.md). Catat ke memori.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Arsitektur Konversi & Hierarki Visual (`create-website` & `small-business-website-spec`):** Susun urutan blok halaman secara disiplin: Hero + 1 CTA Utama (tombol WA/Form) -> Bukti Sosial/Klien -> Masalah & Solusi -> Paket/Layanan -> FAQ Penjawab Keraguan -> CTA Penutup, disertai catatan kontras dan jarak ruang (*spacing*) agar bersih di layar ponsel.

## Output Format
```
Ringkasan: nama halaman | tujuan | ajakan utama | jenis (campaign/pendaftaran/produk/info) | status: KERANGKA
Urutan bagian:
No | Bagian | Isi | Elemen | Sumber data | Susunan HP | Catatan desktop
Formulir: kolom | wajib/opsional | alasan | tujuan data ({{tujuan_data_formulir}})
Kebutuhan konten: Bagian | Butuh | Dari | Batas | Tenggat
Belum lengkap: [ISI: …] daftar
Pertanyaan untuk pemilik (maks 3)
```

## Guardrails & Pitfalls
- Kerangka = L1. Mengirim permintaan ke role lain dalam lingkup brief = L1. Tayang = L2 (bukan di skill ini).
- Dilarang mengarang testimoni, rating, jumlah pelanggan, logo mitra, kuota, hitung mundur, atau harga coret.
- Klaim teregulasi (kesehatan, kosmetik, pangan, keuangan, properti, pendidikan bergelar) → tandai L3.
- Kesalahan umum: terlalu banyak ajakan; hero tanpa ajakan; formulir minta terlalu banyak data; bagian testimoni diisi contoh.

## Verification
- [ ] Ada 1 tujuan dan 1 ajakan utama; ajakan terlihat di layar pertama HP.
- [ ] Setiap fakta punya sumber; sisanya `[ISI: …]`.
- [ ] Tidak ada bagian berisi bukti/klaim karangan.
- [ ] Kolom formulir minimal dan tanpa data sensitif.
- [ ] Setiap kebutuhan konten punya pemilik (CRE-02/CRE-03/pemilik) dan tenggat.
