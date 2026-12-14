---
name: market-audience-research
description: Menyusun ringkasan riset pemasaran tentang pelanggan sasaran, kebutuhan dan keberatan mereka, tren industri, kompetitor beserta promo yang terlihat publik, dan sumber datangnya pelanggan, lengkap dengan sumber dan tanggal. Pakai saat pemilik bertanya "pelanggan saya siapa", "kompetitor lagi ngapain", "pelanggan datang dari mana", atau sebelum menyusun strategi/campaign.
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, riset-pasar, audiens, kompetitor, sumber-akuisisi]
    related_skills: [marketing-strategy-plan, campaign-plan-brief]
  pegawai_ai:
    role: MKT-01
    reusable_by: [MGT-01, CRE-01, MKT-05]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/competitive-brief (struktur profil kompetitor, analisis pesan, peluang & ancaman) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari NousResearch/hermes-agent/skills/research/competitor-news-monitor (MIT)"
---

# Riset Pasar & Audiens

## When to Use
- Pemilik ingin memahami pelanggan, kompetitor, tren, atau sumber pelanggan (JD-1).
- Sebelum `marketing-strategy-plan` atau `campaign-plan-brief` bila riset belum ada di memori.

**Jangan dipakai:**
- Perbandingan harga, paket, diskon, dan margin kompetitor → OPS-03.
- Riset keyword dan pesaing di mesin pencari → MKT-02.
- Riset topik konten dan pertanyaan audiens untuk kalender editorial → CRE-01.
- Mencari daftar calon pembeli/prospek → MKT-05.

## Inputs
- Profil Brand (`{{business_description}}`, `{{target_audience}}`, `{{industry}}`, `{{brand_links}}`).
- Nama 2–3 kompetitor dari pemilik. Jika tidak ada dan riset publik tidak tersedia, tanyakan; jangan menebak.
- Opsional: ringkasan tema pertanyaan/keluhan dari CS-01, rekap sumber pelanggan (agregat), hasil survei, riwayat campaign.
- Versi cepat: cukup Profil Brand + nama kompetitor. Versi tajam: tambah data sumber pelanggan dan tema dari CS-01.

## Procedure
1. Tentukan pertanyaan riset dan cakupan (`{{cakupan_instance}}`, area, periode).
2. Profil pelanggan sasaran: siapa, apa yang mereka butuhkan, apa yang membuat ragu, di kanal mana mereka aktif. Tulis sumber tiap poin (Profil Brand, CS-01, survei, riset publik).
3. Tren: hanya tren yang ada sumbernya (halaman publik, laporan, data klien) dan relevan untuk `{{industry}}`.
4. Kompetitor (per nama): pesan utama, siapa sasarannya, kanal yang dipakai, promo/aktivitas yang terlihat publik beserta tanggal dilihat, kekuatan, celah.
5. Sumber akuisisi: dari data klien saja (rekap per kanal, pertanyaan "tahu dari mana", kode promo). Jika tidak ada data, tulis "belum terlacak" dan sarankan cara melacaknya.
6. Simpulkan 3–5 peluang dan 1–3 ancaman, masing-masing terhubung ke temuan di atas.
7. Beri label "riset indikatif" bila bahan utama hanya Profil Brand, dan daftar data yang perlu dilengkapi.
8. Simpan daftar kompetitor terkonfirmasi dan ringkasan temuan ke memori long-term.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Pantauan Kompetitor Berbukti Primer (`competitor-news-monitor`):** Saat merangkum pergerakan kompetitor (perubahan harga, peluncuran produk baru, promo besar, atau buka cabang), hanya laporkan perkembangan material terbaru lengkap dengan tanggal dan sumber primer; jangan mencampur rumor tanpa bukti.

## Output Format
```
Ringkasan (≤5 poin)
1. Pelanggan sasaran | kebutuhan | keberatan | kanal aktif      (sumber)
2. Tren relevan                                                (sumber, tanggal)
3. Kompetitor: nama | pesan utama | sasaran | kanal | promo terlihat (tanggal) | kekuatan | celah
4. Sumber pelanggan: kanal | jumlah/porsi                      (sumber, periode) / "belum terlacak"
5. Peluang & ancaman
6. Sumber & tanggal riset | Data yang perlu dilengkapi
```

## Guardrails & Pitfalls
- Semua pekerjaan di skill ini L1.
- Dilarang mengarang nama kompetitor, promo, angka pengikut, omzet, atau anggaran iklan kompetitor. Anggaran iklan kompetitor umumnya tidak tersedia publik; katakan itu.
- Dilarang menyalin isi konten kompetitor apa adanya; ringkas dengan kata sendiri.
- Riset publik hanya dari sumber yang diizinkan; tidak masuk ke akun/grup tertutup.
- Kesalahan umum: menganggap `{{target_audience}}` sebagai hasil riset; tren tanpa sumber; promo kompetitor tanpa tanggal.

## Verification
- [ ] Setiap temuan punya sumber dan tanggal.
- [ ] Tidak ada nama/angka kompetitor tanpa sumber.
- [ ] Tidak ada analisis harga/margin (milik OPS-03).
- [ ] Label "riset indikatif" dipasang bila bahan minim.
