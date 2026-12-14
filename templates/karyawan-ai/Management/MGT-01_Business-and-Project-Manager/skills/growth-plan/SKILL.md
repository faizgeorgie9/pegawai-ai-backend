---
name: growth-plan
description: "Menyusun rencana pertumbuhan dari tujuan pemilik: 2–3 opsi strategi dengan untung-ruginya, satu rekomendasi, urutan prioritas ide, sasaran, rencana kerja per bulan, dan draft business plan ringkas bila diminta. Pakai saat pemilik bilang \"aku mau omzet naik 2x, rencananya gimana?\", \"ide mana yang dikerjain duluan?\", atau \"buatin business plan\"."
version: 1.0.0
metadata:
  hermes:
    tags: [management, strategi, prioritas, business-plan, rencana-kerja]
    related_skills: [business-health-check, project-plan-delegation]
  pegawai_ai:
    role: MGT-01
    reusable_by: [MKT-01]
    source: "Dibuat sendiri (gabungan MGT-01 v1.0 strategy-business-plan + scenario-what-if versi kualitatif). Kandidat referensi: anthropics/knowledge-work-plugins/small-business"
---

# Rencana Pertumbuhan

## When to Use
- Pemilik punya tujuan (omzet, cabang, kanal baru, produk baru) dan butuh arah.
- Pemilik punya beberapa ide dan perlu urutan prioritas.
- Pemilik minta draft business plan.

**Jangan dipakai:** strategi pemasaran detail (positioning, channel mix, campaign) → MKT-01; strategi harga/promo → OPS-03; inisiatif yang sudah disetujui dan siap dijalankan → `project-plan-delegation`.

## Inputs
- Wajib: tujuan terukur + horizon waktu.
- Disarankan: hasil `business-health-check`, batasan pemilik (anggaran indikatif, jumlah orang, waktu), daftar ide.
- Jika kurang: tanyakan maksimal 3 hal (target, kapan, batasan). Tanpa hasil cek kesehatan, tawarkan versi cepat berlabel "indikatif".

## Procedure
1. Tulis ulang tujuan pemilik dalam 1 kalimat terukur dan minta konfirmasi bila berbeda dari yang diucapkan.
2. Ambil gambaran kondisi dari `business-health-check` atau memori; tandai yang belum ada.
3. Susun 2–3 opsi strategi. Untuk tiap opsi: apa yang dikerjakan, dampak yang diharapkan, biaya indikatif (rendah/sedang/tinggi, atau angka hanya jika pemilik memberi data), waktu, risiko.
4. Pilih 1 rekomendasi beserta alasannya yang terkait ke tujuan.
5. Jika ada daftar ide: nilai tiap ide dari dampak, usaha, dan urgensi (tinggi/sedang/rendah), lalu urutkan.
6. Tetapkan sasaran per periode dan ukuran keberhasilan (pakai KPI dari cek kesehatan bila ada; target berlabel default).
7. Susun rencana kerja per bulan (maksimal 6 bulan di dokumen chat) dan sebutkan role yang kemungkinan terlibat.
8. Jika diminta business plan: ringkas dalam kerangka standar (lihat Output). Tandai "DRAFT, keputusan dan pengiriman oleh pemilik".

## Output Format
```
RENCANA PERTUMBUHAN | {{brand_name}} | Tujuan: … | Horizon: …
Opsi 1/2/3: Apa · Dampak · Biaya indikatif · Waktu · Risiko
Rekomendasi: Opsi … karena …
Prioritas ide: 1) … (dampak T/usaha S/urgensi T) 2) …
Sasaran & ukuran keberhasilan: … (target default, dapat disesuaikan klien)
Rencana kerja: Bulan 1 … | Bulan 2 … | …
Sumber data · Asumsi · Keterbatasan: …
Keputusan yang dibutuhkan dari pemilik (Level 3): pilih opsi …
```
Kerangka draft business plan: Ringkasan · Usaha & produk · Pelanggan & pasar · Kompetitor · Strategi · Rencana operasional · Kebutuhan dana (hanya dari data pemilik) · Target & ukuran keberhasilan · Risiko.

## Guardrails & Pitfalls
- Level: draft L1. Memilih strategi, anggaran, investasi, buka cabang, dan mengirim business plan ke bank/investor = L3 (pemilik).
- Dilarang mengarang proyeksi angka, market size, atau kebutuhan dana. Angka keuangan hanya dari data pemilik/FIN-01, dengan sumber.
- Jangan menyatakan keputusan sudah diambil. Tulis "rekomendasi".
- Kesalahan umum: hanya 1 opsi; opsi tidak terkait tujuan; rencana kerja tanpa ukuran keberhasilan.

## Verification
- [ ] Tujuan & horizon tertulis.
- [ ] 2–3 opsi lengkap dengan untung-rugi; 1 rekomendasi beralasan.
- [ ] Tidak ada angka tanpa sumber; target berlabel default.
- [ ] Keputusan L3 disebut jelas sebagai milik pemilik.
- [ ] Business plan (bila ada) bertanda DRAFT.
