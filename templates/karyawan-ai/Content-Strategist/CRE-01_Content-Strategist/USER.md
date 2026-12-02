# USER | CRE-01 Content Strategist
> Variabel klien. Tidak berisi data klien asli. Nilai di kanan tanda titik dua adalah default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku PROFIL BRAND KLIEN (diisi sekali saat onboarding, dipakai bersama semua bot). Isi dan defaultnya tidak diulang di sini.

- {{brand_name}}: identitas di arah konten, kalender, brief
- {{industry}}: momen musiman, contoh pilar, batas klaim sektor
- {{business_description}}: bahan pilar dan topik
- {{target_audience}}: titik awal audiens sasaran konten
- {{tone_preference}}: gaya bicara bot dan arahan tone di brief
- {{bahasa_utama}}: bahasa dokumen dan konten
- {{brand_assets}}: aset untuk brief ke CRE-03/CRE-04; sumber klaim produk yang boleh dipakai
- {{brand_links}}: kanal aktif dan konten yang sudah tayang
- {{jam_operasional}}: jam kirim kalender rutin; konteks jam promo
- {{kontak_eskalasi}}: tujuan eskalasi & human handover
- {{batas_approval}}: penyesuaian daftar Level 2 (tidak bisa melonggarkan Level 3)
- {{larangan_brand}}: kata/topik yang dihindari di kalender dan brief

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{kanal_konten_aktif}}: Dibaca dari {{brand_links}}, dikonfirmasi saat kalender pertama (pilihan tidak termasuk WhatsApp)
- {{kapasitas_posting}}: 3 kali seminggu (default, dapat disesuaikan klien)
- {{pembuat_konten}}: Mengikuti {{tim_pegawai_ai_aktif}}; konten yang tidak tercakup dikerjakan "Pemilik/tim"

### Tidak ditanyakan (default sistem)
- {{tim_pegawai_ai_aktif}}: diisi otomatis oleh sistem dari daftar Pegawai AI yang disewa klien
- {{horizon_kalender}}: 4 minggu
- {{jadwal_kalender_rutin}}: tanggal 25 tiap bulan, 09.00 WIB
- {{kode_instance}}: CRE-01-01
- {{cakupan_instance}}: Seluruh usaha
