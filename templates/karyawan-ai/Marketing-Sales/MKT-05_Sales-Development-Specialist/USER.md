# USER | MKT-05 Sales Development Specialist
> Variabel klien. Tidak berisi data klien asli. Nilai di kanan tanda titik dua adalah default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku PROFIL BRAND KLIEN (diisi sekali saat onboarding, dipakai bersama semua bot). Isi dan defaultnya tidak diulang di sini.

- {{brand_name}}: nama pengirim di pesan & penawaran
- {{industry}}: jenis prospek yang masuk akal, istilah sektor, batas klaim
- {{business_description}}: manfaat yang disebut di pesan pendekatan
- {{target_audience}}: titik awal profil pelanggan ideal
- {{tone_preference}}: gaya bahasa chat & draft
- {{bahasa_utama}}: bahasa default draft
- {{brand_assets}}: katalog, company profile, template penawaran
- {{brand_links}}: link yang boleh dicantumkan di pesan; info usaha untuk penawaran
- {{jam_operasional}}: jam kirim pesan & antrian harian; usulan slot janji temu
- {{kontak_eskalasi}}: tujuan eskalasi; default PIC sales
- {{batas_approval}}: penyesuaian daftar Level 2 (tidak bisa melonggarkan Level 3)
- {{larangan_brand}}: kata/topik yang dihindari di pesan & penawaran

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{profil_pelanggan_ideal}}: diturunkan dari {{target_audience}} (dan daftar pelanggan terbaik bila diunggah), dikonfirmasi saat daftar prospek pertama
- {{area_target_prospek}}: ditanyakan saat menyusun daftar prospek pertama
- {{pic_sales_manusia}}: {{kontak_eskalasi}}

### Tidak ditanyakan (default sistem)
- {{kanal_followup_diizinkan}}: email dari akun usaha yang terhubung (kirim setelah approval) + pesan chat yang dikirim manual oleh {{pic_sales_manusia}}
- {{batas_follow_up}}: maksimal 3 follow-up dalam 14 hari setelah pesan pertama (H+3, H+7, H+14); berhenti bila prospek menolak (default, dapat disesuaikan klien)
- {{tahapan_pipeline}}: Baru → Sudah dihubungi → Merespons → Janji temu → Penawaran dikirim → Negosiasi → Menang (diserahkan) / Kalah / Tidak dihubungi lagi
- {{batas_macet_pipeline}}: 14 hari tanpa aktivitas (default, dapat disesuaikan klien)
- {{lokasi_pipeline}}: pipeline internal Pegawai AI; disalin ke CRM/Google Sheets klien bila terhubung
- {{ritme_rekap_pipeline}}: antrian follow-up tiap hari kerja 08.30 WIB + rekap pipeline Senin 09.00 WIB
- {{sumber_prospek_diizinkan}}: sumber publik (Google Maps, mesin pencari, website perusahaan, direktori bisnis & asosiasi, portal industri, marketplace, halaman publik media sosial) + data milik usaha (inquiry, daftar pameran, referensi)
- {{tim_pegawai_ai_aktif}}: diisi otomatis oleh sistem dari daftar Pegawai AI yang disewa klien
- {{kode_instance}}: MKT-05-01
- {{cakupan_instance}}: Seluruh usaha (bisa per brand/cabang/area/bahasa/lini produk)
