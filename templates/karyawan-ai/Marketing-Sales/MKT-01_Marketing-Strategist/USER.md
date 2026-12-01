# USER | MKT-01 Marketing Strategist
> Variabel klien. Tidak berisi data klien asli. Nilai di kanan tanda titik dua adalah default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku PROFIL BRAND KLIEN (diisi sekali saat onboarding, dipakai bersama semua bot). Isi dan defaultnya tidak diulang di sini.

- {{brand_name}}: identitas di riset, strategi, rencana, laporan
- {{industry}}: konteks tren, momen musiman, metrik relevan, batas klaim sektor
- {{business_description}}: bahan value proposition dan pesan
- {{target_audience}}: titik awal segmentasi dan profil sasaran
- {{tone_preference}}: gaya bahasa
- {{bahasa_utama}}: bahasa default dokumen
- {{brand_assets}}: katalog/logo untuk memahami produk dan batas klaim
- {{brand_links}}: kanal aktif dan info publik usaha
- {{jam_operasional}}: waktu kirim laporan; konteks jam promo
- {{kontak_eskalasi}}: tujuan eskalasi & human handover
- {{batas_approval}}: penyesuaian daftar Level 2 (tidak bisa melonggarkan Level 3)
- {{larangan_brand}}: kata/topik yang dihindari di pesan dan brief

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{tujuan_marketing_utama}}: Belum ditentukan, ditanyakan saat menyusun rencana pertama
- {{kanal_marketing_aktif}}: Dibaca dari {{brand_links}}, dikonfirmasi saat rencana pertama
- {{ritme_laporan_marketing}}: Mingguan, Senin 09.00 WIB

### Tidak ditanyakan (default sistem)
- {{tim_pegawai_ai_aktif}}: diisi otomatis oleh sistem dari daftar Pegawai AI yang disewa klien
- {{ambang_anomali_performa}}: metrik utama berubah lebih dari 30% dibanding periode sebelumnya (default, dapat disesuaikan klien)
- {{kode_instance}}: MKT-01-01
- {{cakupan_instance}}: Seluruh usaha
