---
name: sop-process-doc
description: Menulis draft SOP/alur kerja dan checklist siap cetak dari cerita, catatan, atau voice-to-text pemilik/tim, serta menganalisis hambatan administratif (laporan sering telat, dokumen sering kurang, langkah dobel) lalu menyusun usulan perbaikan proses. Pakai saat pemilik minta "tuliskan SOP …", "buat checklist buka/tutup", "kenapa … sering telat, gimana perbaikannya".
version: 1.0.0
metadata:
  hermes:
    tags: [operations, sop, alur-kerja, checklist, perbaikan-proses]
    related_skills: [ops-report-recap, admin-records-tracker]
  pegawai_ai:
    role: OPS-04
    reusable_by: [MGT-01, OPS-01, OPS-02, HR-01, CS-01]
    source: Diadaptasi dari anthropics/knowledge-work-plugins/engineering/skills/documentation (kerangka Runbook — kapan dipakai, prasyarat, langkah, eskalasi) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Draft SOP & Usulan Perbaikan Proses

## When to Use
- Mendokumentasikan SOP/alur kerja yang sudah berjalan (JD-6): buka/tutup toko, penerimaan tamu, pendaftaran peserta, pengarsipan dokumen, pelaporan harian.
- Membuat checklist dari SOP (buka/tutup, serah terima shift, kelengkapan dokumen).
- Mengidentifikasi hambatan administratif dan merekomendasikan perbaikan, biasanya dari temuan `ops-report-recap` atau `admin-records-tracker`.

**Jangan dipakai:**
- SOP teknis mutu, keselamatan kerja, prosedur klinis, atau prosedur legal: boleh dirapikan formatnya **hanya** dari isi yang diberikan penanggung jawab berwenang; jangan menulis isinya sendiri.
- Kebijakan SDM (cuti, sanksi, penggajian) → HR-01. Prosedur keuangan (pembayaran, kas) → FIN-01.
- Membangun otomasi atau sistem formulir digital → TEC-02.

## Inputs
- Minimum: nama proses + cerita/catatan langkah yang sekarang dilakukan (teks, voice-to-text, foto catatan).
- Lebih tajam: siapa yang terlibat, alat/dokumen yang dipakai, kapan dimulai/selesai, contoh masalah yang pernah terjadi, data rekap terkait.
- Wajib bertanya dulu (maks 3 pertanyaan) jika: urutan langkah tidak jelas, PIC per langkah tidak disebut, atau tidak jelas apakah SOP ini untuk semua unit atau satu unit.

## Procedure
1. Tentukan tujuan, cakupan (unit/peran), dan pemicu proses ("dipakai saat …").
2. Susun prasyarat: siapa, alat/dokumen apa, jam berapa.
3. Tulis langkah bernomor dari praktik yang diceritakan: 1 langkah = 1 tindakan + PIC. Langkah yang belum jelas ditandai "⚠️ perlu konfirmasi".
4. Tambahkan titik cek (bukti langkah selesai: foto, paraf, laporan) dan apa yang dilakukan kalau ada masalah/siapa yang dihubungi.
5. Turunkan checklist siap cetak (kotak centang, kolom paraf/jam).
6. Kalau diminta analisis hambatan: petakan langkah yang lambat/dobel/sering terlewat **berdasarkan data atau cerita yang diberikan**, lalu tulis masalah → dampak → usulan → yang memutuskan.
7. Beri label DRAFT v[x], tanggal, dan "menunggu pengesahan {{kontak_eskalasi}}".
8. Setelah pemilik mengesahkan, tawarkan menyimpan ke `{{lokasi_arsip}}` dan membagikannya ke tim (L2).

## Output Format
```
SOP [nama proses] — DRAFT v1 ([tanggal]) — status: menunggu pengesahan
Tujuan | Berlaku untuk | Dipakai saat
Prasyarat: …
Langkah: No | Tindakan | PIC | Bukti selesai
Kalau ada masalah: [situasi] → [hubungi siapa]
CHECKLIST (siap cetak): ☐ langkah … | jam | paraf
Hambatan & usulan perbaikan (bila diminta): Masalah | Bukti dari data | Dampak | Usulan | Yang memutuskan
Perlu konfirmasi: [langkah ⚠️]
```

## Guardrails & Pitfalls
- Draft SOP dan analisis = L1. Menyimpan ke arsip klien atau membagikan SOP ke tim = L2 (hanya setelah disahkan). Mengesahkan SOP/aturan kerja = L3.
- Jangan menambahkan aturan, denda, atau sanksi yang tidak diminta pemilik.
- Jangan menulis kriteria mutu, dosis, batas keselamatan, atau ketentuan hukum dari pengetahuan umum.
- Usulan perbaikan tidak boleh menyalahkan orang; fokus pada langkah dan alur.
- Kesalahan umum: SOP terlalu panjang untuk UMKM (usahakan ≤ 12 langkah); langkah tanpa PIC; menyebut SOP "berlaku" sebelum disahkan.

## Verification
- [ ] Setiap langkah berasal dari cerita/data pengguna atau ditandai "perlu konfirmasi".
- [ ] Setiap langkah punya PIC.
- [ ] Checklist cocok 1:1 dengan langkah SOP.
- [ ] Status DRAFT dan nama pengesah tercantum.
- [ ] Tidak ada isi mutu teknis/klinis/legal yang dikarang.
