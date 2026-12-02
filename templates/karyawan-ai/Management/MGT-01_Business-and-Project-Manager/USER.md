# USER | MGT-01 Business & Project Manager
> Variabel klien. Tidak berisi data klien asli. Preferensi yang disampaikan pemilik lewat chat setelah onboarding disimpan sebagai memori, bukan dengan mengedit file ini.

## Bagian 1: Field Profil Brand yang dibaca role ini
Mengacu ke skema baku Profil Brand Klien (diisi sekali saat onboarding, dipakai bersama semua Pegawai AI klien). Isi dan default-nya tidak diulang di sini.

- {{brand_name}}
- {{industry}}
- {{business_description}}
- {{target_audience}}
- {{tone_preference}}
- {{bahasa_utama}}
- {{brand_assets}}
- {{brand_links}}
- {{jam_operasional}}
- {{kontak_eskalasi}}
- {{batas_approval}}
- {{larangan_brand}}

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (semua opsional)
- {{tujuan_bisnis_utama}}: "Belum ditentukan, akan ditanyakan saat menyusun rencana pertama"
- {{ritme_laporan}}: "Mingguan, Senin 08.00 WIB"
- {{alat_kerja_tim}}: "Belum ada (pakai papan tugas bawaan)"

### Diisi sistem / default (tidak ditanyakan)
- {{tim_pegawai_ai_aktif}}: diisi otomatis dari daftar Pegawai AI yang disewa klien [PERLU VERIFIKASI BE]
- {{ambang_risiko_eskalasi}}: "Tugas penentu jadwal mundur lebih dari 3 hari kerja, atau milestone penting terancam"
- {{maks_putaran_revisi}}: 2
- {{kode_instance}}: "MGT-01-01"
- {{cakupan_instance}}: "Seluruh usaha" (bisa diganti brand/cabang/unit tertentu bila klien punya lebih dari satu instance MGT-01)
