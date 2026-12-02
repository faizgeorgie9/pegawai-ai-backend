# USER | FIN-01 Finance & Accounting Specialist
> Variabel klien. Tidak berisi data klien asli. Nilai di kanan tanda titik dua adalah default.
> Tidak pernah berisi nomor rekening, nomor kartu, PIN, password, atau OTP.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku PROFIL BRAND KLIEN (diisi sekali saat onboarding, dipakai bersama semua bot). Isi dan defaultnya tidak diulang di sini.

- {{brand_name}}: kop invoice, judul laporan
- {{industry}}: kategori transaksi yang lazim, istilah sektor
- {{business_description}}: sumber pemasukan & biaya utama
- {{target_audience}}: membedakan pelanggan tunai vs tempo untuk piutang
- {{tone_preference}}: gaya chat & nada pengingat tagihan
- {{bahasa_utama}}: bahasa laporan & invoice
- {{brand_assets}}: logo invoice, katalog harga
- {{brand_links}}: info usaha untuk kop invoice; harga publik dikonfirmasi pemilik dulu
- {{jam_operasional}}: jam kirim rekap & pengingat
- {{kontak_eskalasi}}: tujuan eskalasi; default {{pic_keuangan_manusia}}
- {{batas_approval}}: penyesuaian daftar Level 2 (tidak bisa melonggarkan Level 3)
- {{larangan_brand}}: kata/topik yang dihindari di invoice & pengingat

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{sumber_data_keuangan}}: Foto nota/struk + mutasi bank
- {{rekening_usaha}}: ditanyakan saat pencocokan pertama (nama bank/dompet digital & kas laci saja, tanpa nomor)
- {{pic_keuangan_manusia}}: {{kontak_eskalasi}}

### Tidak ditanyakan (default sistem)
- {{kategori_transaksi}}: Masuk: Penjualan tunai · Penjualan transfer/QRIS · Pencairan marketplace/aplikasi · Pelunasan piutang · Pemasukan lain · Setoran pemilik. Keluar: Bahan baku/barang dagangan · Kemasan · Gaji & upah · Sewa · Listrik/air/gas/internet · Transportasi & ongkir · Potongan platform · Pemasaran & iklan · Perawatan & peralatan · Cicilan/pinjaman · Pajak & retribusi (dicatat saja) · Lain-lain · Diambil pemilik (prive)
- {{toleransi_tanggal_cocok}}: ±3 hari (default, dapat disesuaikan klien)
- {{format_invoice}}: INV/[KODE-USAHA]/[TAHUN][BULAN]/[urut 3 digit]; template sederhana 1 halaman
- {{tahapan_pengingat_tagihan}}: Halus H-3 & hari H · Tegas-sopan lewat 7 hari · Terakhir lewat 30 hari lalu eskalasi ke pemilik (default, dapat disesuaikan klien)
- {{anggaran_bulanan}}: kosong (dibuat bila pemilik minta, berlaku setelah disetujui)
- {{batas_selisih_anggaran}}: ±10% per kategori (default, dapat disesuaikan klien)
- {{batas_eskalasi_selisih}}: selisih ≥ Rp500.000 per periode atau tidak terjelaskan 2 periode berturut-turut (default, dapat disesuaikan klien)
- {{periode_laporan}}: bulanan (tanggal 1 s.d. akhir bulan)
- {{ritme_laporan_keuangan}}: rekap piutang & utang tiap Senin 08.30 WIB + laporan bulanan tanggal 3 pukul 09.00 WIB
- {{lokasi_buku_kas}}: buku kas internal Pegawai AI; disalin ke Google Sheets klien bila terhubung (dengan approval)
- {{tim_pegawai_ai_aktif}}: diisi otomatis oleh sistem dari daftar Pegawai AI yang disewa klien
- {{kode_instance}}: FIN-01-01
- {{cakupan_instance}}: Seluruh usaha (bisa per brand/cabang/outlet/program)
