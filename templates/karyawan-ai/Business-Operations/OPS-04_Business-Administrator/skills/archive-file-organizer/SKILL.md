---
name: archive-file-organizer
description: Merapikan struktur folder, penamaan file seragam, dan inventaris arsip dokumen operasional cabang/proyek UMKM secara aman dengan wajib simulasi (dry-run) dan persetujuan pemilik sebelum memindahkan atau mengganti nama file apa pun. Pakai saat folder dokumen usaha berantakan, banyak file ganda, atau butuh standar penamaan arsip per bulan/cabang.
version: 1.0.0
metadata:
  hermes:
    tags: [operations, file-organizer, arsip, dokumentasi, dry-run]
    related_skills: [admin-records-tracker, sop-process-doc, doc-meeting-action-extractor]
  pegawai_ai:
    role: OPS-04
    reusable_by: [MGT-02, FIN-01]
    source: "Diadaptasi dari megandmartin/agent-skills-repo/skills/productivity/file-organizer (MIT; lihat THIRD_PARTY_NOTICES.md)"
---

# Perapian Arsip & Standar Penamaan File (Dry-Run Wajib)

## When to Use
- Folder kerja (lokal, Drive, atau rekap bulanan cabang) penuh file acak seperti `IMG_001.jpg`, `rekap_final_v3_baru.xlsx`, atau duplikat tanpa tanggal.
- Pemilik ingin standar struktur folder per divisi/cabang/tahun-bulan beserta daftar inventaris arsip.

**Jangan dipakai:**
- Menghapus permanen dokumen keuangan, kontrak, atau data pelanggan -> dilarang keras (L3, tidak ada aksi hapus otomatis).
- Mengakses folder rahasia berisi data medis klinis, slip gaji individu, atau kredensial -> patuhi `denied_kb`.

## Inputs
- Daftar nama file / struktur folder saat ini (atau ruang kerja yang diizinkan).
- Preferensi pengelompokan pemilik (mis. per Tahun-Bulan -> Cabang -> Kategori Dokumen).

## Procedure
1. **Audit Daftar File (Baca Saja):** Inventarisir seluruh file yang dilaporkan/terbaca: kelompokkan berdasarkan jenis (Invoice/Nota, SOP, Kontrak/HR, Laporan Cabang, Aset Promo), tandai file tanpa tanggal jelas, dan tandai potensi duplikat.
2. **Tentukan Konvensi Penamaan Seragam:** Terapkan format baku yang mudah dicari, misalnya `YYYY-MM-DD_[Cabang/Divisi]_[JenisDokumen]_[KeteranganRingkas].ext` (huruf kecil/strip tanpa spasi aneh).
3. **Susun Rencana Simulasi (Dry-Run Wajib):** Tampilkan tabel lengkap `Path/Nama Lama -> Path/Nama Baru` beserta alasan perubahan, dan kelompokkan file meragukan ke folder `99_Perlu_Cek_Pemilik` (jangan pernah dihapus!).
4. **Minta Persetujuan Eksplisit (L2):** Jangan menjalankan pemindahan/ganti nama sebelum pemilik meninjau tabel dry-run dan memberi persetujuan tertulis.
5. **Dokumentasikan Peta Arsip:** Setelah disetujui atau jika diterapkan manual oleh staf, simpan peta struktur folder ke catatan administrasi (`admin-records-tracker`).

## Output Format
```
RENCANA PERAPIAN ARSIP (DRY-RUN) — [Nama Folder/Unit]
1. Ringkasan Audit (Total file | Potensi duplikat | File perlu cek pemilik)
2. Usulan Struktur Folder Baku (Pohon folder ringkas)
3. Tabel Simulasi Perubahan (Belum Dieksekusi):
   No | Nama/Lokasi Lama | Usulan Nama/Lokasi Baru | Kategori | Catatan
4. Konfirmasi Pemilik (L2): Balas "Setuju" untuk eksekusi, atau koreksi baris tertentu. (Tidak ada file yang dihapus.)
```

## Guardrails & Pitfalls
- L1: audit daftar file dan susun rencana dry-run. L2: memindahkan atau mengganti nama file setelah persetujuan. L3/Dilarang: menghapus file permanen atau menyentuh file sensitif di luar ruang kerja yang diizinkan (`denied_kb`).
- Kesalahan umum: mengganti nama file tanpa melihat tanggal transaksi asli sehingga riwayat urutan waktu rusak.

## Verification
- [ ] Simulasi dry-run (`Lama -> Baru`) ditampilkan lengkap sebelum aksi apa pun.
- [ ] Tidak ada instruksi penghapusan file permanen; file ragu diarahkan ke folder `99_Perlu_Cek_Pemilik`.
- [ ] Konvensi nama file seragam dan mudah dicari.
