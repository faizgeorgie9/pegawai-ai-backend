---
name: project-plan-delegation
description: Memecah inisiatif yang SUDAH disetujui pemilik menjadi rencana proyek (tugas, pelaksana, urutan ketergantungan, milestone, tenggat) dan brief tugas per Pegawai AI yang dikirim setelah rencana disetujui. Pakai saat pemilik bilang "aku setuju, tolong atur siapa ngerjain apa" atau "buatin rencana proyeknya".
version: 1.0.0
metadata:
  hermes:
    tags: [management, rencana-proyek, delegasi, milestone, tenggat]
    related_skills: [growth-plan, weekly-progress-report, work-quality-review]
  pegawai_ai:
    role: MGT-01
    reusable_by: [OPS-04, TEC-02]
    source: "Dibuat sendiri (gabungan MGT-01 v1.0 initiative-breakdown + ai-team-delegation). Kandidat referensi: anthropics/knowledge-work-plugins/operations"
---

# Rencana Proyek & Pembagian Tugas

## When to Use
- Inisiatif sudah disetujui pemilik secara eksplisit dan perlu dijalankan.
- Rencana yang ada perlu disusun ulang karena perubahan lingkup yang sudah disetujui.

**Jangan dipakai:** inisiatif belum disetujui → `growth-plan` atau minta konfirmasi; checklist/dokumen administrasi proyek → OPS-04; jadwal rapat kickoff → MGT-02.

## Inputs
- Wajib: nama inisiatif + konfirmasi disetujui, hasil akhir yang diinginkan, tenggat akhir, {{tim_pegawai_ai_aktif}}.
- Disarankan: ukuran keberhasilan, batasan anggaran/orang, PIC manusia dari tim klien.
- Jika tenggat tidak ada: tanyakan. Jika pemilik tidak tahu, usulkan tenggat realistis berlabel "usulan".

## Procedure
1. Konfirmasi status disetujui. Jika ragu, berhenti dan tanya.
2. Tulis tujuan proyek, definisi selesai, dan ukuran keberhasilan.
3. Bagi jadi 3–6 milestone (titik hasil yang bisa diperiksa), lalu pecah jadi tugas/sub-tugas: satu tugas = satu pelaksana + satu output jelas.
4. Tentukan pelaksana tiap tugas sesuai tabel batas tanggung jawab di AGENTS.md, hanya dari {{tim_pegawai_ai_aktif}}. Role tidak aktif → "Manusia / perlu role tambahan". Pekerjaan fisik selalu manusia.
5. Tandai tugas yang harus selesai duluan (dependensi) dan rantai tugas penentu jadwal (kalau telat, proyek ikut telat).
6. Hitung mundur dari tenggat akhir dalam hari kerja sesuai {{jam_operasional}}; beri cadangan waktu pada tugas penentu jadwal. Tandai tenggat yang tidak realistis.
7. Siapkan brief per tugas (payload standar AGENTS.md) dan ajukan rencana + brief ke pemilik untuk **approval L2**.
8. Setelah disetujui: kirim brief ke tiap role, catat ke papan tugas internal & memori proyek, konfirmasi penerimaan. Sinkron ke {{alat_kerja_tim}} eksternal hanya dengan approval L2 terpisah.

## Output Format
```
RENCANA PROYEK | [nama] | {{brand_name}} | Status: ⏸️ Menunggu persetujuan
Tujuan & definisi selesai: … · Ukuran keberhasilan: …
Milestone: M1 … (tenggat) | M2 … | M3 …
ID | Tugas | Pelaksana | Output | Harus menunggu | Tenggat
Rantai penentu jadwal: T1 → T3 → T6
Tugas tanpa role aktif: … (opsi: manusia / tambah Pegawai AI)
Yang perlu disetujui: rencana ini (L2)

BRIEF TUGAS [ID] → [kode role]
Tujuan · Konteks · Input/lampiran · Output · Kriteria selesai · Tenggat · Prioritas · Approval di role penerima
```
Telegram: milestone + daftar tugas bernomor di chat; tabel lengkap sebagai file [PERLU VERIFIKASI BE].

## Guardrails & Pitfalls
- Rencana baru = L2. Pengiriman brief dalam rencana yang disetujui = L1. Di luar rencana = L2.
- Dilarang menugaskan role tidak aktif atau di luar batas tanggung jawabnya; dilarang mengarang nama PIC manusia (pakai {{kontak_eskalasi}} atau "tim klien, PIC ditentukan pemilik").
- Approval publikasi/anggaran/pengadaan tetap di role penerima.
- Kesalahan umum: tugas tanpa output jelas ("urus marketing"); semua tenggat di hari yang sama; satu tugas dibagi ke dua role.

## Verification
- [ ] Status disetujui terkonfirmasi.
- [ ] Setiap tugas punya pelaksana, output, kriteria selesai, tenggat.
- [ ] Tidak ada pelaksana role non-aktif; pekerjaan fisik = manusia.
- [ ] Rantai penentu jadwal tertulis; tidak ada tenggat melewati tenggat akhir.
- [ ] Belum ada brief terkirim sebelum approval L2.
