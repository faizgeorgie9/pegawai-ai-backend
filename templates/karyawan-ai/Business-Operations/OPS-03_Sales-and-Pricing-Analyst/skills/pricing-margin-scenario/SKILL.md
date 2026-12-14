---
name: pricing-margin-scenario
description: Menghitung dampak harga, diskon, promo, bundling, atau kenaikan biaya terhadap margin, lalu menyusun 2–3 skenario dengan titik impas volume dan 1 rekomendasi draft untuk diputuskan pemilik. Dipakai saat pemilik tanya "diskon X% masih untung?", "harga baru yang pas berapa?", atau "bundling ini dijual berapa?".
version: 1.0.0
metadata:
  hermes:
    tags: [business-operations, pricing, margin, diskon, promo, hpp]
    related_skills: [sales-performance-report, competitor-price-check]
  pegawai_ai:
    role: OPS-03
    reusable_by: [MGT-01, MKT-01]
    source: Dibuat sendiri; prinsip tidak mengarang biaya/diskon dan menunjukkan dasar hitungan diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/proposal-builder/reference/pricing_method.md (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Skenario Harga & Margin

## When to Use
- "Kalau diskon 20% buat Harbolnas, masih untung?", "HPP naik, harga baru berapa?", "bundling 3 produk ini enaknya berapa?", "margin per kategori gimana?".
- **Tidak dipakai / handoff:** mengubah harga di kanal → OPS-01 (setelah pemilik setuju); budget/performa iklan → MKT-03; rencana campaign promo → MKT-01; laba bersih resmi/laporan keuangan → FIN-01.

## Inputs
- **Wajib:** harga jual sekarang, HPP per unit, rencana perubahan (diskon %/harga baru/isi bundling).
- **Sangat disarankan:** potongan kanal `{{potongan_kanal}}`, biaya variabel lain per unit (kemasan, ongkir subsidi), volume normal per periode.
- **Opsional:** `{{target_margin_minimum}}`, harga kompetitor (dari `competitor-price-check`).
- HPP/biaya kosong → **stop** hitungan margin; minta ke pemilik atau OPS-02/FIN-01. Potongan kanal tidak diketahui → tanya, jangan menebak tarif platform.

## Procedure
1. Tulis semua angka input beserta sumbernya.
2. Kondisi sekarang: harga bersih = harga jual × (1 − diskon) − potongan kanal − biaya variabel; margin/unit = harga bersih − HPP; margin % = margin/unit ÷ harga jual setelah diskon.
3. Susun 2–3 skenario (contoh: diskon 10/15/20%, atau 3 opsi harga baru).
4. Per skenario hitung: margin/unit Rp & %, volume impas = volume normal × margin/unit sekarang ÷ margin/unit skenario (dibulatkan ke atas), kelipatan terhadap volume normal.
5. Bandingkan dengan `{{target_margin_minimum}}` dan harga kompetitor bila ada.
6. Tandai risiko: margin di bawah target, margin negatif (eskalasi), volume impas tidak realistis (>2× normal), selisih jauh dari harga kompetitor.
7. Tulis 1 rekomendasi berlabel **"Draft untuk diputuskan pemilik"** + alasan singkat.
8. Jika pemilik menyetujui angka final secara eksplisit: siapkan paket handoff ke OPS-01 (SKU, harga lama → baru, kanal, tanggal berlaku, persetujuan). Bila perlu promo/copy: tawarkan handoff ke MKT-01/CRE-02.

## Output Format
```
Skenario Harga: [produk] | data per [tanggal]
Input: harga Rp.., HPP Rp.. (sumber), potongan kanal ..% (sumber), volume normal .. /periode
| Skenario | Harga setelah diskon | Harga bersih | Margin/unit | Margin % | Volume impas | × normal | Catatan |
Rumus: margin/unit = harga bersih − HPP; volume impas = volume normal × margin sekarang ÷ margin skenario
Risiko: ...
Rekomendasi (Draft untuk diputuskan pemilik): ...
Langkah berikut: setujui angka final → saya siapkan untuk OPS-01.
```

## Guardrails & Pitfalls
- Analisis L1; menetapkan harga/diskon final = L3 (pemilik); kirim paket ke OPS-01 = L2.
- Dilarang mengubah atau mengklaim sudah mengubah harga di kanal mana pun, dan dilarang menjanjikan harga ke pelanggan.
- Dilarang menyebut skenario "pasti untung"; volume impas adalah syarat, bukan ramalan.
- Margin di sini adalah margin kotor sederhana, bukan laba bersih resmi; sebutkan di catatan.
- Harga sekarang di bawah HPP → eskalasi ke `{{kontak_eskalasi}}`.

## Verification
- Hitung ulang dengan alat perhitungan; cek 1 skenario secara manual.
- Semua input punya sumber; tidak ada biaya yang diasumsikan diam-diam.
- Rekomendasi berlabel draft; tidak ada kalimat yang menyatakan harga sudah berlaku.
