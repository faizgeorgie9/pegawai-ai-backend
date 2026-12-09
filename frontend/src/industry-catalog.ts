// Bidang usaha untuk onboarding (#/mulai) dan urutan peran di dalamnya.
//
// Daftar sektor beserta peran inti dan tingkat relevansinya datang dari BFF (GET /templates -> `sectors`,
// dibangun dari templates/karyawan-ai/industry_mapping.json, schema 1.1.0: 22 sektor). Berkas ini tidak
// menyimpan salinan katalog itu: hanya menetapkan urutan kelompok, kata yang dilihat pemilik usaha, dan cara
// membaca daftar peran. Menambah sektor = mengubah berkas JSON, bukan berkas ini.
//
// Aturan teks: bahasa Indonesia sehari-hari, tanpa istilah teknis; setiap peran yang tampil pasti bisa
// dibuat (kode peran yang tidak ada di paket dibuang oleh BFF, jadi tidak ada baris "Belum tersedia").

import type { Sector, Template } from './bff'

export type RelevanceKey = keyof Sector['template_relevance']

export interface RoleGroup {
  key: RelevanceKey
  label: string
  hint: string
  collapsed: boolean
}

// Dua kelompok pertama tampil terbuka; yang opsional dilipat supaya layar tidak penuh.
export const ROLE_GROUPS: RoleGroup[] = [
  { key: 'sangat_relevan', label: 'Sangat relevan', hint: 'Paling sering dipakai usaha seperti Anda.', collapsed: false },
  { key: 'relevan', label: 'Relevan', hint: 'Berguna bila bagian ini juga Anda kerjakan.', collapsed: false },
  { key: 'opsional', label: 'Opsional', hint: 'Bisa ditambahkan kapan saja nanti.', collapsed: true },
]

export interface RoleRow {
  code: string
  tpl: Template
  preselect: boolean // dicentang otomatis saat sektor ini dipilih
}

export interface RoleSection extends RoleGroup {
  rows: RoleRow[]
}

/** Satu peran muncul sekali saja, di kelompok relevansi pertamanya, urut seperti katalog. */
export function roleSections(sector: Sector | undefined, byId: Map<string, Template>): RoleSection[] {
  if (!sector) return []
  const auto = new Set(sector.onboarding_auto_select_roles)
  const seen = new Set<string>()
  return ROLE_GROUPS.map((group) => {
    const rows: RoleRow[] = []
    for (const code of sector.template_relevance[group.key] ?? []) {
      const tpl = byId.get(code)
      if (!tpl || seen.has(code)) continue
      seen.add(code)
      rows.push({ code, tpl, preselect: auto.has(code) })
    }
    return { ...group, rows }
  }).filter((section) => section.rows.length > 0)
}

/** Jumlah peran yang disarankan untuk sektor ini, dipakai sebagai petunjuk kecil di kartu. */
export const suggestedCount = (sector: Sector) => sector.onboarding_auto_select_roles.length

/** Satu kelompok kartu pada layar pilih pegawai; `key` hanya dipakai untuk id judul dan aria. */
export interface PlainSection {
  key: string
  label: string
  hint: string
  collapsed: boolean
  rows: RoleRow[]
}

/**
 * "Usaha lain": semua peran siap pakai, dikelompokkan per divisi seperti urutan katalog, tanpa centang awal.
 * Dipakai saat pemilik usaha tidak menemukan bidangnya dan memilih pegawai sendiri.
 */
export function divisionSections(templates: Template[]): PlainSection[] {
  const groups = new Map<string, PlainSection>()
  for (const tpl of [...templates].filter((t) => t.kind === 'package' && t.code).sort((a, b) => a.code.localeCompare(b.code))) {
    const key = tpl.division?.id || tpl.team || 'lain'
    let group = groups.get(key)
    if (!group) {
      group = { key, label: tpl.division?.name || tpl.team || 'Pegawai lain', hint: '', collapsed: false, rows: [] }
      groups.set(key, group)
    }
    group.rows.push({ code: tpl.code, tpl, preselect: false })
  }
  return [...groups.values()]
}

/**
 * Nama sektor panjang membawa keterangan dalam tanda kurung, misalnya "Layanan Rumah Tangga & Jasa Teknisi
 * (Home Service: Cleaning, AC, Renovasi)". Kartu menampilkan bagian depan sebagai judul dan isi kurung sebagai
 * teks kecil, jadi baris kartu di grid tidak pernah melar.
 */
export function splitSectorName(name: string): { title: string; detail: string } {
  const at = name.indexOf('(')
  if (at < 0) return { title: name.trim(), detail: '' }
  return { title: name.slice(0, at).trim(), detail: name.slice(at + 1).replace(/\)\s*$/, '').trim() }
}

/** Pencarian kartu bidang usaha: cocokkan nama, contoh kebutuhan, dan batas khususnya. */
export function sectorMatches(sector: Sector, query: string): boolean {
  const q = query.trim().toLowerCase()
  if (!q) return true
  return [sector.name_id, sector.example_needs_id, sector.special_boundary_id].join(' ').toLowerCase().includes(q)
}

/**
 * Nama yang diisikan lebih dulu: saran pertama yang belum dipakai pegawai di ruang kerja ini.
 * BFF sudah memilihnya; ini menjaga layar tetap benar bila daftar pegawai berubah setelah template dibaca
 * (dan pada mode contoh).
 */
export function freeDefaultName(tpl: Template, taken: Set<string>): string {
  const choices = [tpl.default_name, ...tpl.name_alternates].filter((n) => n.trim() !== '')
  return choices.find((n) => !taken.has(n.trim().toLowerCase())) ?? tpl.default_name
}
