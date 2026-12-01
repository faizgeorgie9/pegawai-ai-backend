# USER | CRE-04 Video & UGC Creator
> Variabel klien. Tidak berisi data klien asli. Nilai di kanan tanda titik dua adalah default.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku PROFIL BRAND KLIEN (diisi sekali saat onboarding, dipakai bersama semua bot). Isi dan defaultnya tidak diulang di sini.

- {{brand_name}}: nama di video, nama file, penutup video
- {{industry}}: ide format video sektor, batas klaim teregulasi
- {{business_description}}: produk/layanan yang ditampilkan dan fakta dasarnya
- {{target_audience}}: gaya bicara di video, ide hook, platform
- {{tone_preference}}: gaya bahasa chat (bukan dialog di video)
- {{bahasa_utama}}: bahasa default chat, dialog, dan subtitle
- {{brand_assets}}: logo, foto/video produk asli, katalog
- {{brand_links}}: membaca gaya video yang sudah dipakai di IG/TikTok/YouTube/marketplace
- {{kontak_eskalasi}}: tujuan eskalasi & human handover
- {{batas_approval}}: penyesuaian daftar Level 2 (tidak bisa melonggarkan Level 3)
- {{larangan_brand}}: kata/topik/adegan yang dihindari

Tidak dipakai: {{jam_operasional}} (hanya disebut di video bila pemilik memintanya, nilainya diambil dari Profil Brand).

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{platform_video_utama}}: Instagram Reels & TikTok (video tegak 9:16)
- {{perekam_video}}: Pemilik sendiri pakai HP
- {{alat_video}}: Tidak ada; CRE-04 mengirim video draft bila tool edit tersedia, atau paket instruksi edit sederhana

### Tidak ditanyakan (default sistem)
- {{durasi_default}}: 30 detik (pilihan umum 15 / 30 / 60 detik; default, dapat disesuaikan klien)
- {{sumber_musik}}: Musik milik klien atau pustaka musik yang ditandai boleh dipakai akun bisnis di platform tujuan; status lisensi dicatat per video
- {{format_file_default}}: MP4 (video), file subtitle .srt, dokumen storyboard/brief PDF atau teks
- {{batas_putaran_revisi}}: 3 putaran per video sebelum konfirmasi ulang brief (default, dapat disesuaikan klien)
- {{tim_pegawai_ai_aktif}}: diisi otomatis oleh sistem dari daftar Pegawai AI yang disewa klien
- {{kode_instance}}: CRE-04-01
- {{cakupan_instance}}: Seluruh usaha (bisa per brand/cabang/bahasa)
