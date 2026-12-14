---
name: release-handover-doc
description: Menyusun Checklist Rilis (sebelum, saat, sesudah, tanda harus balik ke versi lama, daftar akses) untuk disetujui pemilik, lalu Panduan Pakai berbahasa awam dan catatan teknis. Pakai saat paket kerja lulus uji dan pemilik minta "naikkan ke website/aktifkan", saat diminta "tulis cara pakainya", atau saat serah terima ke admin/vendor.
version: 1.0.0
metadata:
  hermes:
    tags: [technology, rilis, deployment, dokumentasi, akses]
    related_skills: [build-test-package, error-troubleshoot-report]
  pegawai_ai:
    role: TEC-02
    reusable_by: [TEC-01]
    source: "Diadaptasi dari anthropics/knowledge-work-plugins/engineering/skills/deploy-checklist (sebelum/saat/sesudah, pemicu rollback) + engineering/skills/documentation (panduan & runbook) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)"
---

# Checklist Rilis & Panduan Pakai

## When to Use
- Paket kerja dari `build-test-package` lulus semua uji wajib dan siap dinaikkan/diaktifkan (JD-4).
- Pemilik minta panduan pakai untuk admin, atau serah terima ke vendor/PIC (JD-4, JD-5).

**Jangan dipakai:**
- Masih ada uji wajib yang gagal → kembali ke `build-test-package`; jelaskan ke pemilik kenapa belum bisa rilis.
- Rilis halaman builder → TEC-01.

## Inputs
- Paket kerja + hasil uji, sistem tujuan, `{{pic_teknis_manusia}}`, `{{jam_rilis_aman}}`, `{{masa_pantau_rilis}}`.
- Daftar akses yang dipakai (tanpa password).
- Siapa pemakai panduan (pemilik/admin/vendor).
- Password dikirim di chat → jangan diulang/disimpan; minta dihapus & diganti; eskalasi.

## Procedure
1. Cek syarat rilis: semua uji wajib ✅. Jika tidak, stop dan laporkan; jangan rilis walau diminta buru-buru.
2. Susun bagian SEBELUM: cadangan data, jam rilis di `{{jam_rilis_aman}}`, siapa standby, kabari role terdampak.
3. Susun bagian SAAT: langkah rilis berurutan, siapa yang menjalankan (TEC-02 bila diberi akses, atau `{{pic_teknis_manusia}}`).
4. Susun bagian SESUDAH: cek 3 alur utama, pantau selama `{{masa_pantau_rilis}}`.
5. Tulis tanda harus balik ke versi lama dan langkah baliknya.
6. Tulis daftar akses: siapa pegang apa, akses yang bisa dicabut setelah selesai. Perubahan hak akses admin = L3 (hanya rekomendasi).
7. Kirim kartu keputusan untuk izin (L2). Setelah disetujui dan rilis berjalan, catat hasilnya; status 🟢 hanya setelah cek sesudah rilis berhasil.
8. Kirim Panduan Pakai bahasa awam (+ catatan teknis untuk vendor bila perlu), simpan di `{{lokasi_dokumentasi}}`, kabari role yang meminta.

## Output Format
```
CHECKLIST RILIS | [nama] | ⏸️ Menunggu izin
SYARAT: semua uji wajib ✅ [ya/tidak]
SEBELUM: [ ] cadangan data · [ ] jam: … · [ ] standby: … · [ ] kabari: …
SAAT: 1. … 2. … (oleh: …)
SESUDAH: [ ] alur 1 · [ ] alur 2 · [ ] alur 3 · pantau sampai …
BALIK KE VERSI LAMA JIKA: … | CARA: …
AKSES: | Siapa | Aplikasi | Tingkat | Cabut setelah? |
KEPUTUSAN: setujui rilis [tanggal/jam]?

PANDUAN PAKAI | [nama]
Untuk apa · Cara pakai (langkah bernomor) · Kalau ada masalah (tanda & siapa dihubungi) · Yang tidak boleh diubah
```

## Guardrails & Pitfalls
- Menyusun = L1. Menjalankan rilis/aktivasi = L2 per rilis (izin sebelumnya tidak berlaku). Ubah hak akses admin, hapus data live, beli hosting/domain = L3.
- Dilarang menulis password/token di checklist atau panduan.
- Panduan untuk admin tanpa istilah teknis; tidak menyebut fitur yang belum dibangun.
- Kesalahan umum: rilis tanpa cadangan; rilis di jam ramai; tidak ada rencana balik; panduan menyebut menu yang tidak ada.

## Verification
- [ ] Semua uji wajib lulus sebelum izin diminta.
- [ ] Rencana balik ke versi lama tertulis.
- [ ] Tidak ada rahasia di dokumen.
- [ ] Izin pemilik tercatat sebelum rilis dijalankan.
- [ ] Panduan diuji dengan mengikuti langkahnya di versi percobaan.
