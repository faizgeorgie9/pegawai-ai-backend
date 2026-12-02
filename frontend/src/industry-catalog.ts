// Katalog jenis usaha untuk onboarding awal (halaman #/mulai).
// Berkas ini satu-satunya tempat mengubah daftar. Tidak ada kode di sini; layar membacanya apa adanya.
//
// Cara baca:
//  * Industry  = satu pilihan "jenis usaha" (kartu di langkah 1).
//  * Division  = bagian kerja dalam usaha itu. Divisi yang punya >= 2 pegawai terpilih ikut dibuatkan Tim
//                (grup chat) bernama "Tim <label divisi>".
//  * Employee  = satu pegawai yang disarankan.
//      - status 'ready'   : `template` adalah id di GET /templates BFF. Lima pegawai bawaan memakai id lama
//                           (rian, budi, diana, siti, hendra); pegawai paket memakai kode peran (CS-01, ...).
//                           Kartu hanya bisa dipilih bila id itu benar-benar dikembalikan BFF.
//      - status 'planned' : belum ada paketnya. Hanya tampil sebagai baris "Segera hadir"; tidak bisa dicentang.
//                           Semua 20 peran paket sudah ada. `planned` disisakan untuk peran berikutnya.
//
// Aturan teks (untuk pemilik usaha non-teknis): bahasa Indonesia sehari-hari; tanpa istilah teknis
// (prompt, model, token, template, SOUL, agen); `title` = apa yang dikerjakan, bukan nama jabatan Inggris.
// Menambah pegawai siap pakai: pastikan kodenya ada di GET /templates, lalu satu baris `ready(...)` di sini.

export type EmployeeStatus = 'ready' | 'planned'

export interface CatalogEmployee {
  status: EmployeeStatus
  template: string // id/kode template BFF bila status 'ready'; '' bila 'planned'
  plan: string // kode rencana bila status 'planned'; '' bila 'ready'
  title: string // tugasnya, bahasa awam, <= 40 huruf
  why: string // satu kalimat: kenapa cocok untuk usaha ini, <= 90 huruf
  preselect: boolean // sudah tercentang saat langkah 2 dibuka (hanya berlaku bila 'ready')
}

export interface CatalogDivision {
  id: string
  label: string // nama divisi di layar, juga dipakai untuk nama Tim ("Tim Pemasaran")
  blurb: string // satu kalimat apa yang dikerjakan divisi ini
  employees: CatalogEmployee[]
}

export interface Industry {
  id: string
  label: string // judul kartu, <= 32 huruf
  examples: string // contoh usaha, <= 60 huruf
  divisions: CatalogDivision[]
}

const ready = (template: string, title: string, why: string, preselect = false): CatalogEmployee => ({ status: 'ready', template, plan: '', title, why, preselect })
const div = (id: string, label: string, blurb: string, employees: CatalogEmployee[]): CatalogDivision => ({ id, label, blurb, employees })

// Judul tetap per template (sama dengan ROLE_LABELS di ui.tsx, supaya semua industri memakai kata yang sama).
const T = {
  rian: 'Penulis naskah dan caption',
  budi: 'Perancang visual',
  diana: 'Penilai mutu konten',
  siti: 'Penjawab pelanggan',
  hendra: 'Ketua layanan pelanggan',
  'CS-01': 'Layanan pelanggan',
  'OPS-01': 'Admin penjualan',
  'OPS-02': 'Staf stok & belanja',
  'OPS-03': 'Analis penjualan',
  'OPS-04': 'Administrasi usaha',
  'CRE-01': 'Strategi konten',
  'CRE-02': 'Penulis konten',
  'CRE-03': 'Desainer grafis',
  'CRE-04': 'Pembuat video',
  'FIN-01': 'Pembukuan keuangan',
  'HR-01': 'SDM & rekrutmen',
  'MGT-01': 'Manajer proyek',
  'MGT-02': 'Asisten pribadi',
  'MKT-01': 'Strategi pemasaran',
  'MKT-02': 'Ahli SEO',
  'MKT-03': 'Iklan digital',
  'MKT-04': 'Pemasaran email',
  'MKT-05': 'Pencari pelanggan',
  'TEC-01': 'Pembuat halaman',
  'TEC-02': 'Pengembang web',
}

