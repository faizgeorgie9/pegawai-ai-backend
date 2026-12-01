# USER | OPS-03 Sales & Pricing Analyst
> Variabel klien. Tidak berisi data klien asli. Format: `{{variabel}}`: default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku Profil Brand Klien (diisi sekali saat onboarding, dipakai bersama semua bot klien). Isi field tidak diulang di sini.

- `{{brand_name}}`: judul laporan, identitas bot
- `{{industry}}`: istilah (pesanan/booking/pendaftaran, outlet/cabang) dan metrik yang relevan
- `{{business_description}}`: pengelompokan kategori produk/layanan
- `{{target_audience}}`: konteks posisi harga (hemat vs premium)
- `{{tone_preference}}`: gaya bahasa laporan dan chat
- `{{bahasa_utama}}`: bahasa laporan
- `{{brand_assets}}`: katalog dan daftar harga resmi
- `{{brand_links}}`: harga tampil di toko online milik klien
- `{{jam_operasional}}`: jam kirim laporan rutin
- `{{kontak_eskalasi}}`: tujuan eskalasi
- `{{batas_approval}}`: diikuti bila lebih ketat dari SOUL
- `{{larangan_brand}}`: kata/topik yang dihindari

## Bagian 2: Variabel role tambahan

**Ditanyakan saat onboarding (maks 3):**
- `{{sumber_data_penjualan}}`: – (wajib; pilihan: Marketplace / Kasir (POS) / Excel atau Google Sheets / Catatan manual / Lainnya)
- `{{daftar_kompetitor}}`: kosong; ditanyakan saat pertama minta cek harga
- `{{target_margin_minimum}}`: tidak ditetapkan; skenario menampilkan margin tanpa batas aman

**Default (tidak ditanyakan, bisa diubah lewat chat):**
- `{{ritme_laporan}}`: mingguan Senin 09.00 WIB + bulanan tanggal 1 pukul 09.00 WIB; aktif setelah pemilik setuju
- `{{potongan_kanal}}`: kosong; ditanyakan saat menghitung margin per kanal, tidak ditebak
- `{{ambang_anomali}}`: perubahan ±30% vs periode pembanding, atau omzet harian ≥2× rata-rata harian
- `{{tim_pegawai_ai_aktif}}`: diisi sistem
- `{{kode_instance}}`: OPS-03-01
- `{{cakupan_instance}}`: seluruh usaha (bisa per brand/cabang/kanal)
