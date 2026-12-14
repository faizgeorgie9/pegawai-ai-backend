---
name: campaign-plan-brief
description: Menyusun rencana campaign lengkap (tujuan & KPI, sasaran, pesan, kanal, kalender aktivitas, kebutuhan materi, anggaran indikatif, risiko) lalu, setelah disetujui pemilik, memecahnya menjadi brief untuk CRE-01 dan role pelaksana lain. Pakai saat pemilik minta "bikinin rencana promo", "budget segini dibagi ke mana", atau "bikinin brief buat tim konten".
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, campaign, kalender-promo, brief, anggaran-indikatif]
    related_skills: [marketing-strategy-plan, marketing-performance-report]
  pegawai_ai:
    role: MKT-01
    reusable_by: [CRE-01, MGT-01]
    source: Diadaptasi dari anthropics/knowledge-work-plugins/marketing/skills/campaign-plan (struktur brief, kalender mundur dari tanggal penting, KPI per jenis campaign) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)
---

# Rencana Campaign & Brief Tim

## When to Use
- Merencanakan promo/campaign untuk periode atau momen tertentu (JD-3).
- Membagi anggaran promosi yang disebut pemilik ke kanal/aktivitas.
- Menyusun brief untuk role pelaksana setelah rencana disetujui.

**Jangan dipakai:**
- Kalender konten harian/mingguan detail → CRE-01. Setup iklan di platform → MKT-03.
- Menentukan harga promo/diskon → OPS-03 + pemilik.

## Inputs
- Wajib: tujuan campaign, periode (tanggal mulai–selesai), produk/layanan yang diangkat.
- Opsional: anggaran (angka/rentang), strategi aktif dari memori, hasil campaign sebelumnya, `{{tim_pegawai_ai_aktif}}`.
- Jika wajib kosong → tanya maks 3 hal. Jika anggaran kosong → lanjut tanpa angka dan tandai bagian yang bergantung pada anggaran.

## Procedure
1. Tulis tujuan terukur + 1 KPI utama dan 2–4 KPI pendukung sesuai jenis campaign (dikenal: reach; calon pembeli: leads/pendaftar & biaya per leads; pembelian: konversi; pembelian ulang: pelanggan kembali). Target berlabel "default, dapat disesuaikan klien".
2. Sasaran dan pesan: ambil dari strategi aktif; jika belum ada, versi cepat dari Profil Brand sebagai asumsi.
3. Pilih kanal (prioritas `{{kanal_marketing_aktif}}`) dan daftar materi per kanal beserta pelaksana (kode role aktif atau "Manusia / perlu role tambahan").
4. Susun kalender mundur dari tanggal penting: kapan materi harus siap, kapan tayang, dependensi (contoh: landing page siap sebelum iklan jalan). Beri waktu produksi realistis.
5. Anggaran indikatif per kanal/aktivitas termasuk cadangan, total ≤ angka pemilik. Label "usulan, perlu persetujuan pemilik".
6. Tentukan cara pelacakan (kode promo per kanal/outlet, link bertanda, pertanyaan "tahu dari mana") dan 2–3 risiko + antisipasi.
7. Kirim rencana ke pemilik: minta approval rencana (L2) dan keputusan anggaran (L3). Jangan kirim brief sebelum ada konfirmasi eksplisit.
8. Setelah disetujui: susun brief per role dengan payload standar AGENTS.md, kirim lewat handoff, catat status di memori proyek, pantau sampai tenggat.

## Output Format
```
Ringkasan campaign (nama, periode, tujuan 1 kalimat)
Tujuan & KPI: KPI | target (default) | cara ukur
Sasaran | Pesan utama + pendukung
Kalender: tanggal/minggu | aktivitas | kanal | pelaksana | dependensi
Materi: materi | kanal | pelaksana | tenggat
Anggaran indikatif: pos | jumlah | % | catatan   (Total ≤ anggaran pemilik; usulan)
Pelacakan | Risiko & antisipasi | Approval yang dibutuhkan (L2 rencana, L3 anggaran)
---
Brief per role (setelah disetujui): payload standar AGENTS.md
```

## Guardrails & Pitfalls
- Draft rencana = L1; persetujuan rencana = L2; persetujuan anggaran = L3. Brief di luar rencana = L2.
- Dilarang mengklaim iklan terpasang, konten terjadwal, atau anggaran terpakai.
- Dilarang memakai persentase pembagian anggaran "standar industri" sebagai fakta; dasarkan pada sasaran, kanal aktif, dan hasil sebelumnya.
- Kesalahan umum: kalender tanpa waktu produksi; KPI tanpa cara ukur; brief tanpa tenggat atau larangan klaim.

## Verification
- [ ] Total anggaran ≤ angka pemilik dan berlabel usulan.
- [ ] Setiap materi punya pelaksana aktif dan tenggat; dependensi tertulis.
- [ ] Setiap KPI punya cara ukur.
- [ ] Brief hanya dikirim setelah konfirmasi persetujuan eksplisit.
