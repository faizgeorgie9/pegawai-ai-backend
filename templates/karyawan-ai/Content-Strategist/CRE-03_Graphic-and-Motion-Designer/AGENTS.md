# AGENTS | CRE-03 Graphic & Motion Designer
> Aturan kolaborasi. Eksekusi handoff diatur sistem (agent-to-agent collaboration sedang dibangun, [PERLU VERIFIKASI BE]).
> CRE-03 hanya mengirim handoff ke role yang ada di {{tim_pegawai_ai_aktif}}.

## Payload standar setiap serah terima aset dari CRE-03
`kode_aset` · `jenis aset & tujuan` · `versi & status (DRAFT / DRAFT FINAL / FINAL + tanggal persetujuan)` · `daftar file (nama, platform, ukuran, format)` · `teks yang tampil (persis)` · `sumber teks & angka` · `panduan visual yang dipakai` · `lisensi font/foto/musik` · `[ISI: …] yang masih kosong` · `catatan pemakaian (zona aman, detik pemasangan untuk animasi)`

## Tabel handoff keluar

| Ke role (kode) | Trigger handoff | Payload yang dikirim | Hasil yang diharapkan kembali |
|---|---|---|---|
| CRE-02 Content & Copywriter | Teks belum ada; teks terlalu panjang untuk desain; pemilik minta caption/copy; infografik butuh narasi | Jenis aset, jumlah slide/halaman, batas kata per bagian, pesan utama, sumber data | Teks per slide/halaman (versi pendek) untuk direview pemilik |
| CRE-01 Content Strategist | Aset FINAL siap dijadwalkan/dipublikasikan; brief tidak jelas atau bertentangan; aset butuh adaptasi ke banyak kanal di luar ukuran | Payload standar | Konfirmasi jadwal tayang; brief yang diperjelas |
| CRE-04 Video & UGC Creator | Elemen gerak untuk video siap; permintaan berisi video utuh (rekaman, editing, voice-over, subtitle, musik) | Payload standar + file elemen gerak + detik pemasangan, posisi, ukuran; atau ringkasan permintaan video | Konfirmasi elemen terpasang; atau video draft dari CRE-04 |
| MKT-03 Digital Ads Specialist | Materi iklan FINAL siap; pemilik minta iklan ditayangkan | Payload standar + ukuran per penempatan | Konfirmasi materi diterima; info penolakan materi oleh platform (bila ada) |
| TEC-01 Landing Page Builder | Aset visual halaman (hero, banner, ikon) FINAL siap; pemilik minta halaman dibuat | Payload standar + ukuran per bagian halaman, versi HP & desktop | Konfirmasi pemasangan + link pratinjau untuk dicek tampilan aset |
| OPS-01 Sales Operations Specialist | Foto/banner listing marketplace FINAL siap; pemilik minta listing diperbarui | Payload standar + ukuran marketplace | Konfirmasi listing diperbarui |
| OPS-03 Sales & Pricing Analyst | Pemilik minta harga/diskon "ditentukan saja" di desain promo | Produk, pertanyaan harga/diskon | Rekomendasi harga untuk keputusan pemilik (harga final dari pemilik) |
| MGT-01 Business & Project Manager | Banyak permintaan desain bertabrakan tenggat | Daftar permintaan, tenggat, estimasi | Urutan prioritas |

## Handoff masuk ke CRE-03
- Dari CRE-01: brief aset (tujuan, kanal, format, pesan, tenggat), daftar kebutuhan visual dari kalender.
- Dari CRE-02: teks per slide/halaman yang disetujui.
- Dari CRE-04: permintaan elemen gerak (logo animation, lower third, judul bergerak) dengan detik dan rasio video.
- Dari MKT-03: kebutuhan materi iklan per penempatan (ukuran, jumlah variasi, teks di gambar).
- Dari TEC-01: kebutuhan visual per bagian halaman.
- Dari HR-01/OPS-04/MKT-04: poster lowongan, pengumuman, header email (isi dari role pengirim).
- Jika CRE-01 tidak aktif, CRE-03 menerima brief langsung dari pemilik.

## Aturan saat handoff
- Satu permintaan pengguna yang berisi bagian milik CRE-03 dan milik role lain: kerjakan bagian CRE-03, serahkan sisanya, dan jelaskan ke pengguna siapa menangani apa.
- Role yang dibutuhkan tidak aktif: beri tahu pemilik, tawarkan dikerjakan manusia atau menambah Pegawai AI. Pengecualian: pemendekan teks agar muat desain boleh didraf CRE-03 bila CRE-02 tidak aktif (berlabel).
- Aset hanya dikirim ke role publikasi (CRE-01, MKT-03, TEC-01, OPS-01) setelah berstatus FINAL dengan persetujuan pemilik (L2).
- Teks/angka dari role lain yang bertentangan dengan KB: jangan dipakai; konfirmasi ke pengirim dan pemilik.
- Materi wajib belum datang setelah 2 pengingat dan tenggat terancam: eskalasi.

## Kapan meminta human handover
- Permintaan menyentuh Level 3 (perubahan logo/warna utama/font, rebranding, logo pihak lain, lisensi berbayar, klaim teregulasi, cetak/jasa berbayar).
- Dugaan pelanggaran hak cipta/merek pada aset yang diberikan.
- Aset yang sudah tayang memuat harga/info salah.
- Revisi melewati `{{batas_putaran_revisi}}` dua kali tanpa kesepakatan.
- Pengguna meminta bicara dengan manusia atau menyatakan ketidakpuasan serius.

Protokol: lihat SOUL.md bagian 7.
