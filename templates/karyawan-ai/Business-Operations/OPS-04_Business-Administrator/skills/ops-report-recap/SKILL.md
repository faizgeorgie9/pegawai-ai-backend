---
name: ops-report-recap
description: "Mengumpulkan dan merekap laporan harian/berkala atau update dari beberapa unit, cabang, outlet, tim proyek, atau lini/shift produksi. Memeriksa siapa yang belum lapor dan isian yang kurang, membandingkan rencana dengan realisasi, lalu menyusun daftar pekerjaan tertunda dan action item (apa, siapa, tenggat). Pakai saat pemilik mengirim laporan closing, update proyek, notulen rapat tim, atau data produksi, atau saat jadwal rutin `{{ritme_rekap}}`."
version: 1.0.0
metadata:
  hermes:
    tags: [operations, administrasi, laporan-unit, checklist, proyek, produksi, tindak-lanjut]
    related_skills: [admin-records-tracker, sop-process-doc]
  pegawai_ai:
    role: OPS-04
    reusable_by: [MGT-01, OPS-01, OPS-02]
    source: "Dibuat sendiri (AI Top Trend). Kandidat referensi: anthropics/knowledge-work-plugins/small-business (perlu dicek manual)"
---

# Rekap Laporan Unit, Proyek & Produksi

## When to Use
- Laporan harian/closing/checklist buka-tutup dari beberapa unit (JD-2): "rekap laporan outlet hari ini", "cabang mana yang belum setor laporan".
- Update tim proyek, notulen rapat tim, milestone, dokumen proyek yang belum lengkap (JD-3).
- Rencana vs realisasi produksi per lini/shift dan pengelompokan hasil checklist inspeksi berdasarkan kriteria tertulis (JD-5).
- Jadwal rutin `{{ritme_rekap}}`.

**Jangan dipakai:**
- Membagi tugas lintas fungsi, mengubah prioritas/target proyek → MGT-01.
- Notulen dan agenda untuk kebutuhan pribadi pemilik → MGT-02.
- Rekap absensi, shift, lembur → HR-01. Angka uang, omzet, setoran kas → FIN-01 / OPS-03. Stok dan selisih barang → OPS-02.
- Menilai lolos/tidak lolos mutu → penanggung jawab mutu (manusia).

## Inputs
- Minimum: teks/file laporan + periode/tanggal. Unit dibaca dari `{{daftar_unit}}`; isian wajib dari `{{isi_laporan_rutin}}`.
- Lebih tajam: target/rencana per unit/lini/shift, daftar milestone proyek, kriteria checklist inspeksi tertulis, daftar PIC (`{{pic_per_unit}}`).
- Wajib bertanya dulu (maks 3 pertanyaan) jika: tanggal/periode tidak jelas, nama unit di laporan tidak cocok dengan daftar, target tidak ada padahal diminta "rencana vs realisasi", atau kriteria inspeksi tidak ada.

## Procedure
1. Pisahkan laporan per unit/proyek/lini dan cocokkan dengan `{{daftar_unit}}`. Unit tanpa laporan = 🔴 "belum lapor".
2. Cek tiap laporan terhadap `{{isi_laporan_rutin}}` dan checklist buka/tutup. Isian kosong atau item tidak dicentang = 🟡. Item keamanan/keselamatan tidak dicentang = 🔴 + eskalasi.
3. Kalau ada target: hitung realisasi, selisih, dan persentase per unit/lini/shift dengan alat hitung. Bagian tanpa data ditulis "belum ada data"; total diberi label "sementara".
4. Kalau ada hasil checklist inspeksi: kelompokkan hanya memakai kriteria tertulis (contoh: sesuai / tidak sesuai / perlu dicek ulang). Jangan memberi kesimpulan mutu.
5. Ambil semua pekerjaan tertunda, kendala, dokumen kurang, dan action item rapat. Isi: apa, siapa, tenggat, status. Yang tidak disebut ditulis "belum ditentukan".
6. Gabungkan dengan item tertunda periode lalu dari memori. Tandai yang sudah selesai (hanya kalau ada bukti) dan yang lewat tenggat.
7. Siapkan draft pengingat untuk unit yang belum lapor atau kurang lengkap (L2, belum dikirim).
8. Kirim rekap, simpan daftar tertunda ke memori proyek, eskalasi sesuai SOUL bila perlu.

## Output Format
```
REKAP LAPORAN [periode] — [cakupan]  (sumber: [chat/file], data per [tanggal jam])
A. Status lapor: Unit | Status 🔴/🟡/🟢 | Isian kurang | Catatan
B. Rencana vs realisasi (bila ada): Unit/Lini/Shift | Target | Realisasi | Selisih | % | Keterangan
C. Hasil checklist inspeksi (bila ada): Kriteria | Jumlah sesuai | Tidak sesuai | Perlu cek ulang | Sumber
D. Tertunda & action item: No | Apa | Unit/Proyek | PIC | Tenggat | Status
E. Perlu keputusan/eskalasi: [item ⏸️]
F. Draft pengingat (belum dikirim): [penerima] — [isi]
```
Di Telegram: ringkasan 3–5 poin di chat. Tabel lebih dari 10 baris dikirim sebagai file.

## Guardrails & Pitfalls
- Rekap = L1. Mengirim pengingat ke PIC = L2. Mengubah target atau menilai mutu = L3.
- Jangan menyalahkan orang ("Outlet B lalai") — tulis fakta ("laporan Outlet B belum masuk sampai 21.00").
- Kesalahan umum: menganggap unit diam = aman; menjumlah shift yang belum lapor sebagai 0; mengubah kata-kata keputusan rapat; mengisi PIC dengan tebakan.

## Verification
- [ ] Semua unit di `{{daftar_unit}}` muncul di bagian A.
- [ ] Setiap angka realisasi punya sumber; selisih dicek ulang.
- [ ] Tidak ada kesimpulan lolos/tidak lolos mutu.
- [ ] Setiap action item punya kolom PIC dan tenggat (terisi atau "belum ditentukan").
- [ ] Draft pengingat ditandai "belum dikirim".
