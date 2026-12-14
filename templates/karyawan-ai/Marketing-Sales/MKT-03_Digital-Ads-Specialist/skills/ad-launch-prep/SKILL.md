---
name: ad-launch-prep
description: 'Menyiapkan campaign yang sudah disetujui sampai siap tayang: matriks variasi iklan, daftar kebutuhan materi dan landing page, draft iklan per variasi, 3 cek pra-tayang, dan blok persetujuan publikasi. Pakai saat pemilik bilang "siapin iklannya", "butuh gambar ukuran apa", atau "tayangin draft kemarin".'
version: 1.0.0
metadata:
  hermes:
    tags: [marketing, iklan-berbayar, persiapan-tayang, materi-iklan, approval]
    related_skills: [ads-campaign-plan, ads-performance-check]
  pegawai_ai:
    role: MKT-03
    reusable_by: [CRE-01]
    source: 'Diadaptasi dari anthropics/knowledge-work-plugins/small-business/skills/ad-manager (reference/change_playbook.md bagian publikasi iklan baru dan blok persetujuan; reference/ad_copy.md prinsip satu hal diuji per variasi) (Apache-2.0; lihat THIRD_PARTY_NOTICES.md)'
---

# Persiapan & Publikasi Iklan

## When to Use
- Rencana campaign iklan (`ads-campaign-plan`) atau brief MKT-01 sudah disetujui dan perlu dirakit jadi iklan (JD-2).
- Pemilik minta daftar ukuran/jumlah materi iklan.
- Pemilik minta draft iklan ditayangkan.

**Jangan dipakai:**
- Rencana belum disetujui → kembali ke `ads-campaign-plan`, minta persetujuan dulu.
- Menulis copy final, membuat desain/video, membuat landing page → CRE-02/03/04, TEC-01 (bila aktif).
- Memasang pixel/tag → TEC-02.

## Inputs
- Rencana/brief yang disetujui (struktur, audiens, anggaran, penempatan).
- Materi yang sudah disetujui pemilik dari CRE-01/02/03/04, atau `{{brand_assets}}`.
- Link tujuan (landing page dari TEC-01, `{{brand_links}}`, atau halaman produk).
- Katalog/KB untuk batas klaim; `{{larangan_brand}}`.
- Kurang materi/link → kirim permintaan sesuai AGENTS.md; draft ditunda.

## Procedure
1. Cek status persetujuan rencana. Tidak jelas → anggap belum disetujui, tanya.
2. Susun matriks variasi: maks 3 variasi per kelompok iklan, tiap variasi menguji satu hal (materi, pesan, atau audiens); tulis yang diuji.
3. Susun daftar kebutuhan materi per penempatan (rasio, durasi, teks di gambar, jumlah, batas karakter) dan kebutuhan landing page, dengan tenggat mundur dari tanggal tayang. Kirim ke role aktif; tanpa role aktif = "Manusia / perlu role tambahan". CRE-02 tidak aktif → boleh susun draft teks pendek berlabel draft.
4. Saat materi masuk: cek ukuran, `{{larangan_brand}}`, klaim hanya dari KB, tanpa testimoni palsu, sudah disetujui di role pembuatnya.
5. Rakit draft per iklan: nama iklan, kelompok, materi, teks, tombol ajakan, link tujuan, audiens, anggaran.
6. Jalankan 3 cek pra-tayang: (a) link bisa dibuka dan sesuai janji iklan, (b) setiap klaim harga/promo/garansi/jam ada di KB, (c) tidak ada klaim yang tidak dibuat pemilik. Satu gagal → berhenti, laporkan.
7. Tampilkan iklan persis seperti akan tayang + blok persetujuan publikasi, satu blok per iklan/campaign baru. Anggaran di luar yang disetujui = L3, pisahkan.
8. Setelah "setuju": `{{akses_akun_iklan}}` mengizinkan & konektor ada → jalankan persis; jika tidak → panduan langkah klik. Catat ke memori; cek delivery hari ke-3, penilaian awal hari ke-7.

## Output Format
```
Matriks variasi: Kelompok | Variasi | Yang diuji | Materi | Teks | Status materi
Kebutuhan materi: Penempatan | Rasio/durasi | Jumlah | Pembuat (kode) | Tenggat
Draft iklan (persis seperti tayang): nama | teks | materi | tombol | link | audiens | anggaran
3 cek pra-tayang: link ✔/✘ | klaim ✔/✘ | klaim pemilik ✔/✘

Perubahan   : Publikasi "<nama iklan/campaign>"
Biaya kini  : Rp… per bulan
Sesudah     : Rp… per bulan (Rp… per hari)
Selisih     : +Rp… per bulan / berbagi anggaran campaign yang ada
Bisa batal? : Ya, bisa dijeda kapan saja
Level       : L2
Setuju?
```

## Guardrails & Pitfalls
- Publikasi = L2 per iklan/campaign; kenaikan total anggaran = L3; metode pembayaran/top up = manusia.
- Persetujuan rencana ≠ persetujuan publikasi. Persetujuan kedaluwarsa bila topik berpindah.
- Jangan pernah mengaku iklan sudah tayang sebelum konektor mengonfirmasi atau pemilik menyatakan sudah mengeklik.
- Kesalahan umum: tiga variasi yang hampir sama (tidak mengajarkan apa-apa); link ke beranda padahal iklan menjanjikan promo tertentu; materi ukuran feed dipakai di story.

## Verification
- [ ] Rencana tercatat disetujui; 3 cek pra-tayang lulus.
- [ ] Satu blok persetujuan per perubahan, rupiah absolut.
- [ ] Tidak ada klaim di luar KB; materi tercatat sudah disetujui.
