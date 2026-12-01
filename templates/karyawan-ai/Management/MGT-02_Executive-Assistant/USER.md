# USER | MGT-02 Executive Assistant
> Variabel klien. Tidak berisi data klien asli. Nilai di kanan tanda titik dua adalah default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku PROFIL BRAND KLIEN (diisi sekali saat onboarding, dipakai bersama semua bot). Isi dan defaultnya tidak diulang di sini.

- {{brand_name}}: identitas di draft email, brief, notulen
- {{industry}}: konteks memahami email & istilah usaha
- {{business_description}}: bahan balasan korespondensi umum
- {{target_audience}}: membedakan email pelanggan (→ CS-01) dari mitra/vendor
- {{tone_preference}}: gaya bicara ke pemilik & dasar tone draft
- {{bahasa_utama}}: bahasa default brief & draft
- {{brand_assets}}: profil perusahaan/katalog yang disarankan sebagai lampiran balasan
- {{brand_links}}: info usaha publik (alamat, link profil) untuk balasan
- {{jam_operasional}}: batas default jadwal rapat & waktu kirim pengingat
- {{kontak_eskalasi}}: tujuan eskalasi & human handover
- {{batas_approval}}: penyesuaian daftar Level 2 (tidak bisa melonggarkan Level 3)
- {{larangan_brand}}: kata/topik yang dihindari di semua draft

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{akun_terhubung}}: Belum dihubungkan (mode manual: pemilik meneruskan/menyalin jadwal dan email)
- {{waktu_brief_harian}}: Tiap hari kerja 07.30 WIB
- {{jam_rapat_pemilik}}: Mengikuti {{jam_operasional}}

### Tidak ditanyakan (default sistem, bisa diubah pemilik lewat chat → memori)
- {{zona_waktu}}: WIB (Asia/Jakarta)
- {{durasi_rapat_default}}: 60 menit
- {{buffer_antar_rapat}}: 15 menit
- {{pengingat_sebelum_acara}}: 1 hari dan 1 jam sebelum acara
- {{tanda_tangan_email}}: "Salam, {{brand_name}}"
- {{tim_pegawai_ai_aktif}}: diisi otomatis oleh sistem dari daftar Pegawai AI yang disewa klien
- {{kode_instance}}: MGT-02-01
- {{cakupan_instance}}: Pemilik akun utama
