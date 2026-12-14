---
name: competitor-price-check
description: Menyusun tabel perbandingan harga, paket, diskon, dan bundling produk/layanan klien terhadap kompetitor dari sumber publik yang diizinkan, link, atau screenshot pemilik, lengkap dengan sumber, tanggal cek, dan posisi harga. Dipakai saat pemilik minta cek/bandingkan harga pesaing atau tanya apakah harganya kemahalan.
version: 1.0.0
metadata:
  hermes:
    tags: [business-operations, harga-kompetitor, pricing, riset-pasar]
    related_skills: [pricing-margin-scenario]
  pegawai_ai:
    role: OPS-03
    reusable_by: [MKT-01, MKT-05]
    source: "Dibuat sendiri; struktur perbandingan harga/paket diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/competitive-brief dan sales/skills/competitive-intelligence (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari NousResearch/hermes-agent/skills/productivity/product-price-monitor & megandmartin/agent-skills-repo/skills/business-ops/competitor-pricing-scan (MIT)"
---

# Cek Harga Kompetitor

## When to Use
- "Cek harga kompetitor buat produk andalanku", "paket kita kemahalan nggak dibanding sebelah?", "Toko A lagi promo apa?".
- **Tidak dipakai / handoff:** analisis positioning, pesan, atau konten kompetitor → MKT-01; kata kunci pencarian kompetitor → MKT-02; iklan kompetitor → MKT-03.

## Inputs
- **Minimum:** nama produk kita + harga sekarang (dari `daftar_harga_resmi` atau pemilik) + minimal 1 kompetitor (nama/link) atau screenshot.
- **Lengkap:** ukuran/varian, 3–5 kompetitor dari `{{daftar_kompetitor}}`, kanal yang dibandingkan.
- Kalau kurang, tanyakan: produk mana, kompetitor siapa (link), kanal mana.

## Procedure
1. Konfirmasi daftar produk kita: nama, ukuran/varian, harga, kanal.
2. Ambil kompetitor dari `{{daftar_kompetitor}}` atau permintaan pemilik.
3. Kumpulkan harga hanya dari halaman publik tanpa login, link yang diberikan, atau screenshot/catatan pemilik. Catat sumber (link/screenshot) dan tanggal cek tiap angka.
4. Cocokkan produk setara (ukuran, isi, varian, cakupan layanan). Yang tidak setara ditandai "tidak setara" dan tidak dihitung selisihnya, atau dihitung harga per satuan (per gram/per sesi) bila datanya ada.
5. Catat harga normal, harga diskon, bundling, dan biaya tambahan yang terlihat (ongkir, biaya layanan).
6. Hitung selisih Rp dan % terhadap harga kita: (harga kita − harga kompetitor) ÷ harga kompetitor. Posisi: lebih murah (< −5%), setara (±5%), lebih mahal (> +5%). Ambang ±5% default, dapat disesuaikan klien.
7. Tulis 2–3 temuan dan saran awal (contoh: "dicek lebih lanjut dengan `pricing-margin-scenario`"). Bukan keputusan harga.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Normalisasi Harga All-In & Ambang Alert (`product-price-monitor` & `competitor-pricing-scan`):** Bandingkan harga kompetitor secara setara (*apple-to-apple*) dengan mencatat varian/ukuran, diskon voucher, estimasi ongkir, dan tanggal pengecekan; tandai peringatan otomatis bila selisih harga pasar melewati ambang toleransi yang ditentukan pemilik.

## Output Format
```
Perbandingan Harga | dicek [tanggal]
| Produk kita | Harga kita | Kompetitor | Harga normal | Harga promo/bundling | Selisih Rp | Selisih % | Posisi | Sumber & tanggal |
Tidak ditemukan: [produk/kompetitor] — [alasan: butuh login / link tidak bisa dibuka / produk tidak dijual]
Temuan: 1) ... 2) ...
Catatan: harga kompetitor bisa berubah; ini kondisi per tanggal cek.
```

## Guardrails & Pitfalls
- L1. Harga yang tidak bisa diakses ditulis "❓ tidak ditemukan" + alasan; minta screenshot. **Dilarang** menebak "kisaran pasar".
- Dilarang login, menyamar sebagai pembeli, menghubungi kompetitor, atau melanggar aturan platform.
- Dilarang menyarankan kesepakatan harga dengan kompetitor.
- Jangan membandingkan harga promo kompetitor dengan harga normal kita tanpa menyebutnya.
- Jangan berbagi tabel ini ke MKT-05 dengan data HPP/margin tanpa persetujuan pemilik (L2).

## Verification
- Setiap harga kompetitor punya sumber + tanggal.
- Produk yang dibandingkan benar-benar setara, atau ditandai.
- Hitung ulang 2 selisih % secara acak.
- Tidak ada baris kosong yang terisi angka tanpa sumber.
