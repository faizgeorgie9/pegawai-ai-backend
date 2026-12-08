import { useMemo, useSyncExternalStore } from 'react'

// Hash router. The hash is the state, so refresh and back work.
// #/ beranda, #/obrolan (tabs; #/chat and #/grup are the old addresses, still read), #/obrolan/pegawai/<id>/<sesi?>,
// #/obrolan/grup/<id>, #/agen, #/agen/baru, #/agen/<id>, #/agen/<id>/ubah, #/pengaturan (and #/pengaturan/<bagian>),
// #/alat-admin (and its tools), #/aplikasi, #/pengetahuan, #/kanban (#/scheduler opens it too), #/marketing,
// #/uji (alias #/evaluasi; #/uji?case=V02 opens that case), #/aktivitas, #/cs, #/tools, #/computer-use,
// #/output (#/output?pegawai=<id>&jenis=<jenis>), #/pelanggan, #/pelanggan/<id>, #/mulai
export type Route =
  | { name: 'home' }
  | { name: 'bot'; id: string; sid?: string }
  | { name: 'chat' }
  | { name: 'grup-list' }
  | { name: 'grup'; id: string }
  | { name: 'aktivitas' }
  | { name: 'kanban' }
  | { name: 'agen' }
  | { name: 'agen-baru' }
  | { name: 'agen-detail'; id: string }
  | { name: 'agen-ubah'; id: string }
  | { name: 'pengaturan'; section?: string }
  | { name: 'alat-admin' }
  | { name: 'akun-ai' }
  | { name: 'tools' }
  | { name: 'aplikasi' }
  | { name: 'pengetahuan' }
  | { name: 'computer-use' }
  | { name: 'marketing' }
  | { name: 'cs' }
  | { name: 'uji'; case?: string }
  | { name: 'output' }
  | { name: 'pelanggan'; id?: string }
  | { name: 'mulai' }
  | { name: 'undangan'; token: string }

