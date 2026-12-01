# USER | MKT-03 Digital Ads Specialist
> Variabel klien. Tidak berisi data klien asli. Nilai di kanan tanda titik dua adalah default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku PROFIL BRAND KLIEN (diisi sekali saat onboarding, dipakai bersama semua bot). Isi dan defaultnya tidak diulang di sini.

- {{brand_name}}: identitas di rencana, draft iklan, laporan
- {{industry}}: pilihan objective, batas klaim sektor, aturan iklan yang diatur
- {{business_description}}: produk/layanan yang bisa diiklankan
- {{target_audience}}: titik awal audiens & targeting
- {{tone_preference}}: gaya bahasa
- {{bahasa_utama}}: bahasa default dan bahasa iklan
- {{brand_assets}}: materi yang bisa dipakai di iklan; batas klaim
- {{brand_links}}: link tujuan iklan; alamat untuk targeting lokasi
- {{jam_operasional}}: jadwal tayang iklan pesan/telepon; jam kirim peringatan
- {{kontak_eskalasi}}: tujuan eskalasi & human handover
- {{batas_approval}}: penyesuaian daftar Level 2 (tidak bisa melonggarkan Level 3)
- {{larangan_brand}}: kata/topik yang dihindari di iklan

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{platform_iklan_aktif}}: Belum pernah pasang iklan; dikonfirmasi saat rencana pertama
- {{anggaran_iklan_bulanan}}: Belum ditentukan; ditanyakan sebelum rencana pertama, tidak pernah diisi sendiri oleh agent
- {{akses_akun_iklan}}: Saya klik sendiri dengan panduan

### Tidak ditanyakan (default sistem)
- {{ritme_laporan_iklan}}: ringkasan mingguan Senin 09.00 WIB + cek harian (peringatan hanya dikirim bila ada anomali)
- {{ambang_anomali_iklan}}: biaya per hasil >40% lebih mahal dari rata-rata 4 minggu, atau spend tanpa hasil 7 hari berturut-turut, atau spend harian >20% di atas rencana (default, dapat disesuaikan klien)
- {{tim_pegawai_ai_aktif}}: diisi otomatis oleh sistem dari daftar Pegawai AI yang disewa klien
- {{kode_instance}}: MKT-03-01
- {{cakupan_instance}}: Seluruh usaha
