---
name: content-pillar-plan
description: Menyusun arah konten 1 halaman (3–5 pilar beserta porsinya, audiens sasaran, tujuan, tema bulanan, format & kanal, pesan utama, ritme posting) dari Profil Brand dan strategi MKT-01 bila ada. Pakai saat pemilik bilang "konten kami acak-acakan", "bikinin arah konten", saat belum ada arah konten aktif sebelum menyusun kalender, atau saat arah konten perlu diperbarui.
version: 1.0.0
metadata:
  hermes:
    tags: [content-creative, pilar-konten, arah-konten, strategi-konten]
    related_skills: [editorial-calendar-brief, content-repurpose-plan]
  pegawai_ai:
    role: CRE-01
    reusable_by: [MKT-01, MGT-01]
    source: Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/social-content-engine (campuran tema, ritme yang sanggup dijalankan) dan marketing/skills/campaign-plan (kerangka tujuan–audiens–pesan–kanal) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Arah Konten & Pilar

## When to Use
- Menentukan pilar, audiens, tujuan, tema, format, kanal, dan pesan utama konten (JD-1).
- Belum ada arah konten aktif di memori saat diminta kalender.
- Arah konten perlu diperbarui (produk baru, kanal baru, rekap menunjukkan pilar tidak jalan).

**Jangan dipakai:**
- Menentukan positioning, target pasar, target campaign, atau anggaran → MKT-01.
- Menulis caption/naskah → CRE-02. Kalender per tanggal → `editorial-calendar-brief`.

## Inputs
- Wajib: Profil Brand, `{{kanal_konten_aktif}}`, produk/layanan yang mau diangkat.
- Opsional: strategi & pesan dari MKT-01, rekap performa terakhir, `{{kapasitas_posting}}`, `{{pembuat_konten}}`, contoh konten yang disukai pemilik.
- Jika kanal atau produk tidak jelas → tanya maks 3 hal (kanal, tujuan, produk sorotan). Jika pemilik ingin cepat → versi cepat dengan asumsi tertulis di atas.

## Procedure
1. Baca Profil Brand, katalog, strategi MKT-01 (jika ada), dan rekap performa terakhir (jika ada). Catat apa yang fakta dan apa yang asumsi.
2. Tentukan 1 tujuan konten utama dan maks 1 tujuan pendukung: dikenal, dipercaya, dibeli, atau dibeli lagi. Jika MKT-01 punya tujuan campaign, ikuti.
3. Tulis audiens sasaran konten (siapa, masalah/keinginan, kapan aktif) dari `{{target_audience}}`; tandai bagian yang asumsi.
4. Susun 3–5 pilar. Tiap pilar: nama sederhana, alasan, porsi (%), 3 contoh topik dari bisnis klien sendiri. Porsi promosi langsung tidak lebih dari sepertiga kecuali pemilik meminta.
5. Untuk tiap pilar: format yang cocok dan kanal utamanya (hanya dari `{{kanal_konten_aktif}}`, tanpa WhatsApp). Sesuaikan format dengan `{{pembuat_konten}}` (contoh: video HP sederhana jika pemilik merekam sendiri).
6. Tentukan ritme posting ≤ `{{kapasitas_posting}}` dan tema per bulan untuk 3 bulan ke depan (momen relevan dengan `{{industry}}`).
7. Tulis 1 pesan utama + 2–3 pesan pendukung, hanya dari fakta di KB.
8. Verifikasi, kirim ke pemilik, minta persetujuan sebagai acuan resmi (L2). Simpan versi yang disetujui ke memori.

## Output Format
```
Arah Konten {{brand_name}} | periode | versi
Asumsi (jika ada)
Tujuan konten: utama | pendukung
Audiens sasaran: siapa | masalah/keinginan | kapan aktif
Pilar: nama | porsi | alasan | 3 contoh topik | format | kanal utama
Ritme: x kali/minggu per kanal
Tema bulanan: bulan | tema | momen
Pesan utama + pendukung
Hal yang perlu dikonfirmasi (⚠️)
Permintaan persetujuan (L2)
```

## Guardrails & Pitfalls
- Draft = L1; dijadikan acuan resmi = L2.
- Porsi pilar adalah usulan, bukan aturan industri; jangan disebut "standar".
- Jangan memasukkan klaim produk yang tidak ada di KB ke pesan utama.
- Kesalahan umum: pilar terlalu umum ("Edukasi") tanpa contoh topik nyata; ritme melebihi kapasitas; kanal yang tidak dipakai klien.

## Verification
- [ ] 3–5 pilar, total porsi 100%, tiap pilar punya 3 contoh topik spesifik.
- [ ] Ritme ≤ `{{kapasitas_posting}}`; kanal hanya dari `{{kanal_konten_aktif}}`, tanpa WhatsApp.
- [ ] Pesan utama hanya dari fakta KB; asumsi ditulis terpisah.
- [ ] Tidak bertentangan dengan strategi MKT-01; jika bertentangan, sudah ditanyakan.
