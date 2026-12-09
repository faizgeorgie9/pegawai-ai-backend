// Dev only. Reads ../templates/karyawan-ai (the 20 employee packages) and writes src/mock-packages.generated.ts,
// so `npm run dev:mock` shows the same roles, skills, approvals and defaults as the real BFF will serve.
// Run this again when the packages change: `node scripts/gen-package-fixtures.mjs`.
//
// Nothing here is shipped: mock-api.ts is imported only when VITE_MOCK_API=1 and a production build drops it.
import { execFileSync } from 'node:child_process'
import { readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const repo = path.resolve(here, '..', '..')
const root = path.join(repo, 'templates', 'karyawan-ai')
const bffDir = path.join(repo, 'bff', 'bff')
const outFile = path.resolve(here, '..', 'src', 'mock-packages.generated.ts')

// The owner-facing labels live in the BFF (package_data.py, package_labels.py). Read the same tables so the
// fixture cannot drift: a role title or approval sentence changed for the API is changed here on the next run.
function bffData() {
  const script = `
import json, sys
sys.path.insert(0, r"${bffDir.replace(/\\/g, '\\\\')}")
import package_data, package_labels
print(json.dumps({
  "divisions": package_data.DIVISIONS,
  "roles": package_data.ROLES,
  "business_fields": package_data.BUSINESS_FIELDS,
  "role_field_info": package_data.ROLE_FIELD_INFO,
  "skill_titles": package_data.SKILL_TITLES,
  "skill_descriptions": package_data.SKILL_DESCRIPTIONS,
  "schedule_info": package_data.SCHEDULE_INFO,
  "tool_info": package_data.TOOL_INFO,
  "approvals": package_labels.APPROVALS,
  "human": package_labels.HUMAN_ONLY,
  "knowledge": package_labels.KNOWLEDGE,
  "default_names": package_data.DEFAULT_NAMES,
}, ensure_ascii=False))
`
  try {
    const raw = execFileSync('python', ['-c', script], { encoding: 'utf8', maxBuffer: 16 * 1024 * 1024 })
    return JSON.parse(raw)
  } catch (e) {
    throw new Error(`Tabel label BFF tidak terbaca dari ${bffDir}. Jalankan dari repo pegawai-ai-backend dengan Python siap.\n${e.message}`)
  }
}

const DATA = bffData()

const DIVISIONS = {
  'Business-Operations': { id: 'operasional', name: 'Operasional usaha' },
  'Content-Strategist': { id: 'konten', name: 'Konten dan kreatif' },
  'Customer-Service': { id: 'layanan-pelanggan', name: 'Layanan pelanggan' },
  Finance: { id: 'keuangan', name: 'Keuangan' },
  'Human-Resource': { id: 'karyawan', name: 'Karyawan dan rekrutmen' },
  Management: { id: 'manajemen', name: 'Manajemen' },
  'Marketing-Sales': { id: 'pemasaran', name: 'Pemasaran dan penjualan' },
  Technology: { id: 'teknologi', name: 'Teknologi' },
}

// Plain Indonesian job names and one-sentence summaries. The package files have English job names and long
// catalogue descriptions; these are the words a small-business owner reads on the card (<=40 and <=120 chars).
const ROLE_TEXT = {
  'CS-01': { title: 'Layanan pelanggan', summary: 'Menjawab pertanyaan pelanggan, mengecek status pesanan, dan meneruskan kasus sulit kepada Anda.' },
  'OPS-01': { title: 'Admin pesanan dan penjualan', summary: 'Mencatat pesanan, mengecek status, dan merapikan daftar kerja penjualan setiap hari.' },
  'OPS-02': { title: 'Penjaga stok dan pembelian', summary: 'Merangkum stok, menghitung kebutuhan belanja, dan menyiapkan pesanan ke pemasok.' },
  'OPS-03': { title: 'Analis harga dan penjualan', summary: 'Membandingkan harga, menghitung margin, dan membuat laporan penjualan untuk keputusan Anda.' },
  'OPS-04': { title: 'Admin dokumen dan laporan', summary: 'Merapikan data administrasi dan merekap laporan dari tiap unit atau cabang.' },
  'CRE-01': { title: 'Penyusun strategi konten', summary: 'Menyusun arah konten dan kalender posting bulanan untuk media sosial Anda.' },
  'CRE-02': { title: 'Penulis caption dan artikel', summary: 'Menulis caption, deskripsi produk, artikel, dan teks iklan sesuai gaya brand Anda.' },
  'CRE-03': { title: 'Perancang grafis dan animasi', summary: 'Membuat desain poster, carousel, dan animasi promosi sesuai panduan visual brand.' },
  'CRE-04': { title: 'Pembuat ide dan naskah video', summary: 'Menyusun ide, naskah, dan panduan rekaman video pendek untuk Reels dan TikTok.' },
  'FIN-01': { title: 'Pencatat keuangan dan laporan', summary: 'Mencatat transaksi, mencocokkan bukti bayar, dan menyiapkan laporan keuangan sederhana.' },
  'HR-01': { title: 'Admin karyawan dan rekrutmen', summary: 'Menyiapkan lowongan, menyaring pelamar, dan merapikan data absensi karyawan.' },
  'MGT-01': { title: 'Pengatur rencana dan proyek', summary: 'Membagi pekerjaan tim, memantau tenggat, dan merangkum progres proyek.' },
  'MGT-02': { title: 'Asisten pribadi pemilik', summary: 'Menyiapkan jadwal, brief rapat, notulen, dan ringkasan harian untuk Anda.' },
  'MKT-01': { title: 'Penyusun strategi pemasaran', summary: 'Menyusun strategi, rencana campaign, dan riset pasar untuk pemasaran usaha.' },
  'MKT-02': { title: 'Pengoptimal halaman di Google', summary: 'Mencari kata kunci, memeriksa halaman, dan menyusun perbaikan agar mudah ditemukan di Google.' },
  'MKT-03': { title: 'Pengelola iklan berbayar', summary: 'Menyusun rencana iklan, memantau biaya, dan menyarankan perbaikan berdasarkan hasilnya.' },
  'MKT-04': { title: 'Pengirim email promosi', summary: 'Menulis email promo, merapikan daftar penerima, dan mengatur jadwal pengiriman.' },
  'MKT-05': { title: 'Pencari calon pembeli', summary: 'Mencari prospek yang cocok, menyusun pesan perkenalan, dan merapikan daftar follow-up.' },
  'TEC-01': { title: 'Perakit halaman promosi', summary: 'Menyusun kerangka halaman, konten, dan pemeriksaan sebelum halaman tayang.' },
  'TEC-02': { title: 'Pembuat dan pemeriksa sistem', summary: 'Membangun fitur di versi percobaan, menguji, dan mencari penyebab error.' },
}

const COLORS = ['amber', 'teal', 'indigo', 'sky', 'rose', 'green', 'red', 'slate']

const GLOSSARY = [
  [/\bKB\b/g, 'info usaha'],
  [/\bSOP\b/g, 'panduan kerja'],
  [/\bPO\b/g, 'pesanan pembelian'],
  [/\bSKU\b/g, 'kode barang'],
  [/\bSLA\b/g, 'batas waktu'],
  [/\bKPI\b/g, 'target kinerja'],
  [/\bCRM\b/g, 'daftar pelanggan'],
  [/\bCS\b/g, 'layanan pelanggan'],
  [/\bbrief\b/gi, 'ringkasan tugas'],
  [/\bcampaign\b/gi, 'promosi'],
  [/\bHPP\b/g, 'harga pokok'],
  [/\bPIC\b/g, 'penanggung jawab'],
]

// A phrase made from a technical key is a placeholder until the BFF sends its own label. Keep it readable.
function plain(key) {
  const known = KNOWLEDGE_LABELS[key]
  if (known) return known
  let s = key.replace(/\s+#.*$/, '').replace(/_/g, ' ').trim()
  for (const [re, word] of GLOSSARY) s = s.replace(re, word)
  s = s.replace(/\b(po|kb|sop|kpi|crm|sku|hpp)\b/gi, (w) => w.toUpperCase())
  return s.charAt(0).toUpperCase() + s.slice(1)
}

const KNOWLEDGE_LABELS = {
  profil_brand: 'Profil usaha',
  faq: 'Tanya jawab umum',
  faq_resmi: 'Tanya jawab resmi',
  katalog_produk_layanan_dan_harga: 'Katalog layanan dan harga',
  katalog_produk_layanan: 'Katalog layanan',
  katalog_produk_dan_daftar_barang: 'Katalog barang',
  kebijakan_retur_refund_garansi: 'Aturan retur dan garansi',
  kebijakan_retur_pembatalan_reschedule: 'Aturan retur dan jadwal ulang',
  kebijakan_pengiriman_pembayaran: 'Aturan kirim dan bayar',
  daftar_cabang_outlet_jam: 'Daftar cabang dan jam buka',
  daftar_cabang_outlet_dan_pic: 'Daftar cabang dan penanggung jawab',
  cara_pesan_booking_daftar: 'Cara pesan, booking, dan daftar',
  template_balasan: 'Contoh balasan',
  daftar_larangan_jawaban_bot: 'Hal yang tidak boleh dijawab',
  jadwal_layanan: 'Jadwal layanan',
  data_order_dan_booking: 'Data pesanan dan booking',
  data_stok_per_lokasi: 'Data stok per lokasi',
  data_penjualan: 'Data penjualan',
  mutasi_dan_dokumen_gudang: 'Dokumen gudang',
  daftar_pemasok: 'Daftar pemasok',
  penawaran_pemasok: 'Penawaran pemasok',
  riwayat_po_dan_penerimaan: 'Riwayat pesanan pembelian',
  harga_beli_dari_pemasok: 'Harga beli dari pemasok',
  harga_modal_dan_margin: 'Harga modal dan margin',
  data_pemasok_dan_kontrak_pemasok: 'Kontrak pemasok',
  mutasi_bank: 'Mutasi bank',
  buku_besar_detail: 'Buku besar',
  laporan_keuangan: 'Laporan keuangan',
  dokumen_pajak: 'Dokumen pajak',
  slip_gaji_dan_payroll: 'Slip gaji',
  data_pribadi_karyawan: 'Data pribadi karyawan',
  data_kandidat: 'Data pelamar',
  rencana_strategi_internal: 'Rencana strategi internal',
  kontrak_dan_dokumen_legal: 'Kontrak dan dokumen hukum',
  rekam_medis: 'Rekam medis',
  kredensial_dan_api_key: 'Kata sandi dan kunci akses',
  kalender_konten_berjalan: 'Kalender konten berjalan',
  daftar_kata_kunci: 'Daftar kata kunci',
  kata_kunci_seo: 'Kata kunci pencarian',
  data_search_console: 'Data Google Search Console',
  data_analytics_organik: 'Data pengunjung dari Google',
  daftar_halaman_website: 'Daftar halaman website',
  daftar_halaman_aktif: 'Halaman yang tayang',
  foto_produk_asli: 'Foto produk asli',
  foto_video_produk_asli: 'Foto dan video produk asli',
  aset_brand: 'Aset brand',
  brand_guideline: 'Panduan brand',
  daftar_kanal_penjualan: 'Daftar kanal penjualan',
  daftar_kanal_dan_akun_toko: 'Daftar toko dan akun',
  daftar_karyawan: 'Daftar karyawan',
  data_absensi_shift_cuti: 'Data absensi dan cuti',
  daftar_berkas_pelamar_dan_karyawan: 'Berkas pelamar dan karyawan',
  daftar_piutang_utang: 'Daftar piutang dan utang',
  invoice_dan_nota: 'Invoice dan nota',
  buku_kas_dan_jurnal: 'Buku kas',
  anggaran_bulanan: 'Anggaran bulanan',
  data_hpp_dan_modal_produk: 'Harga pokok dan modal produk',
  data_hpp_dan_harga_beli: 'Harga pokok dan harga beli',
  data_performa_iklan: 'Hasil iklan',
  data_performa_marketing: 'Hasil pemasaran',
  daftar_kompetitor: 'Daftar pesaing',
  daftar_pelanggan_terbaik: 'Daftar pelanggan terbaik',
  database_prospek_dan_pipeline: 'Daftar calon pembeli',
  inquiry_masuk_dari_cs: 'Pertanyaan masuk dari pelanggan',
  dokumentasi_dan_kode_sistem: 'Dokumentasi sistem',
}

const FIELD_LABELS = {
  kanal_pelanggan: ['Kanal pelanggan', 'Tempat pelanggan menghubungi Anda.'],
  mode_balasan: ['Cara membalas', 'Langsung jawab atau minta persetujuan Anda dulu.'],
  kebijakan_retur_refund: ['Aturan retur dan refund', 'Aturan tukar barang dan pengembalian uang.'],
  kanal_penjualan_aktif: ['Kanal penjualan aktif', 'Toko atau marketplace tempat Anda berjualan.'],
  sumber_data_order: ['Sumber data pesanan', 'Dari mana data pesanan biasanya Anda kirim.'],
  batas_waktu_proses: ['Batas waktu proses', 'Berapa lama pesanan biasanya diproses.'],
  pic_operasional: ['Penanggung jawab operasional', 'Orang yang menangani pesanan dan kendala.'],
  jadwal_rekap_operasional: ['Jadwal rekap operasional', 'Kapan pegawai mengirim rekap pesanan.'],
  daftar_lokasi_stok: ['Lokasi stok', 'Tempat barang disimpan.'],
  sumber_data_stok: ['Sumber data stok', 'Dari mana angka stok biasanya Anda kirim.'],
  pic_gudang: ['Penanggung jawab gudang', 'Orang yang mengecek stok fisik.'],
  daftar_unit: ['Unit usaha', 'Cabang atau unit yang dilaporkan.'],
  pic_per_unit: ['Penanggung jawab unit', 'Orang yang mengirim laporan tiap unit.'],
  isi_laporan_rutin: ['Isi laporan rutin', 'Hal yang selalu Anda laporkan.'],
  sumber_data_penjualan: ['Sumber data penjualan', 'Dari mana angka penjualan diambil.'],
  daftar_kompetitor: ['Pesaing yang dipantau', 'Nama toko atau usaha pesaing.'],
  target_margin_minimum: ['Margin minimum', 'Batas margin yang Anda anggap aman.'],
  kanal_konten_aktif: ['Kanal konten aktif', 'Media sosial tempat Anda posting.'],
  kapasitas_posting: ['Frekuensi posting', 'Berapa kali seminggu biasanya posting.'],
  pembuat_konten: ['Pelaksana konten', 'Siapa yang membuat kontennya.'],
  kanal_tulisan: ['Kanal tulisan', 'Tempat tulisan biasanya tayang.'],
  contoh_tulisan_brand: ['Contoh tulisan brand', 'Tulisan lama yang Anda suka.'],
  tagar_resmi: ['Tagar resmi', 'Tagar yang biasa Anda pakai.'],
  panduan_visual: ['Panduan visual', 'Aturan warna, logo, dan huruf brand.'],
  alat_desain: ['Alat desain', 'Aplikasi desain yang Anda pakai.'],
  kanal_visual_utama: ['Kanal visual utama', 'Ukuran dan tempat desain tayang.'],
  platform_video_utama: ['Platform video utama', 'Tempat video pendek tayang.'],
  perekam_video: ['Perekam video', 'Siapa yang merekam video.'],
  alat_video: ['Alat edit video', 'Aplikasi edit yang Anda pakai.'],
  sumber_data_keuangan: ['Sumber data keuangan', 'Dari mana catatan keuangan Anda.'],
  rekening_usaha: ['Rekening usaha', 'Nama bank atau dompet digital usaha.'],
  pic_keuangan_manusia: ['Penanggung jawab keuangan', 'Orang yang memutuskan pembayaran.'],
  sumber_data_absensi: ['Sumber data absensi', 'Dari mana data hadir karyawan.'],
  aturan_kerja: ['Aturan kerja', 'Jam masuk, cuti, dan lembur.'],
  kanal_lowongan: ['Kanal lowongan', 'Tempat lowongan biasanya dipasang.'],
  tujuan_bisnis_utama: ['Tujuan bisnis', 'Target utama usaha tahun ini.'],
  ritme_laporan: ['Jadwal laporan', 'Kapan laporan rutin dikirim.'],
  alat_kerja_tim: ['Alat kerja tim', 'Papan tugas atau aplikasi yang dipakai.'],
  ambang_risiko_eskalasi: ['Batas risiko', 'Kapan Anda ingin segera diberi tahu.'],
  maks_putaran_revisi: ['Batas revisi', 'Berapa kali revisi sebelum diputuskan.'],
  akun_terhubung: ['Akun yang terhubung', 'Surel dan kalender yang bisa dibaca.'],
  waktu_brief_harian: ['Waktu ringkasan harian', 'Kapan ringkasan pagi dikirim.'],
  jam_rapat_pemilik: ['Jam rapat', 'Jam kerja yang bisa dipakai untuk rapat.'],
  tujuan_marketing_utama: ['Tujuan pemasaran', 'Apa yang ingin dicapai dengan pemasaran.'],
  kanal_marketing_aktif: ['Kanal pemasaran aktif', 'Tempat promosi berjalan.'],
  ritme_laporan_marketing: ['Jadwal laporan pemasaran', 'Kapan laporan pemasaran dikirim.'],
  area_target_pencarian: ['Area pencarian', 'Kota atau daerah calon pelanggan.'],
  akses_data_pencarian: ['Akses data Google', 'Apakah Anda punya akses Search Console.'],
  ritme_laporan_seo: ['Jadwal laporan pencarian', 'Kapan laporan Google dikirim.'],
  platform_iklan_aktif: ['Platform iklan', 'Aplikasi iklan yang pernah dipakai.'],
  anggaran_iklan_bulanan: ['Anggaran iklan', 'Batas biaya iklan per bulan.'],
  akses_akun_iklan: ['Akses akun iklan', 'Siapa yang memasang iklan.'],
  platform_email: ['Platform email', 'Aplikasi email yang dipakai.'],
  nama_pengirim_email: ['Nama pengirim email', 'Nama yang tampil di email pelanggan.'],
  ritme_email_pelanggan: ['Jadwal email', 'Seberapa sering email dikirim.'],
  profil_pelanggan_ideal: ['Pelanggan ideal', 'Ciri calon pembeli yang paling cocok.'],
  area_target_prospek: ['Area calon pembeli', 'Daerah yang ingin dicari.'],
  pic_sales_manusia: ['Penanggung jawab penjualan', 'Orang yang menutup kesepakatan.'],
  alat_halaman: ['Alat halaman', 'Aplikasi pembuat halaman yang dipakai.'],
  tujuan_data_formulir: ['Tujuan data formulir', 'Ke mana isian formulir dikirim.'],
  aplikasi_yang_dipakai: ['Aplikasi yang dipakai', 'Aplikasi kerja yang ingin dibantu.'],
  pic_teknis_manusia: ['Penanggung jawab teknis', 'Orang yang menyetujui perubahan teknis.'],
  lingkungan_uji: ['Versi percobaan', 'Apakah pekerjaan dilakukan di versi uji.'],
}

// System-filled variables never appear as questions (shared contract).
const SYSTEM_FIELDS = new Set(['tim_pegawai_ai_aktif', 'kode_instance', 'cakupan_instance'])

const SCHEDULE_TITLES = {
  antrian_followup_harian: 'Antrian follow-up harian',
  brief_harian: 'Ringkasan pagi',
  cek_deskripsi_berkala: 'Cek deskripsi produk',
  cek_iklan_harian: 'Cek iklan harian',
  cek_jatuh_tempo_dokumen: 'Pengingat dokumen jatuh tempo',
  cek_order_harian: 'Cek pesanan harian',
  cek_po_jatuh_tempo: 'Cek pesanan pembelian',
  cek_rutin_otomasi: 'Cek rutin otomasi',
  cek_ulang_perbaikan: 'Cek ulang perbaikan',
  draft_kalender_bulanan: 'Draft kalender bulanan',
  laporan_bulanan: 'Laporan bulanan',
  laporan_marketing_rutin: 'Laporan pemasaran',
  laporan_penjualan_bulanan: 'Laporan penjualan bulanan',
  laporan_penjualan_mingguan: 'Laporan penjualan mingguan',
  laporan_per_pengiriman: 'Laporan hasil email',
  laporan_seo_rutin: 'Laporan pencarian',
  laporan_status_rutin: 'Laporan status proyek',
  pengingat_acara: 'Pengingat acara',
  pengingat_berkas_habis_berlaku: 'Pengingat berkas kedaluwarsa',
  pengingat_tiket_terbuka: 'Update tiket terbuka',
  rekap_absensi_bulanan: 'Rekap absensi bulanan',
  rekap_email_bulanan: 'Rekap email bulanan',
  rekap_harian_cs: 'Rekap harian layanan',
  rekap_laporan_harian: 'Rekap laporan harian',
  rekap_mingguan: 'Rekap mingguan',
  rekap_operasional_mingguan: 'Rekap operasional mingguan',
  rekap_pipeline_mingguan: 'Rekap calon pembeli mingguan',
  rekap_piutang_utang_mingguan: 'Rekap piutang dan utang',
  rekap_stok_rutin: 'Rekap stok rutin',
  rekomendasi_belanja_rutin: 'Rekomendasi belanja',
  ringkasan_iklan_mingguan: 'Ringkasan iklan mingguan',
  usulan_hapus_data_kandidat: 'Usulan hapus data pelamar',
}

const TOOL_LABELS = {
  ads_platform_connector_read: 'Membaca data iklan',
  ads_platform_connector_write: 'Mengubah iklan',
  agent_handoff: 'Meneruskan tugas ke pegawai lain',
  agent_memory: 'Mengingat percakapan',
  attendance_hris_connector: 'Membaca data absensi',
  automation_platform: 'Menjalankan otomasi',
  bank_ewallet_statement: 'Membaca mutasi bank',
  booking_connector: 'Membaca data booking',
  bookkeeping_pos_connector: 'Membaca data kasir',
  brand_links_reader: 'Membaca tautan toko',
  business_connectors: 'Membaca aplikasi usaha',
  calculator: 'Menghitung angka',
  calculator_table_engine: 'Menghitung dan mengolah tabel',
  calendar: 'Membaca dan menulis kalender',
  canva_connector: 'Mengubah desain di Canva',
  code_repository: 'Membaca kode program',
  code_sandbox: 'Menjalankan kode percobaan',
  courier_tracking: 'Melacak kurir',
  crm_connector: 'Membaca daftar pelanggan',
  database: 'Membaca basis data',
  design_renderer: 'Merender desain',
  document_generator: 'Membuat dokumen',
  document_image_reader: 'Membaca dokumen dan foto',
  email: 'Membaca dan menulis email',
  email_platform: 'Mengirim email massal',
  error_logs: 'Membaca catatan error',
  external_project_tool: 'Membaca alat proyek',
  file_reader: 'Membaca berkas',
  form_service_connector: 'Membaca isian formulir',
  google_analytics: 'Membaca data pengunjung',
  google_docs_drive: 'Membaca Google Docs dan Drive',
  google_drive: 'Membaca Google Drive',
  google_forms: 'Membaca Google Forms',
  google_search_console: 'Membaca data Google Search',
  google_sheets: 'Membaca Google Sheets',
  google_sheets_drive: 'Membaca Google Sheets dan Drive',
  google_sheets_drive_notion: 'Membaca Sheets, Drive, dan Notion',
  hosting_deploy: 'Menerbitkan halaman',
  human_handover: 'Menyerahkan chat ke manusia',
  image_document_reader: 'Membaca foto dan dokumen',
  internal_task_board: 'Membaca papan tugas',
  job_board_posting: 'Memasang lowongan',
  keyword_data_tool: 'Membaca data kata kunci',
  knowledge_base: 'Membaca info usaha',
  licensed_music_library: 'Membaca musik berlisensi',
  link_and_render_checker: 'Memeriksa tautan dan tampilan',
  link_checker: 'Memeriksa tautan',
  maps_places_search: 'Mencari tempat di peta',
  marketing_analytics_connectors: 'Membaca data pemasaran',
  marketplace_connector: 'Membaca marketplace',
  marketplace_seller_reports: 'Membaca laporan marketplace',
  motion_renderer: 'Merender animasi',
  order_booking_system: 'Membaca data pesanan dan booking',
  page_builder_connector: 'Mengubah halaman website',
  page_preview_renderer: 'Melihat pratinjau halaman',
  page_speed_tester: 'Menguji kecepatan halaman',
  pos_connector: 'Membaca mesin kasir',
  pos_inventory_connector: 'Membaca stok dari mesin kasir',
  prospect_data_connector: 'Mencari data calon pembeli',
  scheduler: 'Menjalankan tugas terjadwal',
  secret_store: 'Membaca kata sandi',
  social_insights_connectors: 'Membaca data media sosial',
  social_scheduler: 'Menjadwalkan posting',
  speech_to_text: 'Mengubah suara jadi teks',
  text_to_speech: 'Mengubah teks jadi suara',
  ticket_log: 'Membaca daftar tiket',
  video_editor_renderer: 'Mengedit dan merender video',
  voice_transcription: 'Menyalin suara',
  web_fetch: 'Membuka halaman web',
  web_search: 'Mencari di internet',
  website_page_reader: 'Membaca halaman website',
  website_store_connector: 'Membaca toko website',
}

function read(file) {
  return readFileSync(file, 'utf8')
}

function stripQuotes(s) {
  return s.trim().replace(/^["']|["']$/g, '').trim()
}

function cleanInline(s) {
  let out = s.replace(/`/g, '').replace(/\[PERLU VERIFIKASI BE\]/g, '').replace(/\s+/g, ' ').trim()
  for (const [re, word] of GLOSSARY) out = out.replace(re, word)
  return out
}

function sectionLines(text, startRe, stopRe) {
  const lines = text.split(/\r?\n/)
  const start = lines.findIndex((l) => startRe.test(l))
  if (start < 0) return []
  const out = []
  for (const line of lines.slice(start + 1)) {
    if (stopRe.test(line)) break
    out.push(line)
  }
  return out
}

function parseFields(userText) {
  const lines = userText.split(/\r?\n/)
  const start = lines.findIndex((l) => /ditanyakan saat onboarding/i.test(l))
  if (start < 0) return []
  const fields = []
  let started = false
  for (const line of lines.slice(start + 1)) {
    const s = line.trim()
    if (!started) {
      if (/^[-*]\s*`?\{\{/.test(s)) started = true
      else if (/^(#|\*\*|<)/.test(s)) break
      else continue
    }
    if (/^(#|\*\*Default|\*\*Tidak ditanyakan|Berdefault|Default \(|Tidak ditanyakan|Punya default)/i.test(s)) break
    const m = s.match(/^[-*]\s*`?\{\{([a-z0-9_]+)\}\}`?\s*:\s*(.*)$/)
    if (!m || SYSTEM_FIELDS.has(m[1])) continue
    const key = m[1]
    const [label, help] = DATA.role_field_info[key] ?? FIELD_LABELS[key] ?? [plain(key), '']
    fields.push({ key, label, help, default: defaultText(m[2]) })
  }
  return fields
}

// The BFF owns the cleaning rules (package_data.clean_role_default); ask it so a fixture default can never drift
// from the API's. A `{{var}}` stays raw here: the client turns it into a plain hint.
function cleanDefaults(values) {
  if (!values.length) return values
  const script = `
import json, sys
sys.path.insert(0, r"${bffDir.replace(/\\/g, '\\\\')}")
import package_data
print(json.dumps([package_data.clean_role_default(v) for v in json.load(sys.stdin)], ensure_ascii=False))
`
  return JSON.parse(execFileSync('python', ['-c', script], { input: JSON.stringify(values), encoding: 'utf8', maxBuffer: 16 * 1024 * 1024 }))
}

function defaultText(raw) {
  let s = raw.trim()
  if (s.startsWith('`') && s.endsWith('`') && s.length > 2) s = s.slice(1, -1).trim()
  if (s.length >= 2 && s[0] === s[s.length - 1] && (s[0] === '"' || s[0] === "'")) s = s.slice(1, -1).trim()
  if (s === '-' || s === '–' || s === '—' || s === 'kosong' || s.startsWith('– ')) return ''
  return s
}

function parseCodeList(text, key) {
  const lines = text.split(/\r?\n/)
  const at = lines.findIndex((l) => l.replace(/#.*$/, '').trim() === `${key}:`)
  if (at < 0) return []
  const out = []
  for (const line of lines.slice(at + 1)) {
    if (/^[a-z_]+:/.test(line)) break
    const m = line.match(/^\s*-\s*([a-z0-9_]+)/)
    if (m) out.push(m[1])
  }
  return out
}

function labeled(map, code) {
  return map[code] ?? plain(code)
}

function parseChannels(config, code) {
  const lines = config.split(/\r?\n/)
  const at = lines.findIndex((l) => l.replace(/#.*$/, '').trim() === 'channels:')
  if (at < 0) return []
  const out = []
  let current = ''
  for (const line of lines.slice(at + 1)) {
    if (/^[a-z_]+:/.test(line)) break
    const top = line.match(/^ {2}([a-z_]+):\s*$/)
    if (top) {
      current = top[1]
      continue
    }
    const flag = line.match(/^ {4}enabled:\s*(.*)$/)
    if (!flag || !current || current === 'outbound_rules') continue
    const value = flag[1].replace(/\s+#.*$/, '').trim()
    if (value !== 'true') continue
    if (current === 'whatsapp' && code !== 'CS-01') continue
    if (!out.includes(current)) out.push(current)
  }
  return out
}

function parseSchedules(config) {
  const out = []
  const lines = config.split(/\r?\n/)
  for (let i = 0; i < lines.length; i++) {
    const id = lines[i].match(/^\s*- id:\s*([a-z0-9_]+)/)
    if (!id) continue
    let when = ''
    let enabled = true
    for (let j = i + 1; j < Math.min(i + 8, lines.length); j++) {
      if (/^\s*- id:/.test(lines[j]) || !/^\s{6,}\S/.test(lines[j])) break
      const off = lines[j].match(/^\s*enabled:\s*(false|true)\b/)
      if (off) enabled = off[1] === 'true'
      const sched = lines[j].match(/^\s*schedule:\s*(.*)$/)
      if (!sched) continue
      const raw = sched[1]
      const comment = raw.match(/#\s*default:\s*(.*)$/)
      when = comment ? comment[1].replace(/\s+#.*$/, '').trim() : stripQuotes(raw.replace(/\s*#.*$/, ''))
      when = when.replace(/\{\{[a-z0-9_]+\}\}/gi, 'sesuai pengaturan')
    }
    if (!enabled) continue
    const info = DATA.schedule_info[id[1]] ?? {}
    out.push({ id: id[1], title: info.title ?? SCHEDULE_TITLES[id[1]] ?? plain(id[1]), when: info.when ?? cleanInline(when || 'Sesuai pengaturan') })
  }
  return out
}

function parseTools(config) {
  const lines = config.split(/\r?\n/)
  const at = lines.findIndex((l) => l.replace(/#.*$/, '').trim() === 'allowed_tools:')
  if (at < 0) return []
  const unavailable = []
  for (const line of lines.slice(at + 1)) {
    if (/^[a-z_]+:/.test(line)) break
    const name = line.match(/^\s*- name:\s*([a-z0-9_]+)/)
    if (!name) continue
    const info = DATA.tool_info[name[1]]
    if (info) {
      if (info[1] === 'unavailable') unavailable.push(info[0])
    } else {
      unavailable.push(TOOL_LABELS[name[1]] ?? plain(name[1]))
    }
  }
  return [...new Set(unavailable)]
}

function parseSkillOrder(config) {
  const lines = config.split(/\r?\n/)
  const at = lines.findIndex((l) => l.replace(/#.*$/, '').trim() === 'skills:')
  if (at < 0) return []
  const out = []
  for (const line of lines.slice(at + 1)) {
    if (/^[a-z_]+:/.test(line)) break
    const m = line.match(/^\s*-\s*([a-z0-9-]+)\s*$/)
    if (m) out.push(m[1])
  }
  return out
}

function parseSkill(file) {
  const text = read(file)
  const name = (text.match(/^name:\s*([a-z0-9-]+)/m) ?? [])[1] ?? path.basename(path.dirname(file))
  let desc = (text.match(/^description:\s*(.*)$/m) ?? [])[1] ?? ''
  desc = desc.trim()
  if (desc.length >= 2 && desc[0] === desc[desc.length - 1] && (desc[0] === '"' || desc[0] === "'")) desc = desc.slice(1, -1).trim()
  desc = desc.replace(/\s+/g, ' ')
  if (desc.length > 320) desc = desc.slice(0, 319).trimEnd() + '…'
  const title = (text.match(/^#\s+(.+)$/m) ?? [])[1] ?? plain(name)
  return {
    name,
    title: DATA.skill_titles[name] ?? title.replace(/`/g, '').replace(/\s+/g, ' ').trim().slice(0, 60),
    description: DATA.skill_descriptions[name] ?? desc,
    content: `---\nname: ${name}\ndescription: ${desc.slice(0, 200)}\n---\n\n# ${title.replace(/`/g, '')}\n\n${desc}\n`,
  }
}

const packages = []
const skillSets = {}
for (const divisionDir of readdirSync(root)) {
  const divisionPath = path.join(root, divisionDir)
  if (!statSync(divisionPath).isDirectory()) continue
  const division = DATA.divisions[divisionDir] ?? DIVISIONS[divisionDir] ?? { id: divisionDir.toLowerCase().replace(/[^a-z0-9]+/g, '-'), name: divisionDir }
  for (const roleDir of readdirSync(divisionPath)) {
    const rolePath = path.join(divisionPath, roleDir)
    if (!statSync(rolePath).isDirectory()) continue
    const code = (roleDir.match(/^([A-Z]+-\d+)_/) ?? [])[1]
    if (!code) continue
    const config = read(path.join(rolePath, 'config.yaml'))
    const user = read(path.join(rolePath, 'USER.md'))
    const soul = read(path.join(rolePath, 'SOUL.md'))
    const roleName = (config.match(/^role_name:\s*(.*)$/m) ?? [])[1]?.trim() ?? code
    const tierRaw = ((config.match(/^model_tier:\s*(.*)$/m) ?? [])[1] ?? 'Balanced').replace(/#.*$/, '').trim().toLowerCase()
    const tier = tierRaw.includes('advanced') ? 'advanced' : tierRaw.includes('multimodal') ? 'multimodal' : tierRaw.includes('fast') ? 'fast' : 'balanced'
    const text = DATA.roles[code] ?? ROLE_TEXT[code] ?? { title: roleName, summary: '' }
    const skillsDir = path.join(rolePath, 'skills')
    const available = readdirSync(skillsDir).filter((d) => statSync(path.join(skillsDir, d)).isDirectory())
    const order = parseSkillOrder(config)
    const ordered = [...available].sort()
    const skills = ordered.map((s) => parseSkill(path.join(skillsDir, s, 'SKILL.md')))
    const approvals = parseCodeList(config, 'approval_required_actions').map((c) => labeled(DATA.approvals, c))
    const human = parseCodeList(config, 'restricted_human_only_actions').map((c) => labeled(DATA.human, c))
    const tools = parseTools(config)
    packages.push({
      id: code,
      kind: 'package',
      name: text.title,
      role: text.title,
      team: division.name,
      color: text.color ?? COLORS[packages.length % COLORS.length],
      description: text.summary,
      code,
      division,
      title: text.title,
      summary: text.summary,
      skills: skills.map(({ name, title, description }) => ({ name, title, description })),
      fields: parseFields(user),
      channels: parseChannels(config, code),
      schedules: parseSchedules(config),
      approvals,
      human_only: human,
      knowledge: {
        allowed: parseCodeList(config, 'allowed_kb').map((k) => labeled(DATA.knowledge, k)),
        denied: parseCodeList(config, 'denied_kb').map((k) => labeled(DATA.knowledge, k)),
      },
      model_tier: tier,
      tools_unavailable: tools,
      default_name: DATA.default_names[code]?.[0] ?? '',
      name_alternates: DATA.default_names[code]?.[1] ?? [],
    })
    skillSets[code] = skills
  }
}

// Role-field defaults are cleaned by the BFF data layer, batched in one call.
const rawDefaults = packages.flatMap((p) => p.fields.map((f) => f.default))
const cleanedDefaults = cleanDefaults(rawDefaults)
let defaultAt = 0
for (const pkg of packages) for (const field of pkg.fields) field.default = cleanedDefaults[defaultAt++]

packages.sort((a, b) => a.id.localeCompare(b.id))

const PROFILE_FIELDS = DATA.business_fields

// Every sector in the mapping file (22 today), exactly as the BFF serves them (same file: templates/karyawan-ai/industry_mapping.json).
// Role lists stay limited to the packages this release ships, so a fixture never shows a role that cannot be hired.
const MAPPING = JSON.parse(read(path.join(root, 'industry_mapping.json')))
const KNOWN = new Set(packages.map((p) => p.code))
const knownRoles = (codes) => (Array.isArray(codes) ? codes.filter((c) => KNOWN.has(c)) : [])
const PACKAGE_SECTORS = (MAPPING.sectors ?? []).map((sector) => {
  const relevance = sector.template_relevance ?? {}
  return {
    id: String(sector.id),
    name_id: String(sector.name_id),
    example_needs_id: String(sector.example_needs_id ?? ''),
    special_boundary_id: String(sector.special_boundary_id ?? ''),
    onboarding_auto_select_roles: knownRoles(sector.onboarding_auto_select_roles),
    template_relevance: {
      sangat_relevan: knownRoles(relevance.sangat_relevan),
      relevan: knownRoles(relevance.relevan),
      opsional: knownRoles(relevance.opsional),
    },
  }
})

const header = `// AUTO-GENERATED by scripts/gen-package-fixtures.mjs. Do not edit by hand.
// DEV ONLY: read by mock-api.ts when VITE_MOCK_API=1. Never imported by a production entry point.
import type { Raw } from './bff'

`
const body = [
  `export const PACKAGE_TEMPLATES: Raw[] = ${JSON.stringify(packages, null, 2)}\n`,
  `export const PACKAGE_SKILLS: Record<string, { name: string; title: string; description: string; content: string }[]> = ${JSON.stringify(skillSets, null, 2)}\n`,
  `export const PACKAGE_PROFILE_FIELDS = ${JSON.stringify(PROFILE_FIELDS, null, 2)}\n`,
  `export const PACKAGE_SECTORS = ${JSON.stringify(PACKAGE_SECTORS, null, 2)}\n`,
].join('\n')

writeFileSync(outFile, header + body, 'utf8')
const skillCount = Object.values(skillSets).reduce((n, s) => n + s.length, 0)
console.log(`Wrote ${path.relative(process.cwd(), outFile)}: ${packages.length} packages, ${skillCount} skills, ${PACKAGE_SECTORS.length} sectors.`)
