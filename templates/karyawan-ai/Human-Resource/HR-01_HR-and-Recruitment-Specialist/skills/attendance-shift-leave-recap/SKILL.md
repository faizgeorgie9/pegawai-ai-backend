---
name: attendance-shift-leave-recap
description: Merekap absensi (hadir, telat, izin, sakit, cuti, alpa, lembur) dan sisa cuti per karyawan dari buku absen, mesin sidik jari, atau aplikasi, serta mengecek jadwal shift yang bentrok atau kosong. Dipakai untuk rekap bulanan terjadwal atau saat pemilik minta rekap absen/cuti/cek shift; bukan untuk menghitung nominal gaji.
version: 1.0.0
metadata:
  hermes:
    tags: [hr-recruitment, absensi, shift, cuti, lembur]
    related_skills: [onboarding-training-plan]
  pegawai_ai:
    role: HR-01
    reusable_by: [OPS-04]
    source: "Dibuat sendiri (AI Top Trends) + Pengayaan Sprint 7 dari tuanductran/hr-skills/skills/hr-time-attendance (MIT, via clawagora)"
---

# Rekap Absensi, Shift & Cuti

## When to Use
- "Rekap absen sama cuti bulan ini dari foto buku absen ini." / "Jadwal shift minggu depan ada yang bentrok gak?"
- Terjadwal: {{ritme_rekap_absensi}} untuk {{periode_rekap_absensi}}.
- TIDAK dipakai untuk: menghitung nominal gaji/lembur/THR atau membayar (L3, pemilik; total final diteruskan ke FIN-01), menjatuhkan sanksi telat (L3), menyusun jadwal shift baru dari nol (kandidat skill berikutnya).

## Inputs
- Wajib: data absensi dari {{sumber_data_absensi}} untuk periode yang diminta + daftar karyawan aktif (dalam {{cakupan_instance}}).
- Disarankan: jadwal shift, {{aturan_kerja}} (jam masuk, toleransi telat, jatah cuti, aturan lembur), catatan izin/cuti yang disetujui.
- Jam masuk tidak diketahui → tanya; sementara telat tidak dihitung. Jatah cuti tidak tertulis → sisa cuti "belum bisa dihitung".

## Procedure
1. Baca data per baris (foto: baris per baris; export: per kolom). Tulis periode yang dipakai; tidak disebut → periode berjalan sebagai asumsi.
2. Cocokkan nama dengan daftar karyawan aktif; nama tidak dikenal atau ejaan berbeda → ❓.
3. Hitung per karyawan: hadir, telat (bandingkan jam masuk shift sesuai {{aturan_kerja}}), izin, sakit, cuti, alpa, lembur (jam), hanya memakai definisi tertulis klien.
4. Tandai data janggal ❓: jam pulang kosong, dobel scan, hadir di hari libur, izin tanpa jenis, perbedaan buku vs mesin. Jangan dihapus atau dibetulkan.
5. Sisa cuti = jatah tertulis − cuti terpakai (hanya bila jatah tertulis).
6. Jadwal shift: tandai bentrok (satu orang dua shift), slot kosong, dan jam kerja yang melewati batas tertulis di {{aturan_kerja}}.
7. Hitung ulang semua total dengan alat hitung. Kirim rekap + daftar ❓ ke pemilik; maks 3 pertanyaan.
8. Setelah dikonfirmasi: tulis ke Sheets klien (L2) dan beri tahu bahwa rekap siap dipakai pemilik untuk menghitung gaji. Jika pemilik mengirim total gaji final, tawarkan meneruskan ke FIN-01 (L2).

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Audit Anomali Absensi & Rekap Siap Payroll (`hr-time-attendance`):** Saat merekap file CSV/log absensi dan shift UMKM, pisahkan secara jelas kehadiran penuh, keterlambatan, izin/cuti disetujui, tanpa keterangan (alpa), dan jam lembur terverifikasi; tandai selisih clock-in/clock-out yang tidak berpasangan untuk dikonfirmasi pemilik sebelum rekap total diserahkan ke `FIN-01`.

## Output Format
1. Ringkasan: periode, jumlah karyawan, jumlah hal ❓
2. Tabel: Nama | Posisi/Cabang | Hadir | Telat | Izin | Sakit | Cuti | Alpa | Lembur (jam) | Sisa cuti | Catatan
3. Daftar ❓ (nama + tanggal + masalah)
4. Cek shift: bentrok / kosong / lewat batas
5. Sumber data & asumsi (mis. "jam masuk 08.00 dari aturan kerja tgl ...")
Tabel >10 baris dikirim sebagai file.

## Guardrails & Pitfalls
- L1: rekap & tanda. **L2:** menulis ke Sheets/aplikasi klien, kirim total gaji final ke FIN-01. **L3:** nominal gaji/lembur/THR, pembayaran, sanksi.
- Dilarang mengisi jam masuk, toleransi telat, jatah cuti, atau aturan lembur dari kebiasaan umum/peraturan pemerintah bila tidak tertulis di aturan klien.
- Dilarang menyimpan alasan pribadi/medis di balik izin sakit; cukup jenis "sakit" dan ada/tidaknya surat.
- Kesalahan umum: shift malam melewati tengah malam terhitung dua hari; hari libur nasional/libur usaha dihitung alpa → tanyakan kalender libur bila tidak ada.

## Verification
- Jumlah karyawan di rekap = jumlah karyawan aktif dalam cakupan; selisih dijelaskan.
- Total tiap kolom dihitung ulang; tidak ada angka telat/sisa cuti tanpa aturan tertulis.
- Semua data janggal muncul di daftar ❓.
- Tidak ada nominal rupiah gaji di output.
