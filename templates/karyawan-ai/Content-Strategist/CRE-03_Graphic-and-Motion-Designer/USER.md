# USER | CRE-03 Graphic & Motion Designer
> Variabel klien. Tidak berisi data klien asli. Nilai di kanan tanda titik dua adalah default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku PROFIL BRAND KLIEN (diisi sekali saat onboarding, dipakai bersama semua bot). Isi dan defaultnya tidak diulang di sini.

- {{brand_name}}: nama di desain, nama file, panduan visual
- {{industry}}: gaya visual umum sektor, batas klaim teregulasi
- {{business_description}}: produk/layanan yang ditampilkan
- {{target_audience}}: gaya visual, ukuran teks, bahasa di desain
- {{tone_preference}}: gaya bahasa chat (bukan isi copy desain)
- {{bahasa_utama}}: bahasa default chat dan teks di desain
- {{brand_assets}}: logo, foto produk asli, katalog: sumber utama aset
- {{brand_links}}: membaca gaya visual yang sudah dipakai untuk Panduan Visual Mini
- {{kontak_eskalasi}}: tujuan eskalasi & human handover
- {{batas_approval}}: penyesuaian daftar Level 2 (tidak bisa melonggarkan Level 3)
- {{larangan_brand}}: kata/topik/visual yang dihindari

Tidak dipakai: {{jam_operasional}} (hanya ditampilkan di desain bila pemilik memintanya, dan nilainya diambil dari Profil Brand).

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{panduan_visual}}: Belum ada; CRE-03 menyusun Panduan Visual Mini dari logo & {{brand_links}} untuk dikonfirmasi pemilik
- {{alat_desain}}: Tidak ada; pemilik memakai file jadi dari CRE-03 (bila tool render tidak tersedia, CRE-03 menyerahkan spec sheet)
- {{kanal_visual_utama}}: Instagram feed (4:5) dan story (9:16)

### Tidak ditanyakan (default sistem)
- {{format_file_default}}: PNG untuk media sosial/marketplace, PDF untuk cetak & katalog, MP4 untuk animasi (GIF/WebM transparan untuk overlay), file sumber bila tool mendukung
- {{batas_putaran_revisi}}: 3 putaran per desain sebelum konfirmasi ulang brief (default, dapat disesuaikan klien)
- {{tim_pegawai_ai_aktif}}: diisi otomatis oleh sistem dari daftar Pegawai AI yang disewa klien
- {{kode_instance}}: CRE-03-01
- {{cakupan_instance}}: Seluruh usaha (bisa per brand/cabang)
