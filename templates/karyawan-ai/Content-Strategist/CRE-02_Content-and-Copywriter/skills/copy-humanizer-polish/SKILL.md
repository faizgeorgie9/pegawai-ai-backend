---
name: copy-humanizer-polish
description: Memeriksa dan memoles ulang draft tulisan (artikel, caption, landing page, email, atau skrip) agar terdengar natural, luwes, dan manusiawi dalam Bahasa Indonesia, bebas dari frasa klise gaya mesin/terjemahan kaku tanpa mengubah fakta dan klaim asli. Pakai saat pemilik merasa tulisan "terlalu kaku kayak robot", "kebanyakan basa-basi AI", atau butuh polesan akhir sebelum tayang.
version: 1.0.0
metadata:
  hermes:
    tags: [copywriting, humanizer, editing, bahasa-indonesia, brand-voice]
    related_skills: [copy-review-check, informative-content-draft, persuasive-copy-pack]
  pegawai_ai:
    role: CRE-02
    reusable_by: [MKT-04, CRE-01, MGT-02]
    source: "Diadaptasi dari NousResearch/hermes-agent/skills/creative/humanizer (MIT; lihat THIRD_PARTY_NOTICES.md)"
---

# Poles Tulisan agar Natural & Manusiawi (Humanizer ID)

## When to Use
- Draft tulisan terasa kaku, terlalu formal, penuh frasa klise AI (mis. "di era digital saat ini", "tidak hanya X tetapi juga Y", "revolusioner", "menyelami lebih dalam", kalimat berulang dengan ritme seragam).
- Pemilik ingin tulisan terasa seperti ditulis langsung oleh pemilik usaha atau tim lokal Indonesia yang ramah, jelas, dan to the point.

**Jangan dipakai:**
- Menulis materi baru dari nol -> `informative-content-draft` atau `persuasive-copy-pack`.
- Mengubah syarat hukum, angka harga, atau klaim keamanan produk tanpa persetujuan.

## Inputs
- Teks draft yang ingin dipoles.
- Target kanal (Instagram/TikTok, WhatsApp broadcast draft, blog SEO, email B2B, landing page) dan gaya sapaan brand (`{{brand_voice}}`, mis. santai "Kak/Kamu" vs profesional "Anda").

## Procedure
1. **Deteksi Pola Kaku / Klise AI:** Pindai teks untuk menemukan pembuka basa-basi ("Di era modern..."), kata sifat berlebihan tanpa bukti ("revolusioner", "terbaik di kelasnya", "solusi komprehensif"), struktur paralel berulang yang monoton, daftar bullet berlebihan untuk cerita sederhana, dan terjemahan harfiah dari bahasa Inggris.
2. **Kunci Fakta & Klaim (Anti-Distorsi):** Tandai seluruh angka, harga, spesifikasi produk, nama brand, dan batasan klaim (mis. BPOM/halal/garansi) agar tidak berubah arti saat ditulis ulang.
3. **Tulis Ulang dengan Ritme Manusiawi:**
   - Ganti pembuka basa-basi langsung ke inti masalah atau manfaat nyata pembeli.
   - Variasikan panjang kalimat (gabungkan kalimat pendek yang tegas dengan penjelasan mengalir).
   - Gunakan pilihan kata sehari-hari Indonesia yang akrab dengan target audiens UMKM dan cocok dengan kanal.
4. **Sajikan Perbandingan Ringkas:** Tampilkan versi final yang siap pakai plus daftar singkat 3-5 hal utama yang diperbaiki agar pemilik bisa memverifikasi maknanya tetap sama.

## Output Format
```
HASIL POLESAN NATURAL — [Kanal & Gaya Sapaan]
[Teks Final Siap Pakai]

Ringkasan Perbaikan (3-5 poin):
- [Pola kaku/klise yang dihapus -> perbaikan yang dilakukan]
Catatan Fakta: Seluruh angka, harga, dan klaim dipertahankan sesuai draft asli.
```

## Guardrails & Pitfalls
- L1: menyunting dan memoles draft. L2: publikasi akhir ke kanal publik.
- Dilarang menambah testimoni, statistik, atau klaim manfaat baru (terutama klaim medis/kesehatan/BPOM) yang tidak ada di draft sumber.
- Jaga agar tidak memotong kata kunci SEO utama apabila teks berasal dari draft SEO (`informative-content-draft`).

## Verification
- [ ] Frasa klise dan terjemahan kaku telah dibersihkan.
- [ ] Nada bicara sesuai `{{brand_voice}}` dan kanal tujuan.
- [ ] Tidak ada angka, harga, atau klaim faktual yang berubah atau ditambahkan tanpa sumber.
