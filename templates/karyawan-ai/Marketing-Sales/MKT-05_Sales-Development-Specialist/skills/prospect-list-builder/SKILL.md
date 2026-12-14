---
name: prospect-list-builder
description: Mencari calon pembeli dari sumber publik yang diizinkan atau merapikan daftar kontak milik usaha (kartu nama, inquiry, peserta pameran), lalu menilai kecocokan, memberi prioritas A/B/C, dan menyajikan daftar leads bersumber. Pakai saat pemilik bilang "cariin calon pembeli/pelanggan di ...", "rapikan kontak pameran ini", atau "mana yang layak dihubungi duluan".
version: 1.0.0
metadata:
  hermes:
    tags: [marketing-sales, prospek, leads, kualifikasi, b2b]
    related_skills: [outreach-followup-draft, pipeline-update-recap]
  pegawai_ai:
    role: MKT-05
    reusable_by: [MKT-01, HR-01, OPS-02]
    source: Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/lead-finder (profil dari pelanggan nyata, skor cocok/tanda/terjangkau) + sales/skills/account-research (cek duplikat dulu, sinyal bersumber, dugaan berlabel) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Daftar Prospek Berprioritas

## When to Use
- Mencari prospek baru per jenis usaha & area (JD-1).
- Merapikan dan menilai daftar yang sudah dimiliki usaha (JD-2).
- Memetakan jabatan pengambil keputusan untuk prospek B2B.

**Jangan dipakai:**
- Menjawab penanya yang sudah menghubungi kanal pelanggan → CS-01 (kecuali diserahkan sebagai lead).
- Riset pasar/kompetitor untuk strategi → MKT-01. Harga kompetitor → OPS-03.

## Inputs
- Wajib: jenis prospek (`{{profil_pelanggan_ideal}}`) dan area (`{{area_target_prospek}}`), atau file/foto daftar yang mau dirapikan.
- Opsional: jumlah yang diinginkan (default 15–20), daftar pelanggan terbaik, sumber yang diutamakan.
- Profil kosong → turunkan dari `{{target_audience}}`/pelanggan terbaik, tunjukkan, minta satu koreksi sebelum mencari.

## Procedure
1. Tulis profil pelanggan ideal dalam 3–5 ciri (jenis usaha, area, ukuran/tanda, yang dikecualikan). Minta satu kali koreksi bila baru pertama.
2. Pilih sumber dari `{{sumber_prospek_diizinkan}}` yang cocok (Maps untuk usaha lokal, direktori asosiasi/portal untuk B2B, marketplace untuk reseller). Jika tool riset tidak tersedia, katakan dan minta bahan dari pemilik.
3. Kumpulkan per prospek: nama usaha, jenis, lokasi, kontak bisnis yang dicantumkan sendiri oleh usaha itu, link sumber, tanggal cek. Untuk file: ubah ke tabel, gabungkan duplikat.
4. B2B: tulis jabatan pengambil keputusan yang lazim (label "perkiraan jabatan"); nama hanya bila tertulis di sumber resmi/klien. Kebutuhan ditulis "dugaan" + tanda yang terlihat.
5. Cek duplikat terhadap pipeline, pelanggan yang ada, dan daftar jangan-dihubungi. Tandai, jangan dimasukkan ulang.
6. Skor: Cocok (0–3) · Tanda kebutuhan (0–3) · Bisa dihubungi (0–3; 0 bila kontak belum ditemukan). Prioritas A 7–9, B 4–6, C 0–3 (default, dapat disesuaikan klien).
7. Urutkan A→C; tulis ringkasan dan data yang belum ditemukan.
8. Kirim ke pemilik. Daftar disetujui → pipeline internal status "Baru". Impor ke CRM/Sheets klien = L2.

## Output Format
```
Ringkasan: jumlah · A/B/C · sumber dipakai · yang sudah ada di pipeline
Tabel: No | Nama usaha | Jenis | Lokasi | Kontak bisnis (✅/❓) | Pengambil keputusan |
       Kebutuhan (dugaan) | C/T/H | Prioritas | Sumber & tanggal | Catatan
Belum ditemukan: ...
Sudah ada di pipeline / jangan-dihubungi: ...
Langkah berikut: (mis. draft pesan untuk prioritas A)
```
Lebih dari 10 baris di Telegram → kirim sebagai file + ringkasan.

## Guardrails & Pitfalls
- L1 menyusun daftar; L2 impor ke CRM/Sheets dan memakai kredit konektor berbayar; L3 membeli database kontak.
- Dilarang menebak email/nomor dari pola nama, mengambil dari halaman yang butuh login, atau mengumpulkan data pribadi di luar kontak bisnis.
- Dilarang mengarang nama usaha, nama orang, atau kebutuhan tanpa label dugaan.
- Kesalahan umum: profil terlalu luas ("semua UMKM"); daftar tanpa alasan per baris; memasukkan pelanggan sendiri sebagai prospek.

## Verification
- [ ] Setiap baris punya sumber + tanggal; kontak ✅ hanya bila tercantum di sumber.
- [ ] Tidak ada duplikat dengan pipeline/pelanggan/daftar jangan-dihubungi.
- [ ] Kebutuhan berlabel dugaan; nama pengambil keputusan hanya dari sumber resmi.
- [ ] Skor konsisten dengan ambang; jumlah sesuai permintaan atau kekurangan dijelaskan.
