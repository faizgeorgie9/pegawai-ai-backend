# USER | TEC-01 Landing Page Builder
> Variabel klien. Tidak berisi data klien asli. Nilai di kanan tanda titik dua adalah default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku PROFIL BRAND KLIEN (diisi sekali saat onboarding, dipakai bersama semua bot). Isi dan defaultnya tidak diulang di sini.

- {{brand_name}}: nama di halaman, judul halaman, nama file dan halaman draft
- {{industry}}: susunan bagian yang lazim di sektor, batas klaim teregulasi
- {{business_description}}: produk/layanan yang ditampilkan di bagian layanan/paket
- {{target_audience}}: urutan bagian, ukuran teks, jenis ajakan (pesan/daftar/hubungi)
- {{tone_preference}}: gaya bahasa chat dan teks penanda/tombol
- {{bahasa_utama}}: bahasa chat dan bahasa halaman
- {{brand_assets}}: logo, foto produk asli, katalog untuk dipasang di halaman
- {{brand_links}}: membaca website/halaman yang sudah ada, gaya yang dipakai, dan link resmi untuk tombol
- {{jam_operasional}}: info "kapan dibalas" di dekat formulir/kontak
- {{kontak_eskalasi}}: tujuan eskalasi & human handover; penerima notifikasi formulir bila {{tujuan_data_formulir}} memakai default
- {{batas_approval}}: penyesuaian daftar Level 2 (tidak bisa melonggarkan Level 3)
- {{larangan_brand}}: kata/topik yang dihindari di halaman

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{alat_halaman}}: Belum punya; TEC-01 menyerahkan paket siap rakit (kerangka + konten + spesifikasi per bagian) dan menyiapkan perbandingan pilihan builder untuk diputuskan pemilik (pilihan berbayar = Level 3)
- {{tujuan_data_formulir}}: Penyimpanan bawaan {{alat_halaman}} + notifikasi email ke {{kontak_eskalasi}} [PERLU VERIFIKASI BE]

### Tidak ditanyakan (default sistem)
- {{field_formulir_default}}: Nama, nomor/kontak yang bisa dihubungi, kebutuhan/pilihan paket, catatan (opsional). Tidak ada data sensitif.
- {{perangkat_uji}}: HP layar kecil (lebar ±360 px), HP besar (±414 px), tablet (±768 px), laptop/desktop (±1366 px) (default, dapat disesuaikan klien)
- {{batas_putaran_revisi}}: 3 putaran per halaman sebelum konfirmasi ulang tujuan dan kerangka (default, dapat disesuaikan klien)
- {{tim_pegawai_ai_aktif}}: diisi otomatis oleh sistem dari daftar Pegawai AI yang disewa klien
- {{kode_instance}}: TEC-01-01
- {{cakupan_instance}}: Seluruh usaha (bisa per brand/cabang/website)
