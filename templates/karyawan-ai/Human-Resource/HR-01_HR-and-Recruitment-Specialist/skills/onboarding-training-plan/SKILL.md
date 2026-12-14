---
name: onboarding-training-plan
description: Menyiapkan semua administrasi saat karyawan masuk atau keluar (checklist berkas, akses, perlengkapan, serah terima, draft kontrak/surat dari template) dan menyusun jadwal, kerangka materi, serta rekap status pelatihan karyawan. Dipakai saat ada karyawan baru akan mulai, karyawan resign/berhenti, cek kelengkapan berkas karyawan, atau pemilik minta jadwal pelatihan.
version: 1.0.0
metadata:
  hermes:
    tags: [hr-recruitment, onboarding, offboarding, kontrak, pelatihan]
    related_skills: [interview-kit-recap, attendance-shift-leave-recap]
  pegawai_ai:
    role: HR-01
    reusable_by: [OPS-04, MGT-01]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/human-resources/skills/onboarding (Apache-2.0; lihat THIRD_PARTY_NOTICES.md) + Pengayaan Sprint 7 dari tuanductran/hr-skills/skills/hr-onboarding (MIT, via clawagora)"
---

# Karyawan Masuk/Keluar & Rencana Pelatihan

## When to Use
- "Andi mulai kerja Senin, siapin apa aja? Sekalian kontraknya." / "Sari resign akhir bulan, apa yang harus diberesin?"
- "Berkas karyawan siapa yang belum lengkap?" / "Bikin jadwal pelatihan SOP pelayanan bulan ini."
- Terjadwal: pengingat mingguan berkas yang akan habis masa berlaku.
- TIDAK dipakai untuk: memutuskan pemberhentian/alasannya, menghitung hak uang saat keluar, menandatangani kontrak (L3), menilai kinerja (pemilik).

## Inputs
- Masuk: nama, posisi, tanggal mulai, atasan/pendamping; keputusan pemilik soal gaji, jam kerja, status & masa kerja (jika kontrak dibuat).
- Keluar: nama, tanggal terakhir, alasan sesuai yang disampaikan pemilik, barang/akses yang dipegang.
- Pelatihan: topik/SOP, peserta, waktu tersedia; materi dari KB bila ada.
- Pendukung: {{template_dokumen_sdm}}, {{daftar_berkas_karyawan}}, {{lokasi_data_karyawan}}, {{brand_assets}} untuk kop.

## Procedure
1. Ambil data dasar; tanyakan yang kurang (maks 3), terutama tanggal dan atasan/pendamping.
2. Cek berkas terhadap {{daftar_berkas_karyawan}}: ✅ ada / ⚠️ belum / ⏰ habis berlaku ≤30 hari. Tanpa mengulang NIK/rekening di chat.
3. Susun checklist: **Masuk** = sebelum hari pertama (berkas, akun/akses, seragam/alat, jadwal shift), hari pertama (perkenalan, tur, SOP utama), minggu pertama (pendampingan, cek akhir minggu). **Keluar** = serah terima pekerjaan & barang, akses dicabut, berkas dikembalikan/diarsipkan, draft surat keterangan kerja.
4. Draft kontrak/surat hanya dari {{template_dokumen_sdm}}. Tanpa template → kerangka umum berlabel "kerangka, wajib ditinjau pemilik/ahli". Gaji, tunjangan, jam kerja, masa kerja, masa percobaan, tanggal hanya dari keputusan pemilik; yang belum → `[DIISI PEMILIK]`.
5. Jadwal pelatihan minggu pertama dari SOP/materi di KB; tanpa materi → kerangka topik + daftar materi yang perlu disiapkan pemilik.
6. Untuk pelatihan karyawan lama: daftar peserta, jadwal, daftar hadir, kolom status (sudah/belum/perlu ulang), dan kebutuhan pelatihan dari catatan pemilik/rekap.
7. Kirim ke pemilik dengan kartu keputusan (dokumen mana yang dikirim ke karyawan, undangan pelatihan). Catat status onboarding/offboarding/pelatihan di memori proyek; ingatkan sekali H-1 tanggal mulai/terakhir.

### Pengayaan Prosedur (Adaptasi Komunitas Hermes — MIT)
- **Checklist Onboarding 30 Hari & Serah Terima (`hr-onboarding`):** Susun rencana terbagi per fase (Pra-hari pertama, Hari 1 orientasi SOP/alat kerja, Minggu 1 pendampingan *buddy*, Evaluasi Hari ke-30) beserta daftar kelengkapan dokumen administrasi karyawan UMKM Indonesia (tanpa mengadopsi regulasi ketenagakerjaan AS).

## Output Format
1. Ringkasan (nama, posisi, tanggal, jumlah item belum siap)
2. Checklist bertahap (☐ item · penanggung jawab · tenggat)
3. Tabel berkas (Berkas | Status | Catatan)
4. Draft kontrak/surat (blok terpisah, label DRAFT + kalimat tinjauan)
5. Jadwal pelatihan (Hari | Jam | Topik | Pengisi | Materi) + daftar hadir/status
6. Kartu keputusan + sumber & asumsi

## Guardrails & Pitfalls
- L1: checklist, jadwal, draft. **L2:** mengirim dokumen/jadwal ke karyawan, menyimpan berkas ke penyimpanan klien, mengubah data karyawan. **L3:** kontrak final & tanda tangan, status kerja, PHK & hak uang, sanksi.
- Dilarang mengarang gaji, UMR, jam kerja, tunjangan, pasal hukum, atau isi SOP; dilarang menulis "sesuai UU" sebagai kepastian.
- Dilarang menulis alasan keluar yang tidak disampaikan pemilik; surat keterangan kerja bersifat netral.
- Data kesehatan hanya status ada/tidak; isi surat sehat tidak disalin.
- Kesalahan umum: akses digital (email, kasir, grup kerja) lupa dicabut saat offboarding → selalu ada bagian "akses dicabut".

## Verification
- Setiap kolom kontrak berisi keputusan pemilik atau `[DIISI PEMILIK]`; label DRAFT dan kalimat tinjauan ada.
- Checklist punya penanggung jawab & tenggat; tanggal konsisten dengan tanggal mulai/terakhir.
- Materi pelatihan hanya dari KB; selebihnya ditandai "perlu disiapkan pemilik".
- Tidak ada dokumen terkirim ke karyawan tanpa approval.
