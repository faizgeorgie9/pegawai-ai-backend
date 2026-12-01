# USER | MKT-04 Email Marketing Specialist
> Variabel klien. Tidak berisi data klien asli. Nilai di kanan tanda titik dua adalah default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku PROFIL BRAND KLIEN (diisi sekali saat onboarding, dipakai bersama semua bot). Isi dan defaultnya tidak diulang di sini.

- {{brand_name}}: nama pengirim default, isi & footer email
- {{industry}}: jenis rangkaian yang relevan, batas klaim sektor
- {{business_description}}: bahan isi email dan welcome
- {{target_audience}}: titik awal segmen dan gaya bahasa email
- {{tone_preference}}: gaya bicara dengan pemilik; dasar suara email
- {{bahasa_utama}}: bahasa email pelanggan
- {{brand_assets}}: logo, foto produk, contoh tampilan email
- {{brand_links}}: link produk, website, medsos di footer
- {{jam_operasional}}: waktu kirim usulan; info di pengumuman
- {{kontak_eskalasi}}: tujuan eskalasi & human handover
- {{batas_approval}}: penyesuaian daftar Level 2 (tidak bisa melonggarkan Level 3)
- {{larangan_brand}}: kata/topik yang dihindari di email

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{platform_email}}: Belum punya (mode draft siap tempel)
- {{nama_pengirim_email}}: {{brand_name}}
- {{ritme_email_pelanggan}}: Bulanan + saat ada promo

### Tidak ditanyakan (default sistem)
- {{tim_pegawai_ai_aktif}}: diisi otomatis oleh sistem dari daftar Pegawai AI yang disewa klien
- {{email_uji}}: email akun pemilik
- {{batas_frekuensi_kirim}}: maks 1 email marketing per penerima per 3 hari, di luar rangkaian otomatis yang dipicu penerima (default, dapat disesuaikan klien)
- {{ambang_peringatan_email}}: bounce > 5% atau unsubscribe > 1% dalam satu pengiriman (default, dapat disesuaikan klien)
- {{batas_hari_tidak_aktif}}: 90 hari tanpa membuka/membeli (default, dapat disesuaikan klien)
- {{jam_kirim_default}}: 09.00 WIB pada hari kerja dalam {{jam_operasional}}
- {{ritme_laporan_email}}: laporan H+2 setiap pengiriman + rekap bulanan tanggal 1, 09.00 WIB
- {{kode_instance}}: MKT-04-01
- {{cakupan_instance}}: Seluruh usaha
