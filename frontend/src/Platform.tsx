import './admin.css'
import { useCallback, useEffect, useState } from 'react'
import { useAdminMode } from './adminMode'
import { api } from './bff'
import { CATALOG_TOTAL } from './ProductPicker'
import { ErrorLine } from './ui'
import { toolsetText } from './ui-extra'
import { Preparing } from './ai-alive'
import { BlockedBanner, CapChip, Empty, OFF_WHY, PageHead, useLoad } from './ui-basic'
import { TabTrack } from './tabs'
import './pages.css'
import { forwardOldConnectLink } from './connections'
import { go } from './router'
import type { Route } from './router'

const clean = (s: string) => s.replace(/^[^\p{L}\p{N}]+/u, '').trim()

// ---------- Tools / Plugins ----------
export function Tools() {
  const fn = useCallback(() => api.tools(), [])
  const t = useLoad(fn)
  useEffect(forwardOldConnectLink, [])
  const [slow, setSlow] = useState(false) // Hermes can be slow: after a while say so instead of loading for ever
  useEffect(() => {
    if (t.state !== 'loading') return setSlow(false)
    const id = window.setTimeout(() => setSlow(true), 8000)
    return () => window.clearTimeout(id)
  }, [t.state])

  type Row = { name: string; label: string; description: string; users: string[]; seen: number }
  const rows = new Map<string, Row>()
  const deny = new Set(t.data?.deny ?? [])
  const answered = t.data?.bots.filter((b) => b.ok) ?? []
  const failed = t.data?.bots.filter((b) => !b.ok) ?? []
  for (const b of answered)
    for (const ts of b.toolsets) {
      const [label, description] = toolsetText(ts.name, clean(ts.label), ts.description)
      const r = rows.get(ts.name) ?? { name: ts.name, label, description, users: [], seen: 0 }
      r.seen++
      if (ts.enabled) r.users.push(b.name)
      rows.set(ts.name, r)
    }
  const order = (r: Row) => (r.users.length ? 0 : deny.has(r.name) ? 2 : 1)
  const list = [...rows.values()].sort((a, b) => order(a) - order(b) || a.name.localeCompare(b.name))

  return (
    <div className="tab-body">
      <p className="tab-hint">Daftar ini hanya untuk melihat. Pengaturan tiap pegawai ada di halaman Pegawai AI.</p>
      {t.state === 'loading' && !slow && <Preparing what="kemampuan platform" min={240} />}
      {t.state === 'loading' && slow && <ErrorLine text="Daftar kemampuan belum bisa ditampilkan. Coba lagi sebentar." onRetry={t.retry} />}
      {t.state === 'error' && <ErrorLine text={t.error} onRetry={t.retry} />}
      {t.state === 'ok' && failed.length > 0 && (
        <div className="calm-note" role="status">
          <p>
            <b>Status kemampuan belum lengkap.</b> Layanan AI belum menjawab untuk {failed.length} pegawai, jadi kemampuannya belum
            diketahui. Daftar di bawah hanya memuat data yang sudah terbaca.
          </p>
          <button className="btn outline sm" onClick={t.retry}>
            Coba lagi
          </button>
        </div>
      )}
      {t.state === 'ok' && list.length === 0 && failed.length === 0 && <Empty title="Belum ada kemampuan">Belum ada pegawai yang bisa ditanya.</Empty>}
      <div className="table-wrap">
        <table className="plain">
          <thead><tr><th>Kemampuan dasar</th><th>Isi</th><th>Status</th></tr></thead>
          <tbody>
            <tr>
              <td data-label="Kemampuan dasar" className="rich"><b>Pencarian katalog dan pengetahuan</b></td>
              <td data-label="Isi" className="rich"><div>Server mencari {CATALOG_TOTAL.toLocaleString('id-ID')} produk katalog dan pengetahuan Colorbox sebelum pegawai AI menjawab, lalu mencatat sumbernya per tugas.</div></td>
              <td className="st-col" data-label="Status"><CapChip cap="ok" label="Berfungsi" /></td>
            </tr>
          </tbody>
        </table>
      </div>
      {list.length > 0 && (
        <div className="table-wrap">
          <table className="plain">
            <thead>
              <tr>
                <th>Kemampuan</th>
                <th>Isi</th>
                <th>Status</th>
                <th>Dipakai pegawai</th>
              </tr>
            </thead>
            <tbody>
              {list.map((r) => (
                <tr key={r.name}>
                  <td data-label="Kemampuan" className="rich">
                    <b>{r.label}</b>
                    <div className="quiet small">{r.name}</div>
                  </td>
                  <td data-label="Isi" className="rich"><div>{r.description || '–'}</div></td>
                  <td className="st-col rich" data-label="Status">
                    {r.users.length ? (
                      <CapChip cap="ok" label="Aktif" />
                    ) : deny.has(r.name) ? (
                      <>
                        <CapChip cap="blocked" />
                        <div className="quiet small">{OFF_WHY}</div>
                      </>
                    ) : (
                      <CapChip cap="none" label="Tidak dipakai" />
                    )}
                  </td>
                  <td data-label="Dipakai pegawai">{!r.users.length ? '–' : r.users.length === answered.length && answered.length > 1 ? `Semua pegawai (${answered.length})` : r.users.join(', ')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

// ---------- Computer Use ----------
export function ComputerUse() {
  return (
    <div className="tab-body">
      <BlockedBanner title="Komputer belum dibuka" reason="Sampai dibuka, tidak ada tugas yang bisa dijalankan." />
      <div className="cbox">
        <h2>Yang akan tampil di sini</h2>
        <ul className="plain">
          <li>Tugas: apa yang diminta dan oleh siapa.</li>
          <li>Status: menunggu, berjalan, selesai, atau dihentikan.</li>
          <li>Catatan: langkah yang dilakukan pegawai AI.</li>
        </ul>
      </div>
    </div>
  )
}

// ---------- Kemampuan: one page, three tabs ----------
const TABS = [
  { name: 'tools', label: 'Kemampuan', path: '/alat-admin/kemampuan' },
  { name: 'computer-use', label: 'Komputer', path: '/alat-admin/komputer' },
] as const

export function Kemampuan({ tab }: { tab: Extract<Route['name'], 'tools' | 'computer-use'> }) {
  const admin = useAdminMode()
  const tabs = TABS.filter((t) => admin || t.name !== 'computer-use' || tab === 'computer-use') // Computer Use is an admin screen; a direct link still opens it
  const i = tabs.findIndex((t) => t.name === tab)
  function onKey(e: React.KeyboardEvent) {
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!d) return
    e.preventDefault()
    const n = tabs[(i + d + tabs.length) % tabs.length]
    go(n.path, true)
    document.getElementById('tab-' + n.name)?.focus()
  }
  return (
    <section className="page">
      <a className="back" href="#/alat-admin">
        Alat admin
      </a>
      <PageHead title="Alat & kemampuan" sub="Aplikasi dan kemampuan yang aktif untuk pegawai AI." />
      <TabTrack active={Math.max(0, i)} label="Alat dan kemampuan" onKeyDown={onKey} className="tabs">
        {tabs.map((t) => (
          <a key={t.name} id={'tab-' + t.name} role="tab" href={'#' + t.path} aria-selected={t.name === tab} aria-controls="tabpanel" tabIndex={t.name === tab ? 0 : -1}>
            {t.label}
            {t.name === 'computer-use' && <span className="tab-note">belum aktif</span>}
          </a>
        ))}
      </TabTrack>
      <div id="tabpanel" role="tabpanel" aria-labelledby={'tab-' + tab}>
        {tab === 'tools' && <Tools />}
        {tab === 'computer-use' && <ComputerUse />}
      </div>
    </section>
  )
}
