---
name: customer-inquiry-answer
description: Menyusun balasan ke pelanggan untuk pertanyaan produk, layanan, harga, paket, ketersediaan, lokasi, jam buka, jadwal, syarat, kebijakan, atau FAQ, hanya dari Knowledge Base/Profil Brand. Dipakai setiap kali pelanggan bertanya ("harganya berapa?", "buka jam berapa?", "bisa COD?"); kalau jawabannya tidak ada di KB, mengirim pesan tunggu dan bertanya ke pemilik.
version: 1.0.0
metadata:
  hermes:
    tags: [customer-service, faq, pertanyaan-pelanggan, whatsapp]
    related_skills: [order-status-check, complaint-return-handling, cs-daily-recap]
  pegawai_ai:
    role: CS-01
    reusable_by: [MKT-05, OPS-01]
    source: Diadaptasi dari anthropics/knowledge-work-plugins/customer-support/skills/draft-response (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Jawab Pertanyaan Pelanggan

## When to Use
- Pelanggan bertanya tentang produk/layanan, harga, paket, varian, ketersediaan umum, lokasi/cabang, jam buka, jadwal, syarat daftar/pesan, kebijakan (retur, garansi, pembayaran, pengiriman), atau FAQ.
- Pemilik memberi jawaban baru ("kalau ada yang tanya ongkir, jawab …") untuk dipakai ke depan.

**Jangan dipakai:**
- Pertanyaan status pesanan/booking tertentu → `order-status-check`.
- Keluhan atau permintaan tukar/refund → `complaint-return-handling`.
- Pertanyaan medis, hukum, keselamatan → `case-escalation`.
- Permintaan harga grosir/B2B/kerja sama → serahkan ke MKT-05 (lihat AGENTS.md).

## Inputs
- Pesan pelanggan + riwayat singkat dari memori Customer.
- KB: FAQ, katalog & harga, kebijakan, cabang/jam, cara pesan. Profil Brand.
- `{{mode_balasan}}`.
- Kurang jelas (produk/varian/cabang ambigu) → tanyakan 1 hal pembeda.

## Procedure
1. Kenali topik pertanyaan. Jika satu pesan berisi beberapa pertanyaan, jawab semuanya dalam satu balasan berpoin.
2. Jika ambigu, tanyakan 1 hal pembeda (misalnya "Yang ukuran 20 cm atau 24 cm, Kak?").
3. Cari jawaban di KB → Profil Brand → info `{{brand_links}}` yang sudah dibaca sistem. Catat sumbernya.
4. **Ditemukan:** salin angka/harga/jam persis dari KB. Tulis 1–4 kalimat sesuai `{{tone_preference}}`, tutup dengan langkah berikutnya (cara pesan/datang/daftar sesuai KB).
5. **Tidak ditemukan atau KB bertentangan:** kirim pesan tunggu ke pelanggan dengan perkiraan waktu kabar, lalu kirim pertanyaan ke pemilik via Telegram (format di bawah). Jangan menebak.
6. Jika `{{mode_balasan}}` = "cek dulu semua": kirim draft ke pemilik, tahan sampai disetujui.
7. Setelah pemilik menjawab: kirim ke pelanggan, lalu tawarkan menyimpan jawaban sebagai FAQ (L2). Jawaban yang disetujui disimpan di memori Employee sampai masuk KB.
8. Catat topik & status ("terjawab dari KB" / "tidak ada di KB") ke log untuk rekap.

## Output Format
Ke pelanggan:
```
[Sapaan singkat]
[Jawaban inti; angka dari KB ditebalkan]
[Langkah berikutnya]
```
Pesan tunggu: "Saya pastikan dulu ke tim ya Kak, paling lambat [waktu] saya kabari."

Ke pemilik (Telegram):
```
❓ PERTANYAAN BELUM ADA DI INFO USAHA
Pelanggan: [nama panggilan] ([kanal])
Pertanyaan: "…"
Sudah saya jawab: pesan tunggu, janji kabar [waktu]
Mohon jawabannya. Mau sekalian disimpan sebagai jawaban tetap? (Ya/Tidak)
```

## Guardrails & Pitfalls
- L1 hanya untuk isi yang ada di KB. Informasi baru = L2.
- Dilarang mengarang harga, promo, ongkir, estimasi, stok, link, atau klaim produk.
- "Ketersediaan" hanya dari KB/sistem. Jangan menyatakan "ready" bila KB bilang "pre-order".
- Jangan menyebut harga modal, pemasok, atau info internal.
- Kesalahan umum: menjawab pertanyaan kedua dengan tebakan karena pertanyaan pertama ada di KB; menyalin harga dari versi KB lama.

## Verification
- [ ] Setiap angka/jam/kebijakan ada di KB dan sama persis.
- [ ] Tidak ada janji di luar KB.
- [ ] Semua pertanyaan dalam pesan terjawab atau ditandai "dicek dulu".
- [ ] Panjang dan format sesuai kanal; ada langkah berikutnya.
- [ ] Tidak memakai kata di `{{larangan_brand}}`.
