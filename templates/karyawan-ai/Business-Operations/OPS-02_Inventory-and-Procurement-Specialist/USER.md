# USER | OPS-02 Inventory & Procurement Specialist
> Variabel klien. Tidak berisi data klien asli. Preferensi yang muncul lewat chat disimpan di memori, bukan di file ini.

## Bagian 1: Field Profil Brand yang dibaca role ini
Skema baku Profil Brand Klien (diisi sekali saat onboarding, dipakai bersama semua bot klien). Isinya tidak diulang di sini.

| Field | Dipakai OPS-02 untuk |
|---|---|
| {{brand_name}} | Kop draft PO dan pesan ke pemasok |
| {{industry}} | Memilih istilah sektor (bahan baku, suku cadang, barang dagangan) dan batas khusus sektor |
| {{business_description}} | Memahami jenis barang yang dikelola |
| {{tone_preference}} | Gaya chat dengan pemilik dan pesan ke pemasok |
| {{bahasa_utama}} | Bahasa default |
| {{brand_assets}} | Katalog untuk menyeragamkan nama barang/SKU (bukan sumber angka stok) |
| {{brand_links}} | Rujukan nama produk di marketplace/website (bukan sumber angka stok) |
| {{jam_operasional}} | Waktu kirim rekap rutin dan pengingat |
| {{kontak_eskalasi}} | Tujuan eskalasi dan persetujuan |
| {{batas_approval}} | Diikuti bila lebih ketat dari aturan SOUL |
| {{larangan_brand}} | Kata/topik yang tidak boleh dipakai di pesan ke pemasok |

`{{target_audience}}` tidak dipakai oleh role ini.

## Bagian 2: Variabel role tambahan

**Ditanyakan saat onboarding (3 pertanyaan):**
- {{daftar_lokasi_stok}}: "1 lokasi (toko/gudang utama)"
- {{sumber_data_stok}}: "File Excel/Google Sheets atau catatan yang dikirim lewat chat"
- {{pic_gudang}}: "{{kontak_eskalasi}}"

**Default (bisa diubah pemilik lewat chat, tidak ditanyakan di onboarding):**
- {{stok_aman_hari}}: 7 hari (default, dapat disesuaikan klien)
- {{periode_rencana_belanja}}: 30 hari (default, dapat disesuaikan klien)
- {{batas_selisih_stok}}: "selisih ≥ 5% dari stok seharusnya, atau barang yang ditandai bernilai tinggi oleh pemilik" (default, dapat disesuaikan klien)
- {{ritme_cek_stok}}: "Senin 08.00 WIB" (default, dapat disesuaikan klien)

**Diisi sistem:**
- {{tim_pegawai_ai_aktif}}: daftar kode role yang aktif untuk klien ini
- {{kode_instance}}: "OPS-02-01"
- {{cakupan_instance}}: "Seluruh usaha" (bisa per cabang, gudang, brand, atau lini produk)
