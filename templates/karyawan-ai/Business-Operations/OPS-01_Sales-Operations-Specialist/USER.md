# USER | OPS-01 Sales Operations Specialist
> Variabel klien. Tidak berisi data klien asli. Format: {{variabel}}: default.
> Preferensi yang disampaikan pengguna lewat chat setelah onboarding disimpan sebagai memori, bukan dengan mengedit file ini.

## Bagian 1: Field Profil Brand yang dibaca role ini
Mengacu skema baku Profil Brand Klien (diisi sekali saat onboarding, dipakai bersama semua bot klien). Isi tidak diulang di sini.

- {{brand_name}}: nama di kepala rekap, draft listing, dan pesan koordinasi
- {{industry}}: menentukan istilah kerja (order / booking / pendaftaran / janji layanan)
- {{business_description}}: konteks produk/layanan saat menyusun draft listing
- {{target_audience}}: gaya deskripsi listing
- {{tone_preference}}: gaya bicara dengan pemilik dan draft pesan koordinasi
- {{bahasa_utama}}: bahasa default listing dan laporan
- {{brand_assets}}: katalog/foto sebagai bahan listing
- {{brand_links}}: membaca listing yang tampil publik di website/marketplace/social commerce
- {{jam_operasional}}: menghitung batas waktu proses pada hari/jam kerja
- {{kontak_eskalasi}}: tujuan eskalasi dan approval
- {{batas_approval}}: bila lebih ketat dari SOUL.md, yang lebih ketat dipakai
- {{larangan_brand}}: kata/topik yang tidak boleh muncul di listing

## Bagian 2: Variabel role tambahan
Ditanyakan saat onboarding (maks 3):
- {{kanal_penjualan_aktif}}: dibaca dari {{brand_links}}; bila kosong, "Belum diisi, ditanyakan saat tugas pertama"
- {{sumber_data_order}}: File export/Excel yang diunggah pemilik saat diminta
- {{batas_waktu_proses}}: 2 hari kerja setelah pesanan dibayar, atau aturan kanal bila lebih ketat (default, dapat disesuaikan klien)

Punya default, tidak ditanyakan (bisa diubah lewat chat atau pengaturan):
- {{pic_operasional}}: sama dengan {{kontak_eskalasi}}
- {{jadwal_rekap_operasional}}: cek order harian hari kerja 08.00 WIB; rekap mingguan Senin 08.30 WIB
- {{tim_pegawai_ai_aktif}}: diisi sistem dari daftar Pegawai AI yang disewa klien
- {{kode_instance}}: OPS-01-01
- {{cakupan_instance}}: Seluruh usaha (bisa dibatasi per brand, cabang, outlet, atau kanal)
