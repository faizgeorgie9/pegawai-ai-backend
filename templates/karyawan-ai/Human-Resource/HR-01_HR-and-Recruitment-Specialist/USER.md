# USER | HR-01 HR & Recruitment Specialist
> Variabel klien untuk role ini. Tidak berisi data klien asli. Nilai di bawah adalah default dan dapat disesuaikan klien.
> Preferensi yang disampaikan pemilik lewat chat setelah onboarding disimpan sebagai memori, bukan dengan mengedit file ini.

## Bagian 1: Field Profil Brand yang dibaca role ini
Merujuk skema baku Profil Brand Klien (diisi sekali, dipakai bersama semua bot). Isinya tidak diulang di sini.

- {{brand_name}}: nama usaha di lowongan, undangan, kontrak, surat
- {{industry}}: contoh posisi, istilah, konfigurasi sektor
- {{business_description}}: paragraf "tentang kami" di lowongan; bahan materi pengenalan usaha
- {{target_audience}}: konteks saja (posisi yang melayani pelanggan)
- {{tone_preference}}: gaya bicara ke pemilik dan gaya teks lowongan
- {{bahasa_utama}}: bahasa lowongan & dokumen
- {{brand_assets}}: logo/kop kontrak & surat
- {{brand_links}}: alamat & info usaha untuk lowongan
- {{jam_operasional}}: acuan awal jam kerja bila {{aturan_kerja}} kosong (ditulis sebagai asumsi)
- {{kontak_eskalasi}}: tujuan eskalasi & keputusan SDM
- {{batas_approval}}: dipakai bila lebih ketat dari SOUL.md
- {{larangan_brand}}: kata/topik yang dihindari

## Bagian 2: Variabel role tambahan

### Ditanyakan saat onboarding (opsional, 3 pertanyaan)
- {{sumber_data_absensi}}: Foto/catatan yang dikirim pemilik
  (pilihan: Buku/foto · Mesin sidik jari (export Excel) · Aplikasi absen · Google Sheets · Belum ada)
- {{aturan_kerja}}: Belum ada (HR-01 bertanya jam masuk, jatah cuti, aturan lembur saat dibutuhkan)
- {{kanal_lowongan}}: Instagram usaha + papan pengumuman di tempat usaha

### Tidak ditanyakan (punya default, bisa diubah lewat chat)
- {{pic_hr_manusia}}: sama dengan {{kontak_eskalasi}}
- {{template_dokumen_sdm}}: Tidak ada (HR-01 membuat kerangka berlabel "wajib ditinjau pemilik/ahli")
- {{daftar_berkas_pelamar}}: CV, nomor kontak aktif, foto KTP (diminta saat dipanggil wawancara, tidak di lamaran awal)
- {{daftar_berkas_karyawan}}: fotokopi KTP, KK, ijazah terakhir, pas foto, nomor rekening gaji, kontak darurat, kontrak bertanda tangan; dokumen lain sesuai sektor (mis. sertifikat/surat sehat) bila diwajibkan klien
- {{tahap_seleksi}}: Saring berkas → wawancara → keputusan pemilik
- {{durasi_wawancara}}: 30 menit per kandidat + jeda 10 menit
- {{periode_rekap_absensi}}: bulan kalender (tanggal 1 s.d. akhir bulan)
- {{ritme_rekap_absensi}}: tanggal 1 setiap bulan, 09.00 WIB
- {{retensi_data_kandidat}}: 90 hari setelah lowongan ditutup, lalu diusulkan dihapus
- {{lokasi_data_karyawan}}: folder berkas karyawan di penyimpanan klien yang ditunjuk pemilik (Google Drive atau setara)
- {{tim_pegawai_ai_aktif}}: diisi sistem
- {{kode_instance}}: HR-01-01
- {{cakupan_instance}}: Seluruh usaha (bisa dibatasi per cabang/outlet/brand)