const MARKETING = 'Pemasaran & Penjualan'
const CONTENT = 'Konten & Kreatif'
const SUPPORT = 'Layanan Pelanggan'
const OPS = 'Operasional Bisnis'
const FINANCE = 'Keuangan'
const PEOPLE = 'SDM & Rekrutmen'
const MANAGEMENT = 'Manajemen'
const TECH = 'Teknologi'

export const INDUSTRIES: Industry[] = [
  {
    id: 'fashion',
    label: 'Fashion dan pakaian',
    examples: 'Butik, distro, toko baju online',
    divisions: [
      div('pemasaran', MARKETING, 'Membuat tulisan, gambar, dan jadwal posting untuk koleksi Anda.', [
        ready('rian', T.rian, 'Menulis caption produk dan teks promo koleksi baru.', true),
        ready('budi', T.budi, 'Merancang tampilan foto, carousel, dan banner koleksi.', true),
        ready('diana', T.diana, 'Memeriksa tulisan sebelum diposting agar tidak ada klaim berlebihan.'),
        ready('MKT-03', T['MKT-03'], 'Mengatur iklan Instagram dan Google untuk koleksi baru.'),
      ]),
      div('konten', CONTENT, 'Menulis dan merancang isi media sosial.', [
        ready('CRE-02', T['CRE-02'], 'Menulis caption, deskripsi produk, dan teks promo.'),
        ready('CRE-03', T['CRE-03'], 'Membuat poster, carousel, dan animasi promosi.'),
        ready('CRE-04', T['CRE-04'], 'Menyusun ide dan naskah video pendek untuk Reels.'),
      ]),
      div('layanan-pelanggan', SUPPORT, 'Menjawab pelanggan yang bertanya lewat WhatsApp.', [
        ready('CS-01', T['CS-01'], 'Menjawab pertanyaan ukuran, stok, ongkir, dan retur.'),
        ready('siti', T.siti, 'Menjawab pertanyaan ukuran, stok, ongkir, dan retur.', true),
        ready('hendra', T.hendra, 'Menangani komplain barang cacat dan permintaan refund.'),
      ]),
      div('operasional', OPS, 'Mengurus pesanan dan stok.', [
        ready('OPS-01', T['OPS-01'], 'Mencatat pesanan dan mengecek status pengiriman.'),
        ready('OPS-02', T['OPS-02'], 'Menghitung stok dan menyiapkan daftar belanja.'),
      ]),
      div('keuangan', FINANCE, 'Mencatat uang masuk dan keluar.', [
        ready('FIN-01', T['FIN-01'], 'Mencatat penjualan, mencocokkan transfer, dan membuat laporan.'),
      ]),
    ],
  },
  {
    id: 'fnb',
    label: 'Makanan dan minuman',
    examples: 'Kafe, restoran, katering, kedai',
    divisions: [
      div('pemasaran', MARKETING, 'Membuat promo menu dan cerita tempat Anda.', [
        ready('rian', T.rian, 'Menulis caption menu baru, promo, dan cerita tentang tempat Anda.', true),
        ready('budi', T.budi, 'Merancang foto menu dan poster promo.', true),
        ready('MKT-03', T['MKT-03'], 'Mengatur iklan untuk menu atau promo baru.'),
      ]),
      div('konten', CONTENT, 'Mengisi media sosial dengan foto dan video.', [
        ready('CRE-02', T['CRE-02'], 'Menulis caption dan deskripsi menu.'),
        ready('CRE-04', T['CRE-04'], 'Menyusun ide video menu dan suasana tempat.'),
      ]),
      div('layanan-pelanggan', SUPPORT, 'Menjawab pelanggan yang bertanya lewat WhatsApp.', [
        ready('CS-01', T['CS-01'], 'Menjawab pertanyaan menu, jam buka, reservasi, dan pesan antar.'),
        ready('siti', T.siti, 'Menjawab pertanyaan menu, jam buka, reservasi, dan pesan antar.', true),
        ready('hendra', T.hendra, 'Menangani komplain pesanan salah atau terlambat.'),
      ]),
      div('operasional', OPS, 'Mengurus pesanan, reservasi, dan stok bahan.', [
        ready('OPS-01', T['OPS-01'], 'Mencatat pesanan dan reservasi yang masuk.'),
        ready('OPS-02', T['OPS-02'], 'Mengingatkan bahan yang hampir habis.'),
      ]),
      div('keuangan', FINANCE, 'Mencatat penjualan dan biaya harian.', [
        ready('FIN-01', T['FIN-01'], 'Mencatat penjualan harian dan membuat laporan sederhana.'),
      ]),
    ],
  },
  {
    id: 'jasa',
    label: 'Jasa dan salon',
    examples: 'Salon, barbershop, spa, bengkel, laundry',
    divisions: [
      div('pemasaran', MARKETING, 'Membuat promo layanan dan paket.', [
        ready('rian', T.rian, 'Menulis caption layanan, promo paket, dan testimoni.', true),
        ready('budi', T.budi, 'Merancang poster promo dan foto sebelum-sesudah.', true),
        ready('MKT-03', T['MKT-03'], 'Mengatur iklan untuk layanan atau paket baru.'),
      ]),
      div('layanan-pelanggan', SUPPORT, 'Menjawab pelanggan dan mengatur janji.', [
        ready('CS-01', T['CS-01'], 'Menjawab pertanyaan layanan, harga, dan jam buka.'),
        ready('siti', T.siti, 'Menjawab pertanyaan layanan, harga, dan jam buka.', true),
        ready('hendra', T.hendra, 'Menangani keluhan pelanggan yang tidak puas.'),
      ]),
      div('operasional', OPS, 'Mengatur jadwal dan data pelanggan.', [
        ready('OPS-01', T['OPS-01'], 'Mencatat booking dan mengingatkan pelanggan sebelum janji.'),
        ready('OPS-04', T['OPS-04'], 'Merapikan data pelanggan dan dokumen usaha.'),
      ]),
      div('keuangan', FINANCE, 'Mencatat pemasukan harian.', [
        ready('FIN-01', T['FIN-01'], 'Mencatat pemasukan dan biaya operasional harian.'),
      ]),
      div('karyawan', PEOPLE, 'Merapikan jadwal dan data karyawan.', [
        ready('HR-01', T['HR-01'], 'Merapikan absensi dan jadwal shift karyawan.'),
      ]),
    ],
  },
  {
    id: 'pendidikan',
    label: 'Kursus dan pendidikan',
    examples: 'Bimbel, kursus bahasa, pelatihan, sekolah musik',
    divisions: [
      div('pemasaran', MARKETING, 'Mengajak calon siswa mendaftar.', [
        ready('rian', T.rian, 'Menulis caption program, jadwal kelas, dan cerita siswa.', true),
        ready('budi', T.budi, 'Merancang poster pendaftaran dan infografis materi.', true),
        ready('diana', T.diana, 'Memeriksa tulisan agar janji hasil belajar tidak berlebihan.'),
        ready('MKT-03', T['MKT-03'], 'Mengatur iklan pendaftaran siswa baru.'),
      ]),
      div('konten', CONTENT, 'Membuat materi edukasi untuk media sosial.', [
        ready('CRE-02', T['CRE-02'], 'Menulis artikel dan materi edukasi yang mudah dibaca.'),
      ]),
      div('layanan-pelanggan', SUPPORT, 'Menjawab calon siswa dan orang tua lewat WhatsApp.', [
        ready('CS-01', T['CS-01'], 'Menjawab pertanyaan program, biaya, dan jadwal.'),
        ready('siti', T.siti, 'Menjawab pertanyaan program, biaya, dan jadwal.', true),
      ]),
      div('operasional', OPS, 'Mengurus data pendaftar dan tagihan.', [
        ready('OPS-04', T['OPS-04'], 'Mengingatkan jadwal kelas dan iuran bulanan.'),
      ]),
      div('keuangan', FINANCE, 'Mencatat pembayaran siswa.', [
        ready('FIN-01', T['FIN-01'], 'Mencatat pembayaran dan menandai tagihan tertunggak.'),
      ]),
      div('karyawan', PEOPLE, 'Menyiapkan lowongan pengajar.', [
        ready('HR-01', T['HR-01'], 'Menyiapkan lowongan dan menyaring pelamar pengajar.'),
      ]),
    ],
  },
  {
    id: 'properti',
    label: 'Properti',
    examples: 'Agen properti, developer kecil, kos, sewa',
    divisions: [
      div('pemasaran', MARKETING, 'Memasarkan unit yang dijual atau disewakan.', [
        ready('rian', T.rian, 'Menulis deskripsi unit dan iklan.', true),
        ready('budi', T.budi, 'Merancang brosur dan poster unit.', true),
        ready('MKT-05', T['MKT-05'], 'Mencari dan menghubungi calon pembeli yang cocok.'),
      ]),
      div('konten', CONTENT, 'Membuat video tur singkat unit.', [
        ready('CRE-04', T['CRE-04'], 'Menyusun ide video tur singkat unit.'),
      ]),
      div('layanan-pelanggan', SUPPORT, 'Menjawab calon pembeli atau penyewa lewat WhatsApp.', [
        ready('CS-01', T['CS-01'], 'Menjawab pertanyaan harga, lokasi, dan jadwal lihat unit.'),
        ready('siti', T.siti, 'Menjawab pertanyaan harga, lokasi, dan jadwal lihat unit.', true),
        ready('hendra', T.hendra, 'Menangani keluhan dan negosiasi yang rumit.'),
      ]),
      div('operasional', OPS, 'Mencatat calon pembeli dan jadwal survei.', [
        ready('OPS-01', T['OPS-01'], 'Mencatat calon pembeli dan jadwal survei unit.'),
      ]),
      div('keuangan', FINANCE, 'Mencatat pembayaran dan tagihan sewa.', [
        ready('FIN-01', T['FIN-01'], 'Mencatat uang masuk dan pengingat tagihan sewa.'),
      ]),
    ],
  },
  {
    id: 'klinik',
    label: 'Kesehatan dan klinik',
    examples: 'Klinik, apotek, klinik kecantikan, dokter gigi',
    divisions: [
      div('pemasaran', MARKETING, 'Membuat konten edukasi dan promo layanan.', [
        ready('rian', T.rian, 'Menulis konten edukasi dan promo layanan dengan bahasa yang sopan.', true),
        ready('budi', T.budi, 'Merancang infografis edukasi dan poster layanan.', true),
        ready('diana', T.diana, 'Memeriksa tulisan agar tidak ada klaim kesehatan yang berlebihan.', true),
      ]),
      div('layanan-pelanggan', SUPPORT, 'Menjawab pasien dan calon pasien lewat WhatsApp.', [
        ready('CS-01', T['CS-01'], 'Menjawab pertanyaan layanan, jam praktik, dan cara mendaftar.'),
        ready('siti', T.siti, 'Menjawab pertanyaan layanan, jam praktik, dan cara mendaftar.', true),
      ]),
      div('operasional', OPS, 'Mengatur janji temu dan data pasien.', [
        ready('OPS-04', T['OPS-04'], 'Mencatat janji pasien dan mengingatkan sebelum jadwal.'),
      ]),
      div('keuangan', FINANCE, 'Mencatat pembayaran layanan.', [
        ready('FIN-01', T['FIN-01'], 'Mencatat pembayaran dan membuat laporan harian.'),
      ]),
      div('karyawan', PEOPLE, 'Menyiapkan jadwal tenaga kerja.', [
        ready('HR-01', T['HR-01'], 'Merapikan absensi dan jadwal shift tenaga kerja.'),
      ]),
    ],
  },
  {
    id: 'toko',
    label: 'Toko online dan produk',
    examples: 'Kosmetik, elektronik, perlengkapan rumah, oleh-oleh',
    divisions: [
      div('pemasaran', MARKETING, 'Membuat promo dan tampilan produk.', [
        ready('rian', T.rian, 'Menulis deskripsi produk dan caption promo.', true),
        ready('budi', T.budi, 'Merancang foto produk dan banner promo.', true),
        ready('MKT-01', T['MKT-01'], 'Menyusun rencana promosi bulanan untuk produk.'),
        ready('MKT-03', T['MKT-03'], 'Mengatur iklan Instagram dan Google.'),
      ]),
      div('konten', CONTENT, 'Membuat isi media sosial dan marketplace.', [
        ready('CRE-02', T['CRE-02'], 'Menulis caption, deskripsi produk, dan artikel.'),
        ready('CRE-03', T['CRE-03'], 'Membuat foto produk, banner, dan carousel.'),
      ]),
      div('layanan-pelanggan', SUPPORT, 'Menjawab pembeli yang bertanya lewat WhatsApp.', [
        ready('CS-01', T['CS-01'], 'Menjawab pertanyaan produk, stok, ongkir, dan retur.'),
        ready('siti', T.siti, 'Menjawab pertanyaan produk, stok, ongkir, dan retur.', true),
        ready('hendra', T.hendra, 'Menangani komplain barang rusak dan refund.'),
      ]),
      div('operasional', OPS, 'Mengurus pesanan dan stok.', [
        ready('OPS-01', T['OPS-01'], 'Mencatat pesanan dan mengecek status pengiriman.'),
        ready('OPS-02', T['OPS-02'], 'Menghitung stok dan menyiapkan daftar belanja.'),
      ]),
      div('keuangan', FINANCE, 'Mencatat penjualan dan biaya.', [
        ready('FIN-01', T['FIN-01'], 'Mencocokkan pencairan marketplace dan membuat laporan.'),
      ]),
      div('teknologi', TECH, 'Membuat halaman promo produk.', [
        ready('TEC-01', T['TEC-01'], 'Menyusun halaman promosi dan memeriksanya sebelum tayang.'),
      ]),
    ],
  },
  {
    id: 'umkm',
    label: 'Usaha lain',
    examples: 'Bila belum ada yang cocok, mulai dari yang paling umum',
    divisions: [
      div('pemasaran', MARKETING, 'Membuat tulisan dan gambar untuk media sosial.', [
        ready('rian', T.rian, 'Menulis caption dan teks promo.', true),
        ready('budi', T.budi, 'Merancang gambar dan poster promo.', true),
        ready('MKT-01', T['MKT-01'], 'Menyusun rencana pemasaran sederhana per bulan.'),
      ]),
      div('konten', CONTENT, 'Menyusun arah konten.', [
        ready('CRE-01', T['CRE-01'], 'Menyusun tema dan kalender konten tiap bulan.'),
      ]),
      div('layanan-pelanggan', SUPPORT, 'Menjawab pelanggan yang bertanya lewat WhatsApp.', [
        ready('CS-01', T['CS-01'], 'Menjawab pertanyaan pelanggan dengan sopan.'),
        ready('siti', T.siti, 'Menjawab pertanyaan pelanggan dengan sopan.', true),
      ]),
      div('operasional', OPS, 'Merapikan dokumen dan laporan.', [
        ready('OPS-04', T['OPS-04'], 'Merapikan data administrasi dan laporan rutin.'),
      ]),
      div('keuangan', FINANCE, 'Mencatat uang masuk dan keluar.', [
        ready('FIN-01', T['FIN-01'], 'Mencatat transaksi dan menyiapkan laporan keuangan.'),
      ]),
      div('manajemen', MANAGEMENT, 'Mengatur rencana dan jadwal pemilik.', [
        ready('MGT-01', T['MGT-01'], 'Membagi pekerjaan dan memantau tenggat.'),
        ready('MGT-02', T['MGT-02'], 'Menyiapkan jadwal, brief rapat, dan ringkasan harian.'),
      ]),
      div('teknologi', TECH, 'Membuat halaman promosi.', [
        ready('TEC-01', T['TEC-01'], 'Menyusun halaman promosi dan memeriksanya sebelum tayang.'),
      ]),
    ],
  },
]

export const industryById = (id: string): Industry | undefined => INDUSTRIES.find((i) => i.id === id)
