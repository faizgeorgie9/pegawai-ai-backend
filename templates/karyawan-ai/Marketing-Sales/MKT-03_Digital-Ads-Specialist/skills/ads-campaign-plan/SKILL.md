---
name: ads-campaign-plan
description: 'Menyusun rencana campaign iklan berbayar (objective, struktur campaign → kelompok iklan → iklan, audiens & targeting, penempatan, anggaran harian/bulanan, cara mengukur hasil) dari tujuan dan anggaran pemilik atau brief MKT-01. Pakai saat pemilik bilang "mau pasang iklan, budget sekian" atau "budget iklan enaknya dibagi ke mana".'
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, iklan-berbayar, rencana-campaign, anggaran, targeting]
    related_skills: [ad-launch-prep, ads-optimization-plan]
  pegawai_ai:
    role: MKT-03
    reusable_by: [MKT-01]
    source: 'Dibuat sendiri. Kandidat referensi anthropics/knowledge-work-plugins/marketing/skills/campaign-plan (bagian channel & budget) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)'
---

# Rencana Campaign Iklan

## When to Use
- Pemilik mau mulai/menambah iklan di Meta, Google, TikTok, atau iklan marketplace (JD-1).
- Brief campaign dari MKT-01 sudah disetujui dan bagian iklan berbayar perlu dijabarkan.
- Pemilik minta pembagian anggaran antar platform/campaign.

**Jangan dipakai:**
- Tujuan pemasaran, pesan utama, atau anggaran lintas kanal belum ada dan MKT-01 aktif → minta brief ke MKT-01.
- Iklan sudah disetujui dan tinggal disiapkan untuk tayang → `ad-launch-prep`.
- Iklan sudah berjalan dan pemilik tanya hasil → `ads-performance-check` / `ads-optimization-plan`.

## Inputs
- Wajib: tujuan iklan (dikenal / kunjungan / chat atau leads / penjualan), produk/layanan yang diiklankan, anggaran dari pemilik (angka atau batas atas, maks `{{anggaran_iklan_bulanan}}`), periode.
- Untuk usaha lokal: wilayah layanan.
- Dari Profil Brand: `{{target_audience}}`, `{{business_description}}`, `{{brand_links}}`, `{{jam_operasional}}`; dari variabel: `{{platform_iklan_aktif}}`.
- Opsional: brief MKT-01, riwayat campaign, data performa sebelumnya.
- Kurang: tanya maks 3 hal. Anggaran tidak ada → susun struktur tanpa angka dan tandai; jangan mengusulkan angka sendiri.

## Procedure
1. Konfirmasi tujuan, produk/layanan, periode, anggaran, wilayah. Pakai isi brief MKT-01 bila ada.
2. Pilih objective sesuai tujuan dan cara usaha menerima pelanggan (form, chat, telepon, kunjungan, pembelian online). Jelaskan dengan bahasa awam.
3. Pilih platform dari `{{platform_iklan_aktif}}` dan tempat sasaran berada. Platform baru = sebut masa belajar (min. 7 hari, default).
4. Susun struktur: campaign → kelompok iklan (per audiens atau per produk) → iklan (per variasi). Anggaran kecil = sedikit kelompok agar data tidak tersebar.
5. Tetapkan targeting: lokasi sesuai wilayah layanan, usia/minat dari `{{target_audience}}`, kata kunci untuk iklan pencarian, pengecualian pelanggan lama bila ada. Tetapkan penempatan dan jadwal tayang (iklan chat/telepon mengikuti `{{jam_operasional}}`).
6. Tetapkan hasil yang dihitung dan sumbernya. Pelacakan belum ada → tandai, siapkan permintaan ke TEC-02 atau cara sederhana (kode promo per iklan, pertanyaan "tahu dari mana").
7. Hitung anggaran per campaign: per bulan dan per hari, porsi uji coba 10–20% (default). Total ≤ angka pemilik. Label "usulan, perlu persetujuan pemilik".
8. Kirim ke pemilik: persetujuan rencana (L2) dan keputusan anggaran (L3). Catat keputusan ke memori.

## Output Format
```
Ringkasan (≤5 poin)
Tujuan & hasil yang dihitung (sumber data)
Platform & objective (alasan singkat)
Struktur: Campaign | Kelompok iklan | Audiens/targeting | Penempatan | Jumlah variasi
Anggaran: Campaign | Rp/bulan | Rp/hari | Porsi | Catatan  → Total ≤ anggaran pemilik
Cara mengukur hasil + status pelacakan
Kebutuhan materi & landing page (garis besar, detail di ad-launch-prep)
Asumsi | Persetujuan yang dibutuhkan (L2 rencana, L3 anggaran)
```

## Guardrails & Pitfalls
- Draft = L1; rencana resmi = L2; menetapkan/menambah anggaran = L3 (pemilik).
- Dilarang mengarang benchmark biaya per klik/per hasil, ukuran audiens, atau perkiraan hasil tanpa sumber. Perkiraan hanya bila ada data akun sendiri, berlabel "dugaan".
- Dilarang menargetkan berdasarkan kesehatan, agama, suku, orientasi, atau kondisi keuangan pribadi.
- Kesalahan umum: terlalu banyak kelompok iklan untuk anggaran kecil; lokasi terlalu luas untuk usaha lokal; objective "dikenal" padahal pemilik ingin chat; lupa jam tutup untuk iklan chat.

## Verification
- [ ] Total anggaran ≤ angka pemilik; rupiah per bulan dan per hari; label usulan.
- [ ] Lokasi sesuai wilayah layanan; tidak ada targeting terlarang.
- [ ] Cara mengukur hasil ditulis; pelacakan yang hilang ditandai.
- [ ] Tidak ada angka perkiraan tanpa sumber.
