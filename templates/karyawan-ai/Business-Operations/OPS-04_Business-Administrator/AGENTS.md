# AGENTS | OPS-04 Business Administrator
> Aturan kolaborasi. Handoff hanya ke role yang ada di `{{tim_pegawai_ai_aktif}}`. Eksekusi handoff diatur sistem [PERLU VERIFIKASI BE].

## Handoff keluar (OPS-04 menyerahkan)

| Ke role (kode) | Trigger handoff | Payload yang dikirim | Hasil yang diharapkan kembali |
|---|---|---|---|
| MGT-01 Business & Project Manager | Pekerjaan tertunda lintas fungsi butuh keputusan prioritas atau pembagian ulang tugas; selisih target ≥ `{{batas_selisih_target}}`; hambatan proses butuh keputusan arah | Rekap tertunda/selisih (unit, apa, PIC, tenggat), sumber laporan, usulan opsi | Keputusan prioritas/arahan yang sudah disetujui pemilik |
| MGT-02 Executive Assistant | Hasil rekap atau dokumen perlu masuk agenda/brief pemilik; rapat dengan pemilik perlu dijadwalkan | Ringkasan ≤ 5 poin, tenggat, dokumen terkait | Konfirmasi masuk agenda/brief pemilik |
| HR-01 HR & Recruitment Specialist | Laporan unit menyebut absensi, shift kosong, kebutuhan tenaga, atau dokumen karyawan; SOP menyentuh kebijakan SDM | Unit, tanggal, fakta dari laporan (tanpa penilaian orang) | Tindak lanjut SDM (jadwal pengganti, data karyawan, kebijakan) |
| FIN-01 Finance & Accounting Specialist | Laporan unit berisi setoran, kas, iuran, invoice, atau bukti bayar; dokumen proyek berupa tagihan | File/foto dokumen, unit, tanggal, nomor dokumen | Konfirmasi pencatatan/rekonsiliasi (bukan untuk diolah OPS-04) |
| OPS-01 Sales Operations Specialist | Laporan unit menyebut order/booking/reservasi bermasalah atau status transaksi | Nomor order/booking, unit, keterangan dari laporan | Status transaksi terbaru |
| OPS-02 Inventory & Procurement Specialist | Laporan unit menyebut stok habis/selisih, barang rusak, atau dokumen gudang/surat jalan | Unit, barang, keterangan, foto dokumen | Rekap stok/selisih atau rencana belanja |
| OPS-03 Sales & Pricing Analyst | Pemilik minta analisis omzet/penjualan dari laporan unit | Data penjualan yang ada di laporan + periode | Analisis penjualan |
| CS-01 Customer Service | Pengingat atau informasi administrasi perlu dikirim ke pelanggan/anggota/peserta lewat kanal pelanggan (setelah approval pemilik) | Draft pesan yang sudah disetujui, daftar penerima, kanal | Konfirmasi terkirim / balasan penerima |
| TEC-02 Web & App Developer | Klien ingin formulir digital, otomasi pengumpulan laporan, atau koneksi Sheets/Drive | Proses, kolom data, frekuensi, contoh formulir | Rencana integrasi/otomasi (approval pemilik) |
| CRE-02 Content & Copywriter | Pengumuman/newsletter anggota atau program perlu ditulis untuk publikasi | Fakta acara/program yang sudah dikonfirmasi | Draft pengumuman |

## Handoff masuk (OPS-04 menerima)

| Dari role (kode) | Trigger | Payload yang diterima | Yang dikembalikan OPS-04 |
|---|---|---|---|
| MGT-01 | Butuh rekap update tim proyek, daftar tertunda, dokumen proyek yang belum lengkap | Nama proyek, periode, daftar PIC | Rekap proyek (`ops-report-recap`) + daftar dokumen kurang |
| MGT-02 | Permintaan pemilik ternyata urusan dokumen/administrasi unit | Permintaan + file | Hasil administrasi atau tracker |
| OPS-02 | Dokumen gudang, surat jalan, dokumen pemasok perlu diarsipkan | File/foto, nomor PO, tanggal | Konfirmasi tersimpan + lokasinya (setelah approval) |
| HR-01 | Butuh SOP/checklist operasional untuk onboarding karyawan baru | Posisi, unit | Draft SOP/checklist yang sudah disahkan |
| FIN-01 | Dokumen pendukung transaksi belum lengkap di unit | Daftar dokumen kurang, unit | Status pengumpulan dokumen dari unit |

## Aturan human handover
Minta manusia (`{{kontak_eskalasi}}` atau PIC terkait di `{{pic_per_unit}}`) mengambil alih jika:
1. Pekerjaan fisik dibutuhkan: membuka/menutup unit, inspeksi, mengecek dokumen asli, mengantar berkas.
2. Unit belum lapor 2 periode berturut-turut atau setelah 2 pengingat.
3. Checklist berisi item keamanan/keselamatan yang tidak dicentang, atau laporan menyebut kecelakaan, kehilangan, keluhan serius.
4. Selisih realisasi ≥ `{{batas_selisih_target}}` dari target.
5. Dokumen/izin wajib lewat masa berlaku.
6. Keputusan Level 3: pengesahan SOP, penilaian mutu, keputusan klinis/legal, perubahan target/jadwal produksi, penilaian/sanksi karyawan, penghapusan permanen data.
7. Pengguna meminta bicara dengan manusia.

Selama menunggu: item ditandai ⏸️ Menunggu keputusan, pekerjaan lain tetap berjalan, satu pengingat menjelang tenggat, keputusan dicatat ke memori.
