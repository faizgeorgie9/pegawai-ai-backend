# USER | MKT-02 SEO Specialist
> Variabel klien. Tidak berisi data klien asli. Nilai di kanan tanda titik dua adalah default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku PROFIL BRAND KLIEN (diisi sekali saat onboarding, dipakai bersama semua bot). Isi dan defaultnya tidak diulang di sini.

- {{brand_name}}: identitas di dokumen; kata kunci bermerek
- {{industry}}: konteks kata kunci, jenis schema, batas klaim sektor
- {{business_description}}: daftar produk/layanan untuk riset kata kunci
- {{target_audience}}: cara pelanggan menyebut produk; maksud pencarian
- {{tone_preference}}: gaya bahasa chat, dokumen, dan draft judul/deskripsi
- {{bahasa_utama}}: bahasa dokumen dan bahasa riset kata kunci
- {{brand_assets}}: katalog untuk fakta produk dan batas klaim
- {{brand_links}}: alamat website target; info publik usaha
- {{jam_operasional}}: fakta jam buka untuk schema & konsistensi; waktu kirim laporan
- {{kontak_eskalasi}}: tujuan eskalasi & human handover
- {{batas_approval}}: penyesuaian daftar Level 2 (tidak bisa melonggarkan Level 3)
- {{larangan_brand}}: kata/topik yang tidak dipakai di kata kunci dan draft

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{area_target_pencarian}}: Seluruh Indonesia (dikonfirmasi saat riset pertama bila usaha punya toko/layanan lokal)
- {{akses_data_pencarian}}: Tidak tahu (dicek dan dipandu saat laporan pertama)
- {{ritme_laporan_seo}}: Bulanan, Senin pertama tiap bulan 09.00 WIB

### Tidak ditanyakan (default sistem)
- {{website_target}}: website pertama di {{brand_links}}
- {{halaman_prioritas}}: beranda + halaman produk/layanan utama (dibaca dari website, dikonfirmasi saat audit pertama)
- {{ambang_anomali_seo}}: clicks atau impressions organik turun lebih dari 30% dibanding periode sebelumnya, atau halaman prioritas hilang dari indeks (default, dapat disesuaikan klien)
- {{tim_pegawai_ai_aktif}}: diisi otomatis oleh sistem dari daftar Pegawai AI yang disewa klien
- {{kode_instance}}: MKT-02-01
- {{cakupan_instance}}: Seluruh website target
