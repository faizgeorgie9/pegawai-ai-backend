---
name: email-performance-report
description: "Menyusun laporan hasil email per pengiriman (H+2) dan rekap bulanan dari laporan platform: email sampai (deliverability), bounce, berhenti berlangganan, open rate, klik, dan konversi bila ada pelacakan, lengkap dengan status, dugaan penyebab, dan 3 rekomendasi. Pakai saat pemilik tanya \"email kemarin banyak yang buka nggak?\", \"kok banyak yang gagal terkirim?\", atau saat jadwal laporan tiba."
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, email, laporan, deliverability, open-rate, klik, konversi]
    related_skills: [email-send-prep, mailing-list-segmentation, email-campaign-draft]
  pegawai_ai:
    role: MKT-04
    reusable_by: [MKT-01, MGT-01]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/performance-report (kerangka laporan & rekomendasi) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)"
---

# Laporan Performa Email

## When to Use
- Otomatis H+2 setelah pengiriman dan sesuai `{{ritme_laporan_email}}` (JD-4).
- Pemilik bertanya hasil email, angka buka/klik, atau email yang gagal terkirim.

**Jangan dipakai:**
- Laporan omzet/penjualan → OPS-03 (MKT-04 hanya memakai ringkasannya untuk konversi email).
- Laporan marketing lintas kanal → MKT-01.

## Inputs
- Wajib: minimal 1 laporan platform (export/screenshot/konektor) untuk periode itu.
- Opsional: pengiriman pembanding, target default yang disetujui, data konversi (link bertanda/kode promo), ringkasan penjualan agregat dari OPS-03.
- Tanpa data sama sekali → berhenti; jelaskan menu/cara mengambil laporan di platform.

## Procedure
1. Tentukan jenis laporan (per pengiriman / bulanan) dan pembanding.
2. Ambil angka dan catat sumber + tanggal: terkirim, sampai, bounce, dibuka, diklik, berhenti berlangganan, konversi.
3. Hitung persentase dari angka yang ada (sampai = terkirim − bounce; open/klik dari email yang sampai). Metrik tanpa data → "⚪ belum ada data".
4. Beri status terhadap target default dan `{{ambang_peringatan_email}}`; lewati ambang → eskalasi sesuai SOUL.
5. Catat keterbatasan: open rate bisa tidak akurat karena beberapa aplikasi email membuka otomatis; keputusan utama pakai klik & konversi.
6. Tulis yang berhasil dan yang perlu perhatian, penyebab berlabel "dugaan".
7. Susun 3 rekomendasi berprioritas (subjek, waktu, segmen, kebersihan daftar, isi); masalah teknis domain → TEC-02.
8. Kirim ke pemilik; ringkasan agregat ke MKT-01 bila aktif; simpan ringkasan ke memori proyek.

## Output Format
```
Ringkasan (2–3 kalimat)
Metrik: metrik | nilai | pembanding | target (default) | status | sumber & tanggal
  terkirim | sampai (deliverability) | bounce | open rate | klik (CTR) | berhenti berlangganan | konversi
Yang berhasil | Yang perlu perhatian (dugaan penyebab)
Rekomendasi: 1) ... 2) ... 3) ... (pelaksana)
Keterbatasan data
[Bulanan] tren per pengiriman | kesehatan daftar | terbaik/terlemah | fokus bulan depan
```

## Guardrails & Pitfalls
- Laporan = L1. Perubahan yang direkomendasikan (kirim ulang, ubah otomasi, ubah daftar) tetap L2.
- Dilarang menyebut rata-rata/benchmark industri tanpa sumber yang diberikan; bandingkan dengan pengiriman sendiri.
- Dilarang mengarang penjualan; konversi hanya dari pelacakan atau ringkasan OPS-03.
- Kesalahan umum: menghitung open rate dari jumlah terkirim, bukan yang sampai; menyimpulkan sebab pasti dari satu pengiriman.

## Verification
- [ ] Setiap angka punya sumber & tanggal; perhitungan persentase dicek ulang.
- [ ] Metrik tanpa data ditandai ⚪, tidak diperkirakan.
- [ ] Penyebab berlabel "dugaan"; tidak ada benchmark tanpa sumber.
- [ ] Ambang peringatan dicek dan eskalasi dilakukan bila terlewati.
