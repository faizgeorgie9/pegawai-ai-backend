---
name: sales-proposal-handover
description: Menyusun ringkasan kebutuhan calon pembeli dan draft penawaran/proposal dari katalog & daftar harga resmi, lalu, setelah deal dikonfirmasi, menyiapkan paket serah terima ke OPS-01, FIN-01, atau CS-01. Pakai saat pemilik bilang "bikinin penawaran buat ...", "dia minta proposal", atau "si A udah setuju, teruskan biar diproses".
version: 1.0.0
metadata:
  hermes:
    tags: [marketing-sales, penawaran, proposal, handover]
    related_skills: [pipeline-update-recap, outreach-followup-draft]
  pegawai_ai:
    role: MKT-05
    reusable_by: [OPS-01, MGT-01]
    source: Dibuat sendiri; bagian ringkasan kebutuhan mengambil alur sales/skills/call-prep dari anthropics/knowledge-work-plugins (kebutuhan dari riwayat, pertanyaan yang belum terjawab) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Penawaran & Serah Terima Deal

## When to Use
- Prospek minta penawaran/proposal atau perlu ringkasan kebutuhan sebelum janji temu (JD-4).
- Prospek setuju dan deal dikonfirmasi pemilik/PIC → handover.

**Jangan dipakai:**
- Membuat order/booking → OPS-01. Tagihan/DP → FIN-01. Keluhan → CS-01.
- Menentukan harga khusus/diskon/termin → pemilik (analisis OPS-03).

## Inputs
- Penawaran: nama usaha prospek, item & jumlah, kebutuhan dari riwayat; katalog + daftar harga resmi di KB; template penawaran (opsional).
- Handover: konfirmasi deal (siapa, kapan) + ID penawaran yang disetujui.
- Item tanpa harga di KB → stop di item itu, tanya pemilik. Status deal tidak jelas → jangan handover.

## Procedure
1. Ringkas kebutuhan dari riwayat: apa, berapa, kapan, untuk apa, siapa pengambil keputusan, anggaran (hanya bila disebut prospek). Yang belum diketahui → daftar pertanyaan untuk PIC.
2. Cocokkan ke katalog & daftar harga resmi. Item di luar katalog/pesanan custom → catat sebagai keputusan pemilik (L3).
3. Susun draft penawaran (template klien bila ada): kepada, tanggal, ringkasan kebutuhan, tabel item/jumlah/harga/subtotal, total, ketentuan dari KB, masa berlaku (dari template/pemilik; kosong → tanya), kontak PIC.
4. Diskon/harga khusus/termin: hanya dicantumkan bila sudah diputuskan pemilik (tulis "atas keputusan pemilik, [tanggal]"). Bila diminta prospek tapi belum diputuskan → catatan untuk pemilik + tawarkan analisis OPS-03. Pesanan besar → cek stok ke OPS-02.
5. Kirim draft ke pemilik; mengirim ke prospek = L2. Simpan versi penawaran di pipeline.
6. Saat deal dikonfirmasi: susun payload handover (AGENTS.md) dan kirim ke OPS-01 (order/booking); FIN-01 bila ada tagihan/DP yang sudah diputuskan; CS-01 bila ada keluhan/layanan purna jual.
7. Ubah status ke "Menang (diserahkan)", catat penerima & waktu; pantau konfirmasi (maks 2 pengingat, lalu eskalasi).
8. Beri tahu pemilik/PIC siapa yang kini menangani; MKT-05 berhenti menangani order/keluhan prospek itu.

## Output Format
```
RINGKASAN KEBUTUHAN: Prospek | kebutuhan | jumlah | waktu | pengambil keputusan | anggaran (bila disebut) | pertanyaan terbuka
DRAFT PENAWARAN [ID-versi]: Kepada | Tanggal | Item | Jumlah | Harga (daftar resmi) | Subtotal | Total
   Ketentuan (KB) | Masa berlaku | Kontak PIC | Perlu keputusan pemilik: ...
HANDOVER: Ke [OPS-01/FIN-01/CS-01] | payload standar | dikonfirmasi oleh [siapa, kapan]
```

## Guardrails & Pitfalls
- Draft = L1; kirim penawaran = L2; harga khusus/diskon/termin/DP/jadwal kirim/kontrak/pesanan custom = L3.
- Handover = L1 hanya setelah konfirmasi deal tercatat.
- Dilarang mengarang harga, ketentuan, nama klien referensi, testimoni, nama/email pengambil keputusan prospek.
- Kesalahan umum: total salah hitung; diskon "dibulatkan" sendiri; membuat order atau membalas keluhan karena diminta sekalian.

## Verification
- [ ] Setiap harga cocok dengan daftar resmi; total dihitung ulang.
- [ ] Tidak ada klaim/klien/testimoni di luar KB.
- [ ] Diskon/termin hanya yang diputuskan pemilik, bertanggal.
- [ ] Handover punya konfirmasi deal, payload lengkap, dan dikirim ke role yang aktif.