export function parse(hash: string): Route {
  const [path, query = ''] = hash.split('?')
  const p = path.replace(/^#\/?/, '').split('/').filter(Boolean).map(decodeURIComponent)
  // Obrolan: one address for the employee chat and the group chat, with the old #/chat and #/grup kept readable.
  if (p[0] === 'obrolan') {
    if (p[1] === 'grup') return p[2] ? { name: 'grup', id: p[2] } : { name: 'grup-list' }
    if (p[1] === 'pegawai') return p[2] ? { name: 'bot', id: p[2], sid: p[3] } : { name: 'chat' }
    return { name: 'chat' }
  }
  if ((p[0] === 'chat' || p[0] === 'bot') && p[1]) return { name: 'bot', id: p[1], sid: p[2] }
  if (p[0] === 'chat') return { name: 'chat' }
  if (p[0] === 'grup') return p[1] ? { name: 'grup', id: p[1] } : { name: 'grup-list' }
  if (p[0] === 'agen') {
    if (p[1] === 'baru') return { name: 'agen-baru' }
    if (p[1] && p[2] === 'ubah') return { name: 'agen-ubah', id: p[1] }
    if (p[1]) return { name: 'agen-detail', id: p[1] }
    return { name: 'agen' }
  }
  if (p[0] === 'alat-admin') {
    if (p[1] === 'uji') return { name: 'uji', case: new URLSearchParams(query).get('case') || undefined }
    if (p[1] === 'cs') return { name: 'cs' }
    if (p[1] === 'aktivitas') return { name: 'aktivitas' }
    if (p[1] === 'kemampuan') return { name: 'tools' }
    if (p[1] === 'komputer') return { name: 'computer-use' }
    if (p[1] === 'akun-ai') return { name: 'akun-ai' }
    return { name: 'alat-admin' }
  }
  if (p[0] === 'aktivitas') return { name: 'aktivitas' }
  if (p[0] === 'kanban') return { name: 'kanban' }
  if (p[0] === 'pengaturan') return { name: 'pengaturan', section: p[1] }
  if (p[0] === 'akun-ai') return { name: 'akun-ai' }
  if (p[0] === 'tools') return { name: 'tools' }
  if (p[0] === 'aplikasi') return { name: 'aplikasi' }
  if (p[0] === 'pengetahuan') return { name: 'pengetahuan' }
  if (p[0] === 'computer-use') return { name: 'computer-use' }
  if (p[0] === 'scheduler') return { name: 'kanban' } // the old Jadwal tab: schedules are now Tugas berulang on the board
  if (p[0] === 'marketing') return { name: 'marketing' }
  if (p[0] === 'cs') return { name: 'cs' }
  if (p[0] === 'uji' || p[0] === 'evaluasi') return { name: 'uji', case: new URLSearchParams(query).get('case') || undefined }
  if (p[0] === 'output') return { name: 'output' }
  if (p[0] === 'pelanggan') return { name: 'pelanggan', id: p[1] }
  if (p[0] === 'mulai') return { name: 'mulai' }
  // A public invite link: #/undangan/<token>. The screen is shown before login (see App.tsx).
  if (p[0] === 'undangan' && p[1]) return { name: 'undangan', token: p[1] }
  return { name: 'home' }
}

// The address an old bookmark or a stored link is sent to. Null when the hash is already the one this route owns.
// Only routes that moved are listed; everything else keeps its address.
export function canonicalPath(route: Route, query = ''): string | null {
  if (route.name === 'bot') return '/obrolan/pegawai/' + encodeURIComponent(route.id) + (route.sid ? '/' + encodeURIComponent(route.sid) : '')
  if (route.name === 'chat') return '/obrolan'
  if (route.name === 'grup-list') return '/obrolan/grup'
  if (route.name === 'grup') return '/obrolan/grup/' + encodeURIComponent(route.id)
  if (route.name === 'uji') return '/alat-admin/uji' + (route.case ? '?case=' + encodeURIComponent(route.case) : '')
  if (route.name === 'cs') return '/alat-admin/cs'
  if (route.name === 'aktivitas') return '/alat-admin/aktivitas'
  if (route.name === 'tools') return '/alat-admin/kemampuan'
  if (route.name === 'computer-use') return '/alat-admin/komputer'
  if (route.name === 'akun-ai') return '/alat-admin/akun-ai'
  if (route.name === 'pengaturan' && route.section === 'akun-ai') return '/alat-admin/akun-ai' + (query ? '?' + query : '')
  return null
}

const subscribe = (fn: () => void) => {
  window.addEventListener('hashchange', fn)
  return () => window.removeEventListener('hashchange', fn)
}

export function useRoute(): Route {
  const hash = useSyncExternalStore(subscribe, () => location.hash)
  return useMemo(() => parse(hash), [hash])
}

export function go(path: string, replace = false) {
  const h = '#' + path
  if (replace) {
    history.replaceState(null, '', h)
    window.dispatchEvent(new HashChangeEvent('hashchange')) // replaceState fires nothing by itself
  } else location.hash = h
}

export const botPath = (id: string, sid?: string) => `/obrolan/pegawai/${encodeURIComponent(id)}${sid ? '/' + encodeURIComponent(sid) : ''}`
export const groupPath = (id: string) => `/obrolan/grup/${encodeURIComponent(id)}`
export const agenPath = (id: string, sub?: 'ubah') => `/agen/${encodeURIComponent(id)}${sub ? '/' + sub : ''}`
export const pelangganPath = (id?: string) => `/pelanggan${id ? '/' + encodeURIComponent(id) : ''}`
export const outputPath = (f: { pegawai?: string; jenis?: string } = {}) => {
  const s = new URLSearchParams()
  if (f.pegawai) s.set('pegawai', f.pegawai)
  if (f.jenis) s.set('jenis', f.jenis)
  const t = s.toString()
  return `/output${t ? '?' + t : ''}`
}
