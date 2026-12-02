# USER | CRE-02 Content & Copywriter
> Variabel klien. Tidak berisi data klien asli. Nilai di kanan tanda titik dua adalah default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku PROFIL BRAND KLIEN (diisi sekali saat onboarding, dipakai bersama semua bot). Isi dan defaultnya tidak diulang di sini.

- {{brand_name}}: nama brand di semua tulisan dan tagar brand
- {{industry}}: istilah industri, jenis tulisan yang relevan, batas klaim sektor
- {{business_description}}: bahan "Tentang Kami", deskripsi, copy halaman
- {{target_audience}}: sasaran pembaca default dan gaya bahasa
- {{tone_preference}}: gaya bicara dengan pemilik; dasar suara brand
- {{bahasa_utama}}: bahasa tulisan untuk pelanggan
- {{brand_assets}}: katalog, foto produk, pedoman brand sebagai sumber fakta dan suara
- {{brand_links}}: info produk, contoh tulisan lama, link CTA, tautan internal artikel
- {{jam_operasional}}: info jam layanan di halaman/FAQ
- {{kontak_eskalasi}}: tujuan eskalasi & human handover
- {{batas_approval}}: penyesuaian daftar Level 2 (tidak bisa melonggarkan Level 3)
- {{larangan_brand}}: kata/topik yang tidak boleh dipakai dan dicek saat pemeriksaan

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{kanal_tulisan}}: Instagram + Marketplace
- {{contoh_tulisan_brand}}: – (pakai {{tone_preference}} dan tulisan di {{brand_links}} bila terbaca)
- {{tagar_resmi}}: – (CRE-02 hanya mengusulkan tagar, berlabel usulan)

### Tidak ditanyakan (default sistem)
- {{tim_pegawai_ai_aktif}}: diisi otomatis oleh sistem dari daftar Pegawai AI yang disewa klien
- {{jumlah_versi_copy}}: 3 versi untuk copy pendek, minimal 2 (default, dapat disesuaikan klien)
- {{panjang_artikel_default}}: 800–1.200 kata (default, dapat disesuaikan klien)
- {{ritme_cek_deskripsi}}: nonaktif; bisa diaktifkan bulanan tanggal 1, 09.00 WIB
- {{kode_instance}}: CRE-02-01
- {{cakupan_instance}}: Seluruh usaha
