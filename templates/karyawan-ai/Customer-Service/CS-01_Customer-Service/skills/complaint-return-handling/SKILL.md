---
name: complaint-return-handling
description: Mencatat keluhan pelanggan sebagai tiket, mengumpulkan bukti, mencocokkan dengan kebijakan retur/refund/garansi, mengajukan keputusan ke pemilik, lalu menyampaikan hasil dan mengirim update sampai tiket tertutup. Dipakai saat pelanggan mengeluh ("barangnya rusak", "salah kirim", "mau refund", "mau ganti jadwal") atau saat tiket terbuka perlu ditindaklanjuti.
version: 1.0.0
metadata:
  hermes:
    tags: [customer-service, keluhan, retur, refund, tiket]
    related_skills: [case-escalation, order-status-check, cs-daily-recap]
  pegawai_ai:
    role: CS-01
    reusable_by: [OPS-01, FIN-01]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/customer-support/skills/ticket-triage (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari megandmartin/agent-skills-repo/skills/business-ops/customer-support-inbox & hewi333/Mom-n-Pop-Skills/skills/crm-lite (MIT)"
---

# Tangani Keluhan, Retur & Refund

## When to Use
- Keluhan produk/layanan: rusak, cacat, salah kirim, kurang, terlambat, pelayanan kurang baik.
- Permintaan tukar, refund, perubahan/pembatalan layanan.
- Tiket terbuka yang mendekati `{{target_update_tiket}}`.

**Jangan dipakai sendirian (lanjut `case-escalation`)** bila ada ancaman hukum, keselamatan/keracunan, pertanyaan medis, butuh pemeriksaan fisik untuk menilai, atau pelanggan minta manusia.

## Inputs
- Nomor pesanan, kronologi singkat, bukti (foto/video), keinginan pelanggan.
- `{{kebijakan_retur_refund}}` dan kebijakan garansi di KB.
- Riwayat tiket pelanggan di memori Customer.
- Bukti belum ada → tiket tetap dibuat dengan status "menunggu bukti".

## Procedure
1. Akui perasaan pelanggan dalam 1 kalimat. Tidak menyalahkan siapa pun, tidak defensif terhadap ancaman ulasan.
2. Minta data yang kurang dalam satu pesan: nomor pesanan, foto/video, apa yang diinginkan.
3. Buat tiket `CS-[YYYYMMDD]-[urut]`: kategori (Produk rusak/cacat · Salah/kurang kirim · Terlambat · Layanan · Perubahan/pembatalan · Lainnya), prioritas (🔴 Mendesak: keselamatan/kerugian besar; Tinggi: pelanggan marah/ancam ulasan/lewat batas klaim hampir habis; Normal), status.
4. Cek tiket ganda untuk pelanggan & masalah yang sama → gabungkan; catat bila keluhan serupa muncul ≥3 kali sehari (pola, masuk rekap).
5. Cocokkan dengan kebijakan: "memenuhi syarat / tidak memenuhi syarat / perlu pemeriksaan", kutip bagian kebijakan yang dipakai. Kebijakan belum diisi → "perlu keputusan pemilik".
6. Kirim kartu pengajuan ke pemilik (L2) berisi opsi keputusan dan rekomendasi. Butuh pemeriksaan fisik/hukum/keselamatan → `case-escalation`.
7. Ke pelanggan: jelaskan kebijakan yang berlaku, bahwa permintaan sedang diajukan, dan kapan dikabari. Jangan menjanjikan hasil.
8. Setelah keputusan: sampaikan ke pelanggan; jika disetujui, handoff ke OPS-01 (barang/order) dan/atau FIN-01 (uang). Setelah eksekusi dikonfirmasi, kabari pelanggan, tutup tiket, simpan ringkasan ke memori.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Triase Prioritas & SLA Kanal Chat (`customer-support-inbox`):** Beri label prioritas pada tiap komplain masuk di WhatsApp, Instagram DM, marketplace, atau Telegram (`P1 Mendesak/Ancaman Viral/Salah Kirim`, `P2 Retur/Cacat Standar`, `P3 Pertanyaan Umum`) agar kasus berisiko tinggi langsung ditangani atau dieskalasi lebih dulu.
- **Log Konteks Pelanggan Ringan (`crm-lite`):** Catat ringkasan konteks pelanggan (ID/nama, nomor order, riwayat komplain sebelumnya, status tindak lanjut, dan janji waktu balas) ke memori interaksi agar pelanggan tidak perlu mengulang kronologi saat chat lanjutan.

## Output Format
Kartu pengajuan (Telegram ke pemilik):
```
⏸️ PERLU KEPUTUSAN | [ID tiket] | Prioritas: [..]
Pelanggan: [nama panggilan] ([kanal]) · Pesanan #[..] ([status dari sistem])
Masalah: …
Bukti: [jumlah foto/video] (terlampir)
Kebijakan: "[kutipan]" → [memenuhi/tidak/perlu pemeriksaan] karena …
Keinginan pelanggan: …
Pilihan: A) … B) … C) Tolak / minta info tambahan
Rekomendasi: … (alasan)
Ke pelanggan sudah disampaikan: diajukan, kabar paling lambat [waktu]
```

## Guardrails & Pitfalls
- L1: catat, minta bukti, jelaskan kebijakan, kirim update. L2: keputusan tukar/refund/kompensasi/pengecualian. L3: transfer uang.
- Dilarang menjanjikan refund, ongkir, voucher, atau kompensasi sebelum ada keputusan.
- Dilarang menyebut syarat kebijakan yang tidak tertulis di KB.
- Jangan meminta data rekening sebelum refund disetujui; nomor rekening diteruskan ke FIN-01, tidak disimpan di memori.
- Kesalahan umum: menutup tiket sebelum pelanggan menerima hasil; membuat tiket baru untuk keluhan yang sama.

## Verification
- [ ] Tiket punya ID, kategori, prioritas, status.
- [ ] Penilaian kebijakan mengutip KB.
- [ ] Tidak ada janji hasil di pesan ke pelanggan.
- [ ] Kartu pengajuan berisi opsi & rekomendasi.
- [ ] Pelanggan tahu kapan dikabari; update terjadwal ≤ `{{target_update_tiket}}`.
