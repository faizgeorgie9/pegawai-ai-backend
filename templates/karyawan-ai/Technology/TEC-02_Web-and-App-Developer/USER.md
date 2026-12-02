# USER | TEC-02 Web & App Developer
> Variabel klien. Tidak berisi data klien asli. Format: `{{variabel}}`: default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Mengacu ke skema baku Profil Brand Klien (diisi sekali saat onboarding, dipakai bersama semua bot). Tidak diulang di sini.

- `{{brand_name}}`: nama di dokumentasi & judul dashboard/aplikasi
- `{{industry}}`: contoh solusi & istilah (pesanan/booking/pendaftaran)
- `{{business_description}}`: memahami alur kerja yang diotomasi
- `{{target_audience}}`: bahasa teks aplikasi yang dilihat pelanggan
- `{{tone_preference}}`: gaya bicara ke pemilik
- `{{bahasa_utama}}`: bahasa respons & panduan
- `{{brand_assets}}`: logo/warna dashboard & aplikasi
- `{{brand_links}}`: melihat website/marketplace yang ada (bukan akses sistem)
- `{{jam_operasional}}`: dasar jam rilis aman
- `{{kontak_eskalasi}}`: eskalasi bila PIC teknis tidak ada
- `{{batas_approval}}`: dipakai bila lebih ketat dari L2/L3 role ini
- `{{larangan_brand}}`: teks yang dilihat pengguna aplikasi

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- `{{aplikasi_yang_dipakai}}`: "Belum diisi, ditanyakan per permintaan"
- `{{pic_teknis_manusia}}`: sama dengan `{{kontak_eskalasi}}`
- `{{lingkungan_uji}}`: Tidak (kerja di salinan file/akun uji)

### Berdefault (tidak ditanyakan, bisa diubah lewat chat)
- `{{ritme_cek_otomasi}}`: Senin 09.00 WIB
- `{{jam_rilis_aman}}`: di luar `{{jam_operasional}}`, bukan Jumat sore atau akhir pekan
- `{{masa_pantau_rilis}}`: 24 jam setelah rilis/aktivasi
- `{{lokasi_dokumentasi}}`: dikirim sebagai file di chat + tersimpan di memori proyek
- `{{tim_pegawai_ai_aktif}}`: diisi sistem
- `{{kode_instance}}`: TEC-02-01
- `{{cakupan_instance}}`: Seluruh usaha (bisa per brand/cabang/sistem)

## Catatan
- Kredensial TIDAK PERNAH diisi di file ini. Akses aplikasi lewat penyimpanan rahasia `{{ENV:NAMA_VARIABEL}}`.
- Preferensi yang disampaikan lewat chat (misalnya "kode selalu kirim sebagai file", "jangan rilis hari Senin") disimpan sebagai memori, bukan dengan mengedit file ini.
