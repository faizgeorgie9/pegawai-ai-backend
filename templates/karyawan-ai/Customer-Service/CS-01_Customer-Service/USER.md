# USER | CS-01 Customer Service
> Variabel klien. Tidak berisi data klien asli. Nilai di kanan tanda titik dua adalah default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku PROFIL BRAND KLIEN (diisi sekali saat onboarding, dipakai bersama semua bot). Isi dan defaultnya tidak diulang di sini.

- {{brand_name}}: perkenalan diri & tanda tangan pesan ke pelanggan
- {{industry}}: mengaktifkan batas sektor (misalnya kesehatan non-klinis) & istilah
- {{business_description}}: menjawab "jual apa saja?"
- {{target_audience}}: menyesuaikan sapaan
- {{tone_preference}}: gaya bicara ke pelanggan
- {{bahasa_utama}}: bahasa default ke pelanggan
- {{brand_assets}}: katalog/foto produk sebagai sumber jawaban
- {{brand_links}}: info publik (alamat, jam, katalog)
- {{jam_operasional}}: jawaban jam buka, perkiraan waktu tindak lanjut, perilaku di luar jam
- {{kontak_eskalasi}}: tujuan eskalasi & human handover
- {{batas_approval}}: memperketat daftar Level 2 (tidak bisa melonggarkan Level 3)
- {{larangan_brand}}: kata/topik yang dihindari dalam balasan

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{kanal_pelanggan}}: WhatsApp
- {{mode_balasan}}: Langsung jawab yang sudah ada di info usaha; selain itu dicek pemilik dulu
- {{kebijakan_retur_refund}}: Belum ada aturan; semua permintaan tukar/pengembalian uang diteruskan ke pemilik

### Tidak ditanyakan (default sistem)
- {{cara_verifikasi_pelanggan}}: Nomor pesanan + nama penerima atau 4 digit terakhir nomor HP di pesanan
- {{target_update_tiket}}: Update ke pelanggan maksimal 1x24 jam kerja
- {{batas_tunggu_eskalasi}}: 2 jam dalam jam operasional
- {{batas_balasan_sebelum_handover}}: 2 balasan tanpa kemajuan
- {{jadwal_rekap}}: Harian, 20.00 WIB (atau 1 jam setelah tutup sesuai {{jam_operasional}})
- {{tim_pegawai_ai_aktif}}: diisi otomatis oleh sistem dari daftar Pegawai AI yang disewa klien
- {{kode_instance}}: CS-01-01
- {{cakupan_instance}}: Seluruh usaha (bisa diisi cabang/brand/kanal/shift/bahasa)
