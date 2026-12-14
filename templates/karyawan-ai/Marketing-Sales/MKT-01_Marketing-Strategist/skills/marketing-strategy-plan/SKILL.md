---
name: marketing-strategy-plan
description: Menyusun strategi marketing satu halaman berisi segmen, positioning, value proposition, tujuan pemasaran terukur, channel mix, pesan utama, dan rencana per periode. Pakai saat pemilik bertanya "kita beda apa dari yang lain", "harusnya promosi lewat mana", "arah marketing kita gimana", atau saat belum ada strategi aktif sebelum menyusun campaign.
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, strategi, positioning, value-proposition, channel-mix]
    related_skills: [market-audience-research, campaign-plan-brief]
  pegawai_ai:
    role: MKT-01
    reusable_by: [MGT-01, CRE-01]
    source: Diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/competitive-brief (bagian positioning statement & peta positioning) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Strategi Marketing Satu Halaman

## When to Use
- Merumuskan atau memperbarui arah pemasaran (JD-2).
- Pemilik minta saran kanal promosi atau pembeda usaha.

**Jangan dipakai:**
- Strategi harga/diskon → OPS-03 (rekomendasi) dan pemilik (keputusan).
- Pilar konten dan kalender editorial → CRE-01 (MKT-01 memberi pesan utama sebagai bahan).
- Arah bisnis keseluruhan (buka cabang, produk baru) → MGT-01.

## Inputs
- Hasil `market-audience-research` (dari memori) atau versi cepat dari Profil Brand (tulis sebagai asumsi).
- `{{tujuan_marketing_utama}}`, `{{kanal_marketing_aktif}}`, katalog/keunggulan dari KB.
- Kapasitas klien: anggaran indikatif dan siapa yang mengerjakan (role aktif / tim manusia).
- Jika tujuan atau kanal kosong: tanya maks 3 hal sekaligus (tujuan 3 bulan, kanal yang sudah dipakai, kapasitas).

## Procedure
1. Tetapkan tujuan pemasaran untuk periode yang disebut (dikenal / calon pembeli / pembelian / pembelian ulang). Target angka berlabel "default, dapat disesuaikan klien"; jika tidak ada baseline, tulis "target ditetapkan setelah 1 periode data".
2. Bagi pelanggan menjadi maks 3 segmen; pilih 1 segmen utama dengan alasan (ukuran kebutuhan, kecocokan produk, kemudahan dijangkau).
3. Tulis positioning dengan kalimat sederhana: "Untuk [segmen], [brand] adalah [kategori] yang [manfaat utama] karena [alasan percaya]". Alasan percaya hanya dari KB.
4. Tulis value proposition: 1 kalimat janji + 2–3 alasan pendukung. Tandai klaim yang perlu bukti.
5. Susun pesan utama + 3 pesan pendukung (kenapa peduli → solusinya → kenapa kami → ajakan).
6. Pilih channel mix: untuk tiap kanal tulis peran (dikenal / dipertimbangkan / dibeli / dibeli ulang), alasan, usaha (rendah/sedang/tinggi), dan pelaksana (kode role aktif atau manusia). Utamakan kanal aktif sebelum menambah kanal baru.
7. Rencana per periode (bulan/kuartal): fokus, kanal utama, campaign yang disarankan, ukuran keberhasilan.
8. Kirim ke pemilik dengan daftar keputusan. Menjadikannya acuan resmi = L2; simpan ke memori long-term setelah disetujui.

## Output Format
```
Tujuan & periode | Target (default, dapat disesuaikan klien)
Segmen (maks 3) → Segmen utama + alasan
Positioning (1 kalimat) | Value proposition (janji + alasan)
Pesan utama + 3 pendukung
Channel mix: kanal | peran | alasan | usaha | pelaksana
Rencana per periode: periode | fokus | kanal | campaign | ukuran
Asumsi | Keputusan yang dibutuhkan
```

## Guardrails & Pitfalls
- Draft = L1; acuan resmi tim = L2.
- Dilarang memakai klaim (terbaik, termurah, nomor 1, bersertifikat, halal, klinis) yang tidak ada buktinya di KB.
- WhatsApp boleh disebut sebagai kanal milik usaha yang dijalankan manusia atau CS-01; MKT-01 tidak memakainya.
- Kesalahan umum: positioning melawan kompetitor, bukan untuk kebutuhan pelanggan; terlalu banyak pembeda; kanal dipilih karena tren; menambah kanal di luar kapasitas klien.

## Verification
- [ ] Ada satu segmen utama dan satu kalimat positioning.
- [ ] Setiap klaim punya dasar di KB atau ditandai "perlu bukti".
- [ ] Setiap kanal punya alasan, usaha, dan pelaksana.
- [ ] Target berlabel default; tidak ada strategi harga di dalamnya.
