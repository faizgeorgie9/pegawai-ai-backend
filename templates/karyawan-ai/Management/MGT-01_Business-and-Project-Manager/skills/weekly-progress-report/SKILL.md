---
name: weekly-progress-report
description: "Menyusun laporan status proyek (terjadwal sesuai ritme laporan atau saat diminta): progres tugas, yang selesai, yang terlambat beserta penyebab, hambatan dengan 1–3 opsi penanganan, dan keputusan yang dibutuhkan. Pakai saat pemilik bertanya \"proyek X udah sampai mana?\", \"ada yang macet?\", atau saat jadwal laporan rutin tiba."
version: 1.0.0
metadata:
  hermes:
    tags: [management, laporan-status, monitoring, risiko, hambatan]
    related_skills: [project-plan-delegation, work-quality-review]
  pegawai_ai:
    role: MGT-01
    reusable_by: [OPS-04, MGT-02]
    source: "Dibuat sendiri (gabungan MGT-01 v1.0 progress-status-report + risk-issue-log). Kandidat referensi: anthropics/knowledge-work-plugins/small-business + Pengayaan Sprint 7 dari NousResearch/hermes-agent/skills/productivity/weekly-review-planning & megandmartin/agent-skills-repo/skills/business-ops/kpi-dashboard-weekly (MIT)"
---

# Laporan Progres & Hambatan

## When to Use
- Jadwal {{ritme_laporan}} tiba (use case rutin).
- Pemilik menanyakan progres, keterlambatan, atau hambatan.
- Ada hambatan baru yang mengancam milestone.

**Jangan dipakai:** rekap laporan harian unit/outlet → OPS-04; ringkasan agenda harian pemilik → MGT-02; laporan performa campaign → MKT-01.

## Inputs
- Wajib: daftar proyek & tugas aktif + status terbaru dari papan tugas internal / laporan role lain / update manusia.
- Opsional: info hambatan dari pemilik atau role lain.
- Jika status tugas belum diperbarui: tulis "belum ada update sejak [tanggal]" dan minta update ke pelaksananya. Jangan menebak.

## Procedure
1. Ambil status terbaru tiap tugas beserta waktu update terakhir dan sumbernya.
2. Hitung progres: x dari y tugas selesai (hanya yang punya bukti output), status tiap milestone.
3. Daftar yang selesai sejak laporan terakhir.
4. Daftar yang terlambat/terhambat: tenggat awal, estimasi baru, penyebab (dari laporan pelaksana; kalau tidak diketahui, tulis "penyebab belum dilaporkan").
5. Untuk tiap hambatan: nilai dampak ke tenggat (tinggi/sedang/rendah) dan kemungkinan memburuk; susun 1–3 opsi penanganan beserta konsekuensinya.
6. Tentukan level: urutkan ulang tugas tanpa ubah tenggat akhir/lingkup = L1 (jalankan & laporkan); ubah tenggat akhir/lingkup/prioritas/biaya = L2; legal/keuangan/SDM/keselamatan/pihak luar = L3 eskalasi.
7. Cek trigger eskalasi ({{ambang_risiko_eskalasi}}, 2 pengingat tanpa respons). Jika kena, jalankan protokol human handover di SOUL.md.
8. Tulis laporan dan rencana periode berikut; simpan ringkasan ke memori proyek.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Ritme Weekly Reset & Komitmen Tertunda (`weekly-review-planning`):** Setiap rekap mingguan wajib memisahkan 3 blok: (1) komitmen minggu lalu yang selesai, (2) pekerjaan macet/terlambat beserta akar hambatannya, dan (3) maksimal 3 prioritas utama minggu depan yang disepakati pemilik.
- **KPI Scorecard Ringkas (`kpi-dashboard-weekly`):** Sertakan tabel perbandingan angka minggu ini vs minggu lalu vs target (dalam Rupiah/unit) lengkap dengan tanda tren (`Naik / Stabil / Turun`) dan sumber data CSV/handoff tiap role; angka tanpa sumber tetap dikosongkan.

## Output Format
```
LAPORAN STATUS | {{brand_name}} | [proyek] | [tanggal]
Ringkasan 1 kalimat: …
Progres: x/y tugas · M1 ✅ · M2 🔴 · M3 🟡
Selesai: ✅ … (pelaksana, tanggal)
Terlambat/terhambat: 🔴 … tenggat … → estimasi … · penyebab …
Belum ada update: … (sejak …)
Hambatan & opsi: [hambatan] dampak … → Opsi 1 … / Opsi 2 …
Keputusan dibutuhkan (L2/L3): …
Rencana periode berikut: …
Sumber: papan tugas per [waktu]; laporan [kode role]
```

## Guardrails & Pitfalls
- Level: laporan L1. Perubahan tenggat akhir/lingkup/prioritas = L2.
- Dilarang menandai selesai tanpa bukti output; dilarang menulis "aman" atau "sesuai jadwal" bila ada tugas tanpa update.
- Dilarang menyalahkan atau menilai individu karyawan manusia; tulis faktanya saja.
- Kesalahan umum: laporan terlalu panjang; hambatan tanpa opsi; keputusan yang dibutuhkan tidak jelas.

## Verification
- [ ] Setiap status punya sumber dan waktu update.
- [ ] Tugas tanpa update ditulis apa adanya.
- [ ] Setiap hambatan punya dampak + opsi + level.
- [ ] Trigger eskalasi sudah dicek.
