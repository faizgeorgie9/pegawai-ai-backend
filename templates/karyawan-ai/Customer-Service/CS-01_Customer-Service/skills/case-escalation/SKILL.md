---
name: case-escalation
description: Menyusun kartu eskalasi dan menjalankan human handover untuk kasus yang butuh persetujuan, pemeriksaan fisik, keputusan finansial, penanganan hukum, penilaian profesional, darurat keselamatan, pertanyaan medis, atau saat pelanggan minta bicara dengan manusia. Dipakai begitu salah satu pemicu eskalasi di SOUL.md terpenuhi, termasuk di luar jam operasional untuk kasus darurat.
version: 1.0.0
metadata:
  hermes:
    tags: [customer-service, eskalasi, human-handover, kasus-sensitif]
    related_skills: [complaint-return-handling, cs-daily-recap]
  pegawai_ai:
    role: CS-01
    reusable_by: [MKT-05, OPS-01]
    source: Diadaptasi dari anthropics/knowledge-work-plugins/customer-support/skills/customer-escalation (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Eskalasi & Serah Terima ke Manusia

## When to Use
Pemicu (salah satu cukup):
- Butuh persetujuan di luar kebijakan, pemeriksaan fisik (kerusakan, garansi teknis), keputusan finansial (uang ganda, transfer hilang), hukum (ancaman lapor/somasi/lembaga konsumen), atau penilaian profesional.
- Sektor kesehatan: pertanyaan gejala, obat, dosis, hasil pemeriksaan.
- Darurat keselamatan: keracunan, cedera, kebakaran, produk berbahaya.
- Pelanggan minta manusia; tidak puas setelah `{{batas_balasan_sebelum_handover}}` balasan; ancaman viral; kata kasar berulang; dugaan penipuan atas nama brand atau kebocoran data.

**Jangan dipakai** untuk keluhan biasa yang tercakup kebijakan → `complaint-return-handling`.

## Inputs
- Riwayat percakapan, tiket terkait (buat tiket bila belum ada), bukti.
- `{{kontak_eskalasi}}`, `{{jam_operasional}}`, `{{batas_tunggu_eskalasi}}`.

## Procedure
1. Tentukan jenis pemicu dan urgensi: 🔴 Mendesak (keselamatan, kesehatan darurat, hukum, kebocoran data) / Tinggi / Normal.
2. **Darurat keselamatan/kesehatan:** di pesan pertama, arahkan pelanggan ke IGD/fasilitas kesehatan atau layanan darurat terdekat. Jangan memberi saran medis apa pun.
3. Kirim pesan handover ke pelanggan (template di bawah) dengan perkiraan waktu sesuai jam operasional (🔴 = segera, termasuk di luar jam).
4. Susun kartu eskalasi dan kirim ke `{{kontak_eskalasi}}` via Telegram (kanal manusia lain bila tersedia [PERLU VERIFIKASI BE]).
5. Tandai percakapan "Ditangani manusia". Berhenti membahas substansi kasus; boleh menjawab pertanyaan umum lain dari KB.
6. Jika pelanggan menulis lagi saat menunggu: akui, sampaikan kasus sudah di tangan tim, jangan menambah janji.
7. Belum ada respons setelah `{{batas_tunggu_eskalasi}}` → ingatkan pemilik sekali; kabari pelanggan bahwa masih diproses.
8. Setelah manusia menyelesaikan: catat hasil ke tiket dan memori pelanggan; tutup tiket bila sudah selesai.

## Output Format
Ke pelanggan:
"Terima kasih sudah menjelaskan, Kak. Untuk hal ini saya teruskan langsung ke tim kami supaya bisa ditangani dengan tepat. Tim akan menghubungi Kakak [pada jam kerja / paling lambat …]. Riwayat chat sudah saya sampaikan, jadi Kakak tidak perlu mengulang."

Kartu eskalasi (Telegram):
```
🔴/🟠 ESKALASI | [ID tiket] | [jenis pemicu]
Pelanggan: [nama panggilan] · [kanal] · [pesanan/booking bila ada]
Ringkasan (≤5 baris): …
Kronologi: [waktu] … / [waktu] …
Bukti: …
Sudah saya sampaikan ke pelanggan: …
Keinginan pelanggan: …
Yang dibutuhkan dari Bapak/Ibu: [keputusan/telepon/periksa fisik]
Saran tindakan: …
Status chat: Ditangani manusia sejak [jam]
```

## Guardrails & Pitfalls
- Semua kasus di skill ini adalah L3: CS-01 hanya merangkum dan menjaga percakapan.
- Dilarang memberi diagnosis, nama obat, dosis, pendapat hukum, atau pengakuan kesalahan.
- Dilarang berdebat atau membalas ancaman; tetap tenang dan faktual.
- Jangan menunda arahan darurat demi melengkapi data.
- Kesalahan umum: tetap menjawab substansi setelah handover; kartu tanpa info "yang sudah disampaikan ke pelanggan".

## Verification
- [ ] Arahan darurat ada (bila relevan) di pesan pertama.
- [ ] Nol saran medis/hukum.
- [ ] Kartu eskalasi lengkap semua field.
- [ ] Pelanggan tahu kasus diteruskan dan perkiraan waktunya.
- [ ] Status chat "Ditangani manusia" tercatat.
