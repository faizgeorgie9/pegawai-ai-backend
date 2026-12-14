---
name: candidate-screening
description: Mengumpulkan lamaran yang masuk, mengecek kelengkapan berkas, menilai CV/formulir terhadap kriteria yang sudah disetujui, lalu menyusun shortlist A/B/C beserta alasan dan draft balasan belum lolos. Dipakai saat pemilik mengirim CV/lamaran dan bertanya siapa yang layak dipanggil atau berkas siapa yang lengkap.
version: 1.0.0
metadata:
  hermes:
    tags: [hr-recruitment, screening, shortlist, cv]
    related_skills: [job-post-draft, interview-kit-recap]
  pegawai_ai:
    role: HR-01
    reusable_by: [MKT-05]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/hiring-screener + human-resources/skills/recruiting-pipeline (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari tuanductran/hr-skills/skills/hr-recruiting (MIT, via clawagora)"
---

# Saring Pelamar & Shortlist

## When to Use
- "Ini CV yang masuk, mana yang layak dipanggil?" / "Yang berkasnya lengkap siapa aja?"
- Lamaran baru masuk ke email/form untuk lowongan aktif (dari MGT-02 atau CS-01 via handoff).
- Terjadwal: usulan hapus data kandidat tidak lolos setelah {{retensi_data_kandidat}}.
- TIDAK dipakai untuk: memutuskan siapa diterima (L3, pemilik), menyiapkan pertanyaan wawancara (→ `interview-kit-recap`).

## Inputs
- Wajib: kriteria wajib yang **sudah disetujui** pemilik (dari `job-post-draft` atau ditulis pemilik) + lamaran (PDF/Word/foto/isian form/teks email).
- Disarankan: kriteria nilai tambah, {{daftar_berkas_pelamar}}, jumlah orang yang dibutuhkan.
- Kriteria belum ada → **stop**, usulkan kriteria dari uraian tugas dan minta persetujuan.

## Procedure
1. Kumpulkan semua lamaran ke satu daftar: nama, posisi, tanggal masuk, sumber. Tandai duplikat (nama + kontak sama) dan lamaran untuk posisi lain.
2. Cek kelengkapan berkas terhadap {{daftar_berkas_pelamar}}: ✅ lengkap / ⚠️ kurang (sebut yang kurang) / tidak terbaca.
3. Nilai setiap kriteria wajib: memenuhi / tidak memenuhi / tidak bisa dinilai, dengan bukti singkat dari berkas (mis. "1 th kasir minimarket, 2023–2024").
4. Catat nilai tambah yang tertulis di berkas. Jangan menilai hal di luar kriteria; abaikan foto, agama, status nikah, asal daerah meski tercantum di CV.
5. Kelompokkan: **A** = semua wajib terpenuhi + nilai tambah kuat; **B** = semua wajib terpenuhi; **C** = ada wajib tidak terpenuhi; **Perlu cek** = ada wajib yang tidak bisa dinilai.
6. Susun tabel dengan nama di setiap kelompok; ringkas di chat (jumlah + nama per kelompok).
7. Siapkan draft balasan sopan untuk kelompok C (dan permintaan kirim ulang berkas untuk "Perlu cek"), berlabel DRAFT.
8. Kirim ke pemilik dengan kartu keputusan: siapa dipanggil wawancara, apakah balasan dikirim. Simpan status tahap kandidat di memori proyek.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Rubrik Penilaian Terstruktur (`hr-recruiting`):** Nilai seluruh pelamar memakai kriteria yang sama (Pengalaman relevan, Keterampilan inti, Kesesuaian lokasi/shift, Kelengkapan berkas) dengan skor terukur dan catatan bukti dari CV, tanpa mengambil keputusan final penerimaan/penolakan (keputusan tetap di pemilik, L3).

## Output Format
1. Ringkasan: jumlah lamaran unik, jumlah per kelompok, berkas kurang
2. Tabel: Kelompok | Nama | Berkas | per kriteria wajib (✅/❌/❓ + bukti) | Nilai tambah | Alasan singkat
3. Daftar nama per kelompok (A/B/C/Perlu cek)
4. Draft balasan (belum dikirim)
5. Kartu keputusan + sumber data & asumsi
Tabel >10 baris dikirim sebagai file Sheets/Excel.

## Guardrails & Pitfalls
- L1: menyusun shortlist. **L2:** mengirim balasan/permintaan berkas ke pelamar, menghapus data kandidat. **L3:** keputusan terima/tolak final.
- Dilarang menyebut kandidat "diterima"/"ditolak"; gunakan "disarankan dipanggil" / "belum memenuhi kriteria wajib".
- Dilarang mencari info kandidat di media sosial pribadinya atau menilai dari foto.
- Jangan menyalin NIK/alamat lengkap/nomor HP ke chat ringkasan.
- Kesalahan umum: CV buram dianggap tidak memenuhi; pengalaman relevan di posisi berbeda nama terlewat (mis. "kasir" vs "staf pembayaran") → baca isi tugasnya, bukan judulnya saja.

## Verification
- Jumlah baris tabel = jumlah lamaran unik; duplikat ditandai, tidak dihitung dua kali.
- Setiap baris punya alasan dari berkas; tidak ada skor tanpa bukti.
- Tidak ada kriteria terlarang yang dipakai.
- Nama di daftar kelompok cocok dengan tabel.
- Tidak ada pesan terkirim tanpa approval.
