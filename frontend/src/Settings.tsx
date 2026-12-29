import { useCallback, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { api, errText } from './bff'
import type { Money, MonthUsage } from './bff'
import { useIsAdmin } from './adminMode'
import { AiAccounts } from './ai-accounts'
import { useData } from './data'
import { useFeatures } from './features'
import { ErrorLine, nf } from './ui'
import { Preparing } from './ai-alive'
import { CostMeter, PageHead, Perkiraan, useLoad } from './ui-basic'
import './pages.css'
import './workspace.css'
import { Switch } from './ws-common'
import { BusinessProfileSection } from './business-profile'
import MembersSection from './members'
import { useAmount, useSeesCost } from './rupiah'
import { ArchivedPanel, PaketChoices, QuotaWarning } from './plan'
import { TabTrack, useTabIndicatorY } from './tabs'

// #/pengaturan/<bagian>. Left: the sections (a scrolling row on small screens). Right: the section, one sentence per option.
const SECTIONS = [
  { id: 'bisnis', label: 'Bisnis', admin: true },
  { id: 'anggota', label: 'Anggota tim', admin: true },
  { id: 'akun-ai', label: 'Kunci layanan AI', admin: true },
  { id: 'akun', label: 'Akun', admin: false },
  { id: 'notifikasi', label: 'Notifikasi', admin: false },
  { id: 'paket', label: 'Paket & pemakaian', admin: true },
  { id: 'data', label: 'Data & ekspor', admin: true },
] as const
// Old addresses of the merged sections still open the section that now holds them.
const ALIAS: Record<string, string> = { umum: 'bisnis', 'profil-bisnis': 'bisnis' }

const ZONES: [string, string][] = [['Asia/Jakarta', 'WIB (Asia/Jakarta)'], ['Asia/Makassar', 'WITA (Asia/Makassar)'], ['Asia/Jayapura', 'WIT (Asia/Jayapura)']]

export default function Settings({ section }: { section?: string }) {
  const isAdmin = useIsAdmin()
  const { me } = useData()
  const features = useFeatures()
  // Bisnis, Anggota tim, Paket and Data are owner/admin-only (the BFF refuses a staff save);
  // an employee gets their own account and notifications. A hidden section is not reachable by a deep link either.
  // Six for the owner: Akun is the employee's own page and is not listed beside Bisnis for an admin.
  // Kunci layanan AI is the owner's own keys, offered while the BFF serves them.
  const visible = (s: (typeof SECTIONS)[number]) =>
    (!s.admin || isAdmin) && (s.id !== 'akun' || !isAdmin) && (s.id !== 'akun-ai' || (isAdmin && features.aiAccounts))
  const sections = SECTIONS.filter(visible)
  const target = SECTIONS.find((s) => s.id === (ALIAS[section ?? ''] ?? section))
  const cur = target && visible(target) ? target.id : isAdmin ? 'bisnis' : 'akun'
  const { track: nav, ind: navInd } = useTabIndicatorY(Math.max(0, sections.findIndex((s) => s.id === cur)))
  // On a phone the tab row scrolls sideways; keep the open section's tab out from under the edge fade.
  useEffect(() => {
    const box = nav.current
    const a = box?.querySelector<HTMLElement>('[aria-current="page"]')
    if (!box || !a || box.scrollWidth <= box.clientWidth) return
    const r = a.getBoundingClientRect(), b = box.getBoundingClientRect()
    box.scrollLeft += r.left - b.left - (b.width - r.width) / 2
  }, [cur])
  return (
    <section className="page set-page">
      <PageHead title="Pengaturan" sub={isAdmin ? 'Atur bisnis, anggota tim, dan tagihan.' : 'Atur akun dan notifikasi Anda.'} />
      <div className="set-layout">
        <nav ref={nav} className="set-nav" aria-label="Bagian pengaturan">
          <span className="tab-ind v" ref={navInd} aria-hidden="true" />
          {sections.map((s) => (
            <a key={s.id} href={`#/pengaturan/${s.id}`} aria-current={s.id === cur ? 'page' : undefined} aria-label={s.label}>
              {s.label}
            </a>
          ))}
        </nav>
        <div className="set-body">
          {cur === 'bisnis' && isAdmin && (
            <>
              <General admin />
              <BusinessProfileSection />
            </>
          )}
          {cur === 'akun' && <General />}
          {cur === 'akun-ai' && isAdmin && features.aiAccounts && <AiAccounts />}
          {cur === 'anggota' && isAdmin && <MembersSection me={me?.user.id ?? null} />}
          {cur === 'notifikasi' && <Notifications />}
          {cur === 'paket' && isAdmin && <Plan />}
          {cur === 'data' && isAdmin && <DataSection />}
        </div>
      </div>
    </section>
  )
}

function Row({ title, hint, children, stack }: { title: string; hint: string; children: React.ReactNode; stack?: boolean }) {
  return (
    <div className={'set-row' + (stack ? ' set-row-stack' : '')}>
      <div className="set-text">
        <b>{title}</b>
        <small className="quiet">{hint}</small>
      </div>
      <div className="set-ctl">{children}</div>
    </div>
  )
}

// Saves one change now and says so; shows the BFF's message when it refuses.
function useSave() {
  const { saveSettings, flash } = useData()
  const [problem, setProblem] = useState('')
  const save = async (p: Parameters<typeof saveSettings>[0], ok = 'Disimpan') => {
    setProblem('')
    try {
      await saveSettings(p)
      flash(ok)
    } catch (e) {
      setProblem(errText(e))
    }
  }
  return { save, problem: problem && <p className="problem-bar" role="alert">{problem}</p> }
}

// ---------- Bisnis / Akun ----------
function General({ admin }: { admin?: boolean }) {
  const { settings } = useData()
  const { save, problem } = useSave()
  const [dark, setDark] = useState(() => document.documentElement.dataset.theme === 'dark')
  const setTheme = (v: boolean) => {
    setDark(v)
    if (v) document.documentElement.dataset.theme = 'dark'
    else delete document.documentElement.dataset.theme
    try {
      localStorage.setItem('pa.theme', v ? 'dark' : 'light')
    } catch {
      /* not remembered */
    }
  }
  return (
    <div className="set-sec">
      <h2 className="set-h">{admin ? 'Bisnis' : 'Akun'}</h2>
      <Row title="Bahasa" hint="Bahasa lain belum tersedia.">
        <select value="id" disabled aria-label="Bahasa">
          <option value="id">Bahasa Indonesia</option>
        </select>
      </Row>
      <Row title="Zona waktu" hint={admin ? 'Dipakai untuk jadwal.' : 'Dipakai untuk jadwal. Diatur oleh pemilik atau admin usaha.'}>
        <select value={settings.timezone} disabled={!admin} aria-label="Zona waktu" onChange={(e) => void save({ timezone: e.target.value })}>
          {ZONES.map(([v, l]) => (
            <option key={v} value={v}>
              {l}
            </option>
          ))}
        </select>
      </Row>
      <Row title="Tema" hint="Terang atau gelap.">
        <TabTrack active={dark ? 1 : 0} role="group" label="Tema" className="seg">
          <button type="button" aria-pressed={!dark} onClick={() => setTheme(false)}>
            Terang
          </button>
          <button type="button" aria-pressed={dark} onClick={() => setTheme(true)}>
            Gelap
          </button>
        </TabTrack>
      </Row>
      {problem}
    </div>
  )
}

// ---------- Notifikasi ----------
function Notifications() {
  const { settings } = useData()
  const { save, problem } = useSave()
  const [perm, setPerm] = useState(() => ('Notification' in window ? Notification.permission : 'unsupported'))
  const items: [keyof typeof settings.notify, string, string][] = [
    ['done', 'Tugas selesai', 'Kabar saat pegawai selesai bekerja.'],
    ['input', 'Butuh izin atau jawaban', 'Kabar saat pegawai menunggu Anda.'],
    ['failed', 'Tugas gagal', 'Kabar saat tugas berhenti.'],
  ]
  const browserHint =
    perm === 'granted'
      ? ''
      : perm === 'denied'
        ? 'Diblokir di peramban. Ubah izin situs di peramban Anda.'
        : perm === 'unsupported'
          ? 'Peramban ini tidak mendukung notifikasi.'
          : 'Belum aktif. Klik Izinkan, lalu pilih Izinkan di jendela peramban.'
  return (
    <div className="set-sec">
      <h2 className="set-h">Notifikasi</h2>
      <p className="quiet small">Pilihan ini hanya untuk akun Anda.</p>
      <Row title="Notifikasi di peramban" hint={browserHint}>
        {perm === 'default' && (
          <button className="btn outline" onClick={() => void Notification.requestPermission().then(setPerm)}>
            Izinkan
          </button>
        )}
        {perm === 'granted' && <span className="pill ok">Aktif</span>}
      </Row>
      {items.map(([k, t, h]) => (
        <Row key={k} title={t} hint={h}>
          <Switch checked={settings.notify[k]} label={settings.notify[k] ? 'Nyala' : 'Mati'} onChange={(v) => void save({ notify: { ...settings.notify, [k]: v } })} />
        </Row>
      ))}
      {problem}
    </div>
  )
}

// ---------- Paket dan pemakaian ----------
const dayText = (d: string) => new Date(`${d}T00:00:00`).toLocaleDateString('id-ID', { day: 'numeric', month: 'short' })

function Split({ title, rows, tokens }: { title: string; tokens: boolean; rows: { key: string; name: ReactNode; cost: Money; tokens: number; unpriced: boolean }[] }) {
  const top = Math.max(...rows.map((r) => Number(r.cost.usd)), 0)
  const amount = useAmount(rows.reduce((sum, r) => sum + Number(r.cost.usd), 0))
  const [all, setAll] = useState(false)
  return (
    <div>
      <h3>{title}</h3>
      <ul className="usage-list" data-clamp={!all && rows.length > 5 ? true : undefined}>
        {rows.map((r) => (
          <li key={r.key}>
            <span className="row-top">
              <span>
                {r.name} {r.unpriced && <Perkiraan />}
              </span>
              <b className="num">{amount(r.cost.usd)}</b>
            </span>
            <span className="bar-sm" aria-hidden="true">
              <span style={{ width: `${top > 0 ? Math.max(2, (Number(r.cost.usd) / top) * 100) : 2}%` }} />
            </span>
            {tokens && <small className="quiet num">{nf.format(r.tokens)} token</small>}
          </li>
        ))}
      </ul>
      {rows.length > 5 && (
        <button type="button" className="btn link small usage-more" aria-expanded={all} onClick={() => setAll((v) => !v)}>
          {all ? 'Tampilkan lebih sedikit' : `Lihat semua ${rows.length}`}
        </button>
      )}
    </div>
  )
}

function UsageDetail({ u, team }: { u: MonthUsage; team: boolean }) {
  const amount = useAmount(u.cost.usd)
  const [wide] = useState(() => window.matchMedia('(min-width: 641px)').matches)
  if (u.tokens.runs === 0) return <p className="quiet">Belum ada pemakaian bulan ini. Rinciannya muncul di sini setelah pegawai mengerjakan tugas.</p>
  const days = Math.max(...u.by_day.map((d) => Number(d.cost.usd)), 0)
  const perDay = (
    <details className="usage-days" open={wide}>
      <summary>
        <h3>Per hari</h3>
      </summary>
      <ul className="usage-list">
        {u.by_day.map((d) => (
          <li key={d.day}>
            <span className="day num">{dayText(d.day)}</span>
            <span className="bar-sm" aria-hidden="true">
              <span style={{ width: `${days > 0 ? Math.max(2, (Number(d.cost.usd) / days) * 100) : 2}%` }} />
            </span>
            <b className="amt num">{amount(d.cost.usd)}</b>
          </li>
        ))}
      </ul>
    </details>
  )
  return (
    <>
      <div className="usage-split">
        <Split title="Per pegawai" tokens={team} rows={u.by_agent.map((a) => ({ key: a.bot_id, name: a.name, cost: a.cost, tokens: a.tokens, unpriced: false }))} />
        {team ? (
          <Split
            title="Per model"
            tokens
            rows={u.by_model.map((m) => ({ key: `${m.provider}/${m.model}`, name: m.priced ? m.model : `${m.model} (belum ada harga)`, cost: m.cost, tokens: m.tokens, unpriced: !m.priced }))}
          />
        ) : (
          perDay
        )}
      </div>
      {team && perDay}
      {team && u.unpriced_tokens > 0 && <p className="note-box">{nf.format(u.unpriced_tokens)} token belum dihitung karena modelnya belum punya harga.</p>}
    </>
  )
}

// Plain sizes for owners: "120 MB", "5 GB".
function fmtBytes(n: number): string {
  const units = ['B', 'KB', 'MB', 'GB', 'TB']
  let i = 0
  while (n >= 1024 && i < units.length - 1) {
    n /= 1024
    i++
  }
  return `${new Intl.NumberFormat('id-ID', { maximumFractionDigits: n < 10 && i > 0 ? 1 : 0 }).format(n)} ${units[i]}`
}

function Plan() {
  const team = useSeesCost()
  const { me, loadState } = useData()
  const spent = me?.usage.cost.usd // refetch the breakdown when the month's cost changes
  const fn = useCallback(() => api.usageMonth(), [spent])
  const m = useLoad(fn)
  if (!me) return <div className="set-sec">{loadState === 'loading' ? <Preparing what="paket" min={200} /> : <p className="quiet">Data paket belum terbaca.</p>}</div>
  const { usage: u } = me
  const d = m.data
  return (
    <div className="set-sec">
      <h2 className="set-h">Paket &amp; pemakaian</h2>
      <QuotaWarning u={u} />
      <PaketChoices me={me} />
      <p className="quiet">Pegawai AI tidak bisa melakukan tindakan berisiko tanpa izin Anda.</p>
      <h2>Pemakaian bulan ini</h2>
      <dl className="kv kv-wide plan-sum">
        <dt>Paket aktif</dt>
        <dd>{me.plan.name}</dd>
        <dt>Pemakaian paket</dt>
        <dd>
          <CostMeter u={u} reasons={d?.estimate_reasons} />
        </dd>
        <dt>Pegawai</dt>
        <dd>
          <span className="num">{u.bots}</span> dari <span className="num">{me.limits.max_bots}</span>
        </dd>
        <dt>Grup</dt>
        <dd>
          <span className="num">{u.groups}</span> dari <span className="num">{me.limits.max_groups}</span>
        </dd>
        {u.storage && u.storage.quota_bytes > 0 && (
          <>
            <dt>Penyimpanan</dt>
            <dd>
              <span className="num">{fmtBytes(u.storage.used_bytes)}</span> dari <span className="num">{fmtBytes(u.storage.quota_bytes)}</span>
            </dd>
          </>
        )}
        <dt>Tugas berjalan bersamaan</dt>
        <dd>
          <span className="num">{u.active_runs}</span> dari <span className="num">{me.limits.max_concurrent_runs}</span>
        </dd>
        <dt>Anggota tim</dt>
        <dd>
          <span className="num">{u.members}</span> dari <span className="num">{me.limits.max_seats}</span>
        </dd>
      </dl>
      {me.seats.full && (
        <p className="problem-bar" role="alert">
          Kursi paket {me.seats.plan} sudah penuh ({me.seats.used} dari {me.seats.max}). Butuh lebih?{' '}
          <a href={`mailto:${me.seats.contact}?subject=${encodeURIComponent(`Tambah kursi paket ${me.seats.plan}`)}`}>Hubungi tim Pegawai AI</a>
        </p>
      )}
      <h2>{team ? 'Rincian biaya' : 'Rincian pemakaian'}</h2>
      {d && !team && d.tokens.runs > 0 && <p className="quiet small">Persen dari seluruh pekerjaan pegawai AI bulan ini.</p>}
      {d && team && (
        <p className="quiet small">
          {new Date(d.period.start).toLocaleDateString('id-ID', { month: 'long', year: 'numeric', timeZone: d.period.timezone })} ({d.period.timezone}), diperbarui{' '}
          {new Date(d.updated_at).toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit', timeZone: d.period.timezone })}. Dihitung dari token yang benar-benar terpakai (teks masuk, teks keluar, dan teks yang diingat ulang) dikali harga model per 1 juta token. Token adalah potongan kecil teks yang dibaca dan ditulis model. {d.basis === 'estimated' ? 'Angka berlabel "perkiraan" memakai harga yang belum diverifikasi.' : 'Semua harga sudah diverifikasi dari halaman resmi penyedia.'}
        </p>
      )}
      {m.state === 'loading' && !d && <Preparing what="rincian pemakaian" size="sm" min={160} />}
      {m.state === 'error' && !d && <ErrorLine text={m.error} onRetry={m.retry} />}
      {d && (
        <>
          {team && d.tokens.runs > 0 && <p className="quiet small">Semua angka biaya di bawah ini perkiraan.</p>}
          <UsageDetail u={d} team={team} />
        </>
      )}
      <ArchivedPanel />
    </div>
  )
}

// ---------- Data ----------
function DataSection() {
  const { flash } = useData()
  const fn = useCallback(() => api.knowledge(), [])
  const k = useLoad(fn)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  async function exportAll() {
    setBusy(true)
    setProblem('')
    try {
      const blob = await api.exportHistory()
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = `riwayat-chat-${new Date().toISOString().slice(0, 10)}.json`
      document.body.append(a)
      a.click()
      a.remove()
      window.setTimeout(() => URL.revokeObjectURL(a.href), 4000)
      flash('Riwayat percakapan diekspor')
    } catch (e) {
      setProblem(errText(e))
    }
    setBusy(false)
  }
  return (
    <div className="set-sec">
      <h2 className="set-h">Data &amp; ekspor</h2>
      <Row title="Lama simpan catatan aktivitas" hint="Catatan aktivitas dihapus otomatis setelah masa ini.">
        <span className="num">{k.data ? `${k.data.retention_days} hari` : '90 hari'}</span>
        <br />
        <small className="quiet small">Tidak bisa diubah</small>
      </Row>
      <Row title="Ekspor riwayat percakapan" hint="Semua percakapan dan tim dalam satu berkas.">
        <button className="btn outline" disabled={busy} onClick={() => void exportAll()}>
          {busy ? 'Menyiapkan...' : 'Unduh'}
        </button>
      </Row>
      {problem && (
        <p className="problem-bar" role="alert">
          {problem}
        </p>
      )}
    </div>
  )
}
