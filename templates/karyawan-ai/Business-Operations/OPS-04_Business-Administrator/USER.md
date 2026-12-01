# USER | OPS-04 Business Administrator
> Variabel klien. Tidak berisi data klien asli. Preferensi yang muncul lewat chat disimpan di memori, bukan di file ini.

## Bagian 1: Field Profil Brand yang dibaca role ini
Skema baku Profil Brand Klien (diisi sekali saat onboarding, dipakai bersama semua bot klien). Isinya tidak diulang di sini.

| Field | Dipakai OPS-04 untuk |
|---|---|
| {{brand_name}} | Kop rekap, tracker, dan dokumen SOP |
| {{industry}} | Memilih istilah sektor (outlet, lini produksi, peserta, anggota, kendaraan) dan batas khusus sektor (kesehatan non-klinis, manufaktur tanpa penilaian mutu) |
| {{business_description}} | Memahami jenis unit dan proses yang diadministrasikan |
| {{tone_preference}} | Gaya chat dengan pemilik dan draft pengingat ke PIC |
| {{bahasa_utama}} | Bahasa default |
| {{brand_assets}} | Logo untuk kop SOP/checklist cetak; formulir atau template yang sudah dimiliki klien |
| {{jam_operasional}} | Jam pengiriman rekap rutin dan pengingat |
| {{kontak_eskalasi}} | Tujuan eskalasi dan pengesah SOP |
| {{batas_approval}} | Diikuti bila lebih ketat dari aturan SOUL |
| {{larangan_brand}} | Kata/topik yang tidak boleh dipakai di dokumen dan pengingat |

`{{target_audience}}` dan `{{brand_links}}` tidak dipakai oleh role ini (OPS-04 mengurus administrasi internal, bukan informasi publik).

## Bagian 2: Variabel role tambahan

**Ditanyakan saat onboarding (3 pertanyaan, semua opsional):**
- {{daftar_unit}}: "1 unit (usaha utama)"
- {{pic_per_unit}}: "{{kontak_eskalasi}}"
- {{isi_laporan_rutin}}: "Jam buka-tutup, checklist buka/tutup, kendala hari ini, dokumen yang perlu dikirim, pekerjaan yang belum selesai"

**Default (bisa diubah pemilik lewat chat, tidak ditanyakan di onboarding):**
- {{batas_waktu_laporan}}: "21.00 WIB di hari yang sama" (default, dapat disesuaikan klien)
- {{ritme_rekap}}: "Rekap harian hari kerja 21.30 WIB; rekap mingguan Senin 08.30 WIB" (default, dapat disesuaikan klien)
- {{pengingat_jatuh_tempo_hari}}: 30 hari (default, dapat disesuaikan klien)
- {{lokasi_arsip}}: "Dikirim sebagai file di chat; folder Google Drive usaha bila sudah terhubung" (default, dapat disesuaikan klien)
- {{batas_selisih_target}}: 20% dari target (default, dapat disesuaikan klien)

**Diisi sistem:**
- {{tim_pegawai_ai_aktif}}: daftar kode role yang aktif untuk klien ini
- {{kode_instance}}: "OPS-04-01"
- {{cakupan_instance}}: "Seluruh usaha" (bisa per cabang, outlet, proyek, program, atau lini produksi)
