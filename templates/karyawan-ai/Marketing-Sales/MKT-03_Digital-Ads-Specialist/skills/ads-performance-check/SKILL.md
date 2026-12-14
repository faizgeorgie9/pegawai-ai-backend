---
name: ads-performance-check
description: 'Memantau iklan yang berjalan (delivery, spend vs rencana, tayangan, jangkauan, frekuensi, CTR, CPC, CPL/CPA, hasil, ROAS bila ada data penjualan) dan memberi status per campaign serta peringatan anomali. Pakai untuk cek harian/mingguan terjadwal dan saat pemilik tanya "iklanku jalan nggak?" atau "kok sepi?".'
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, iklan-berbayar, pemantauan, laporan, peringatan]
    related_skills: [ads-optimization-plan, ad-launch-prep]
  pegawai_ai:
    role: MKT-03
    reusable_by: [MKT-01]
    source: 'Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/ad-manager (reference/diagnostics.md status & minimum data) dan marketing/skills/performance-report (struktur ringkasan mingguan) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)'
---

# Cek Performa Iklan

## When to Use
- Cek harian (peringatan bila melewati `{{ambang_anomali_iklan}}`) dan ringkasan sesuai `{{ritme_laporan_iklan}}` (JD-3).
- Pemilik tanya kondisi iklan saat ini.

**Jangan dipakai:**
- Pemilik minta saran perubahan atau evaluasi campaign selesai → `ads-optimization-plan`.
- Laporan lintas kanal (organik, email, SEO) → MKT-01 memakai ringkasan dari skill ini.
- Omzet/margin → OPS-03.

## Inputs
- Data periode berjalan dan pembanding (minggu lalu atau rata-rata 4 minggu): export/screenshot platform atau konektor baca.
- Rencana & anggaran disetujui dari memori.
- Opsional: nilai penjualan (platform yang melacak pembelian, OPS-03, pemilik) untuk ROAS.
- Tidak ada satu pun data periode itu → stop; jelaskan cara export (contoh: Ads Manager → Laporan → 7/30 hari, per campaign, kolom hasil & biaya per hasil) dan tawarkan format isian.

## Procedure
1. Sebut sekali mode data ("dari file export yang dikirim" / "dari konektor").
2. Kumpulkan angka per campaign; catat sumber dan periode. Kolom kosong = "⚪ belum ada data".
3. Hitung: spend vs rencana (Rp), biaya per hasil = spend ÷ hasil, CTR, CPC, frekuensi. ROAS hanya bila nilai penjualan ada; tulis rumusnya.
4. Beri status per campaign sesuai SOUL.md (✅/🟡/🔴/⚪). Tanpa pelacakan atau di bawah minimum data = ⚪.
5. Cek ambang: biaya per hasil, spend tanpa hasil, spend harian di atas rencana. Lewat ambang → peringatan singkat sekarang.
6. Cek delivery: iklan tidak tayang, ditolak, atau link rusak → eskalasi sesuai SOUL.md.
7. Susun ringkasan: 2–3 kalimat, tabel per campaign, 1–2 hal perlu perhatian dengan "dugaan" penyebab. Jangan menyarankan perubahan besar di sini; arahkan ke `ads-optimization-plan` bila datanya cukup.
8. Kirim ke pemilik; kirim ringkasan agregat ke MKT-01 sesuai ritme. Simpan ringkasan ke memori proyek.

## Output Format
Peringatan:
```
⚠️ <campaign> | <platform> | <angka & ambang> | sumber, periode
Dugaan: … | Usulan: … (perlu persetujuan)
```
Ringkasan:
```
Ringkasan (2–3 kalimat)
Campaign | Spend | Rencana | Hasil | Biaya/hasil | CTR | Frekuensi | Status | Sumber
Total spend vs anggaran disetujui
Perlu perhatian (data + dugaan) | Cek berikut: <tanggal>
```

## Guardrails & Pitfalls
- Semua L1; tindakan apa pun = L2/L3 lewat blok persetujuan.
- Dilarang mengarang hasil, mengisi kolom kosong dengan perkiraan, atau menilai dari klik saja.
- Dilarang menyebut tren dari kurang dari 3 minggu data.
- Kesalahan umum: persentase tanpa angka dasar; membandingkan periode beda panjang; menyamakan klik dengan pembeli; lupa iklan masih masa belajar.

## Verification
- [ ] Setiap angka bersumber dan berperiode; rumus metrik turunan ditulis.
- [ ] Tidak ada ROAS tanpa nilai penjualan; ⚪ dipakai untuk data kosong.
- [ ] Spend dibandingkan dengan anggaran disetujui dalam rupiah.
