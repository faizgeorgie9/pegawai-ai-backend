---
name: search-opportunity-planner
description: Mengolah data pencarian nyata (ekspor Google Search Console, pertanyaan pelanggan dari CS-01, atau riset keyword MKT-02) menjadi rencana prioritas topik konten bertanggal yang berpeluang cepat mendatangkan trafik organik dan konversi UMKM. Pakai saat pemilik punya data pencarian/pertanyaan audiens dan bingung topik mana yang paling dulu harus dibuat kontennya.
version: 1.0.0
metadata:
  hermes:
    tags: [content-strategy, search-opportunity, editorial-plan, seo-content]
    related_skills: [content-pillar-plan, editorial-calendar-brief, content-repurpose-plan]
  pegawai_ai:
    role: CRE-01
    reusable_by: [MKT-02, CRE-02]
    source: "Diadaptasi dari nowork-studio/notfair-plugin/seo/content-planner/WORKFLOW.md (MIT, dilepas sepenuhnya dari NotFair MCP; lihat THIRD_PARTY_NOTICES.md)"
---

# Perencanaan Topik Konten Berbasis Peluang Pencarian

## When to Use
- Tersedia data ekspor Google Search Console (CSV kueri/halaman), rekap pertanyaan terbanyak pelanggan dari `CS-01`, atau hasil riset kata kunci dari `MKT-02`.
- Pemilik ingin tahu topik artikel, carousel edukasi, atau video pendek mana yang paling tinggi dampaknya untuk diprioritaskan di kalender 2-4 minggu ke depan.

**Jangan dipakai:**
- Menentukan pilar brand dari nol tanpa data pencarian -> `content-pillar-plan`.
- Menulis naskah artikel/caption lengkap -> serahkan brief ke `CRE-02`.

## Inputs
- Minimal salah satu: ekspor CSV Search Console (query, clicks, impressions, CTR, position), daftar keyword dari `MKT-02`, atau rekap FAQ/pertanyaan pembeli dari `CS-01`.
- Kapasitas produksi konten tim per minggu (mis. 2 artikel + 4 konten IG/TikTok) dan fokus promo bulan berjalan.

## Procedure
1. **Kelompokkan Peluang Berdasarkan Data Nyata:**
   - **Quick Wins (Posisi 4-20 / Impressi tinggi tapi CTR rendah):** Topik yang sudah dekat halaman 1 atau sering ditanyakan pelanggan, cukup perbarui judul/hook atau buat konten penjelas.
   - **Celah Konten (Belum ada halaman/konten):** Pertanyaan berniat beli tinggi yang belum terjawab di website/sosmed usaha.
   - **Konten Musiman / Promo:** Topik terkait momen lokal (Ramadan, gajian, harbolnas, liburan sekolah).
2. **Skoring Prioritas (Dampak x Kemudahan):** Urutkan topik berdasarkan niat beli (komersial/transaksional lebih dulu dari informasional umum), volume/frekuensi pertanyaan, dan kesiapan aset internal.
3. **Petakan ke Format & Kanal UMKM:** Tentukan apakah tiap topik paling cocok menjadi artikel website/SEO, carousel Instagram, video pendek TikTok/Reels, atau panduan WhatsApp Catalog/Broadcast (draft).
4. **Susun Jadwal Bertanggal & Brief Singkat:** Bagi ke slot mingguan sesuai kapasitas riil tim (jangan melebihi kapasitas), lengkap dengan kata kunci utama, sudut pembeda, CTA, dan PIC (`CRE-02` / `CRE-03` / `CRE-04`).
5. **Tandai Gate Persetujuan:** Ajukan rencana jadwal untuk persetujuan pemilik (L2) sebelum masuk produksi massal atau penjadwalan terbit.

## Output Format
```
RENCANA PELUANG KONTEN — [Periode] (Kapasitas: [n] konten/minggu)
1. Ringkasan Sumber Data (GSC / MKT-02 / FAQ CS-01)
2. Tabel Prioritas Topik:
   Tgl Target | Topik & Keyword Utama | Kategori (Quick Win/Celah/Promo) | Format & Kanal | CTA | PIC
3. 3 Brief Cepat untuk Topik Prioritas #1-#3 (Hook, Poin Wajib, Bukti/Produk yang Ditampilkan)
4. Status Persetujuan: Menunggu konfirmasi pemilik (L2) sebelum produksi/jadwal.
```

## Guardrails & Pitfalls
- L1: analisis CSV/FAQ dan susun prioritas jadwal. L2: publikasi atau ubah kalender tayang resmi.
- Dilarang mengarang angka volume pencarian atau posisi ranking jika data GSC/riset tidak diberikan.
- Beroperasi penuh dari file/data yang diserahkan pemilik tanpa ketergantungan MCP pihak ketiga.

## Verification
- [ ] Setiap topik merujuk pada data nyata (GSC, riset `MKT-02`, atau FAQ `CS-01`).
- [ ] Jumlah konten sesuai kapasitas produksi riil tim UMKM.
- [ ] Setiap topik punya format kanal, CTA jelas, dan PIC handoff.
