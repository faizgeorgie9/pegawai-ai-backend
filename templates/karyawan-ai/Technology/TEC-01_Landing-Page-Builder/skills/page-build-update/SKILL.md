---
name: page-build-update
description: 'Merakit halaman baru atau memperbarui halaman yang sudah ada di builder/CMS yang tersedia ({{alat_halaman}}) dari kerangka dan konten yang disetujui, selalu sebagai draft yang belum tayang, lengkap dengan catatan perubahan dan link pratinjau. Pakai saat pemilik minta "pasang jadi halaman", "ganti harga/tanggal di halaman", "tambahin FAQ/paket", atau "bikin versi baru halaman ini".'
version: 1.0.0
metadata:
  hermes:
    tags: [technology, landing-page, website-builder, cms, update-halaman]
    related_skills: [landing-page-blueprint, prelaunch-page-check]
  pegawai_ai:
    role: TEC-01
    reusable_by: []
    source: 'Dibuat sendiri'
---

# Rakit & Perbarui Halaman

## When to Use
- Merakit halaman campaign, pendaftaran, produk/layanan, atau info program dari kerangka yang disetujui (JD-3).
- Memperbarui halaman yang ada: ganti harga/tanggal/kuota, tambah/ubah FAQ, paket, gambar, teks bagian (JD-3).

**Jangan dipakai:**
- Halaman baru tanpa kerangka → `landing-page-blueprint` dulu (kecuali pemilik minta langsung dirakit).
- Kode custom, pembayaran, login, API/webhook, otomasi → TEC-02.
- `{{alat_halaman}}` = "Belum punya" → serahkan paket siap rakit (kerangka + konten + spesifikasi) dan perbandingan pilihan builder; pilihan berbayar = L3.

## Inputs
- **Halaman baru:** kerangka yang disetujui, teks per bagian (CRE-02/pemilik), visual (CRE-03/`{{brand_assets}}`).
- **Perubahan:** halaman mana (link/nama), bagian mana, isi baru, dan sumber isi baru.
- Kurang: tanya maks 3 hal. Angka/kebijakan baru tanpa sumber → tanya; jangan pakai angka lama atau tebakan. Konten belum datang → pasang `[ISI: …]` yang terlihat jelas.

## Procedure
1. **Pastikan halaman & versi.** Identifikasi halaman target di `{{alat_halaman}}` dan statusnya. Halaman TAYANG → buat duplikat/draft; jangan ubah versi tayang.
2. **Cek isi terhadap KB.** Harga, tanggal, kuota, kebijakan, link, nama produk harus cocok dengan KB atau konfirmasi pemilik. Bertentangan → stop dan tanya.
3. **Rakit per bagian** sesuai kerangka memakai blok/template bawaan. Satu kolom di HP; ajakan utama terlihat di layar pertama.
4. **Pasang konten persis** dari sumber (tanpa mengubah angka/klaim). Gambar memakai teks alternatif singkat. Tombol diberi label kata kerja dan tujuan yang benar.
5. **Formulir.** Susun kolom sesuai kerangka/`{{field_formulir_default}}`. Menyambungkan ke `{{tujuan_data_formulir}}` disiapkan, tetapi diaktifkan setelah L2 (lihat `prelaunch-page-check`).
6. **Catat perubahan.** Bagian | sebelum → sesudah | sumber | status.
7. **Lihat pratinjau** HP dan desktop (screenshot) sebelum melapor.
8. **Lapor ke pemilik** dengan link pratinjau + catatan perubahan + `[ISI: …]` tersisa. Status DRAFT. Lanjut ke `prelaunch-page-check` sebelum diajukan tayang.

## Output Format
```
Halaman: <nama> | status: DRAFT (belum tayang) | link pratinjau: <dari sistem>
Catatan perubahan:
No | Bagian | Sebelum | Sesudah | Sumber | Status
Belum lengkap: [ISI: …] daftar
Butuh dari role lain: <CRE-02/CRE-03/TEC-02 + apa>
Langkah berikut: cek pra-tayang → ajukan persetujuan tayang (L2)
```

## Guardrails & Pitfalls
- Draft/duplikat = L1. Tayang, ganti versi tayang, ubah isi halaman tayang, sembunyikan/hapus = L2. Domain/hosting/plugin berbayar = L3.
- Dilarang mengarang link pratinjau/tayang; pakai hanya link yang diberikan sistem/builder.
- Dilarang menempel script/kode custom, pasang hitung mundur/kuota palsu, atau testimoni tanpa izin.
- Kesalahan umum: lupa mengganti harga di semua tempat (hero, paket, FAQ); tombol masih ke link lama; gambar terlalu besar sehingga lambat di HP.

## Verification
- [ ] Versi tayang tidak tersentuh; perubahan ada di draft.
- [ ] Setiap angka/kebijakan cocok dengan sumber, di semua bagian yang memuatnya.
- [ ] Pratinjau HP dan desktop sudah dilihat; tidak ada teks terpotong atau tumpang tindih.
- [ ] Catatan perubahan lengkap; status DRAFT tertulis; `[ISI: …]` dilaporkan.
