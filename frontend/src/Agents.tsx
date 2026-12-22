import { useCallback, useEffect, useRef, useState } from 'react'
import { api, canWhatsApp, errText } from './bff'
import type { Bot, BotDetail, Template } from './bff'
import { useAdminMode } from './adminMode'
import { AgentMemory } from './memory-ui'
import { useData } from './data'
import { probeFeature, useFeatureState } from './features'
import { agenPath, botPath, go } from './router'
import { BotAvatar, CHEVRON, COLORS, ErrorLine, Icon, I, LOCK, botColor, colorLabel, nf, roleLabel, stamp, taskLine, teamLabel } from './ui'
import { AgentSkills } from './skills-ui'
import { TelegramRow, TelegramTab } from './telegram-ui'
import { WhatsAppRow, WhatsAppTab } from './whatsapp-ui'
import { EffortSelect, ModelPicker, modelChoiceLabel, modelKey, splitModel, toModelChoices, useModelChoices } from './ui-extra'
import { Preparing } from './ai-alive'
import { Empty, Opt, PageHead, statusText, useLoad } from './ui-basic'
import { StaggerTbody } from './stagger'
import { TabTrack } from './tabs'
import { ArchivedBots } from './plan'
import './pages.css'
import './workspace.css'

// ---------- Daftar ----------
export function AgentList() {
  const { bots, loadState, error, reload, flash, refreshBots } = useData()
  const admin = useAdminMode()
  const [team, setTeam] = useState('')
  const [q, setQ] = useState('')
  const teams = [...new Set(bots.map((b) => b.team))]
  const shown = bots.filter(
    (b) => (!team || b.team === team) && `${b.name} ${b.role} ${roleLabel(b.role)}`.toLowerCase().includes(q.trim().toLowerCase()),
  )
  // One catalog read for the whole table: the picker in every row reads the same list, never one request per employee.
  const modelsFn = useCallback(() => api.models(), [])
  const models = useLoad(modelsFn)
  const choices = models.state === 'ok' ? toModelChoices(models.data) : null
  // Optimistic: the row shows the chosen model at once (and goes back to it if the BFF refuses), so the table
  // never looks frozen while the save is on its way.
  const [picked, setPicked] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState('')
  const [saved, setSaved] = useState('')
  const [problems, setProblems] = useState<Record<string, string>>({})
  const clearSaved = useRef(0)

  async function pickModel(b: Bot, key: string) {
    if (saving === b.id) return
    const previous = modelKey(b.provider, b.model)
    if (key === previous) return
    setPicked((p) => ({ ...p, [b.id]: key }))
    setProblems((p) => ({ ...p, [b.id]: '' }))
    setSaving(b.id)
    try {
      await api.updateBot(b.id, splitModel(key))
      flash(`Model ${b.name} disimpan`)
      setSaved(b.id)
      window.clearTimeout(clearSaved.current)
      clearSaved.current = window.setTimeout(() => setSaved(''), 2400)
      await refreshBots().catch(() => [])
      setPicked((p) => {
        const next = { ...p }
        delete next[b.id]
        return next
      })
    } catch (e) {
      setPicked((p) => ({ ...p, [b.id]: previous }))
      setProblems((p) => ({ ...p, [b.id]: errText(e) }))
    } finally {
      setSaving('')
    }
  }
  return (
    <section className="page">
      <PageHead
        title="Pegawai AI"
        sub="Siapa yang bekerja untuk Anda, dan apa yang sedang mereka kerjakan."
        actions={
          <a className="btn primary" href="#/agen/baru">
            Pegawai AI baru
          </a>
        }
      />
      <div className="toolbar">
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Cari nama atau peran" aria-label="Cari pegawai AI" />
        <label className="field inline">
          <span>Bagian</span>
          <select value={team} onChange={(e) => setTeam(e.target.value)}>
            <option value="">Semua bagian</option>
            {teams.map((t) => (
              <option key={t} value={t}>
                {teamLabel(t)}
              </option>
            ))}
          </select>
        </label>
      </div>
      {loadState === 'loading' && <Preparing what="daftar pegawai AI" min={280} />}
      {loadState === 'error' && bots.length === 0 && <ErrorLine text={error} onRetry={reload} />}
      {loadState === 'ok' && bots.length === 0 && <Empty title="Belum ada pegawai AI">Klik Pegawai AI baru untuk membuat yang pertama.</Empty>}
      {loadState === 'ok' && bots.length > 0 && shown.length === 0 && <Empty title="Tidak ada yang cocok">Ubah kata cari atau pilihan bagian.</Empty>}
      {shown.length > 0 && (
        <div className="table-wrap">
          <table className="plain">
            <thead>
              <tr>
                <th>Pegawai AI</th>
                <th>Peran</th>
                <th>Bagian</th>
                <th>Model AI</th>
                <th>Status</th>
                <th>Aksi</th>
              </tr>
            </thead>
            <StaggerTbody>
              {shown.map((b) => (
                <tr key={b.id}>
                  <td data-label="Pegawai AI">
                    <a className="row" href={'#' + agenPath(b.id)} style={{ ['--bot' as string]: botColor(b), padding: 0 }}>
                      <BotAvatar bot={b} size={28} />
                      <b>{b.name}</b>
                      {b.builtin && <span className="pill plain">Sistem</span>}
                    </a>
                  </td>
                  <td data-label="Peran">{roleLabel(b.role)}</td>
                  <td data-label="Bagian"><span className="pill" data-team={b.team}>{teamLabel(b.team)}</span></td>
                  <td data-label="Model AI">
                    {admin ? (
                      <span className="model-cell" style={{ display: 'inline-flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', minWidth: 150 }}>
                        <ModelPicker
                          compact
                          label={`Model AI ${b.name}`}
                          value={picked[b.id] ?? modelKey(b.provider, b.model)}
                          choices={choices}
                          summaryName={b.name}
                          disabled={saving === b.id}
                          onChange={(v) => void pickModel(b, v)}
                        />
                        {saved === b.id && (
                          <span className="pill ok" role="status" style={{ animation: 'rise 320ms var(--spring)' }}>
                            Tersimpan
                          </span>
                        )}
                        {problems[b.id] && <small className="err" role="alert">{problems[b.id]}</small>}
                      </span>
                    ) : (
                      <span className="quiet small">{modelChoiceLabel(choices, modelKey(b.provider, b.model))}</span>
                    )}
                  </td>
                  <td data-label="Status">{statusText(b)}</td>
                  <td data-label="Aksi">
                    <span className="head-actions">
                      <a className="btn link" href={'#' + botPath(b.id)}>
                        Ajak bicara
                      </a>
                      <a className="btn link" href={'#' + agenPath(b.id)}>
                        Detail
                      </a>
                    </span>
                  </td>
                </tr>
              ))}
            </StaggerTbody>
          </table>
        </div>
      )}
      <ArchivedBots />
    </section>
  )
}

// ---------- Detail ----------
// Run statuses are English server values; show them as plain Indonesian (code issue #4).
const RUN_STATUS: Record<string, string> = {
  completed: 'Selesai',
  done: 'Selesai',
  finished: 'Selesai',
  failed: 'Gagal',
  error: 'Gagal',
  stopped: 'Dihentikan',
  interrupted: 'Dihentikan',
  cancelled: 'Dibatalkan',
  canceled: 'Dibatalkan',
  running: 'Berjalan',
  queued: 'Menunggu',
}
const RUN_PILL: Record<string, string> = {
  completed: 'ok',
  done: 'ok',
  finished: 'ok',
  failed: 'bad',
  error: 'bad',
  stopped: 'idle',
  interrupted: 'idle',
  cancelled: 'idle',
  canceled: 'idle',
  running: 'run',
  queued: 'wait',
}
const TABS = [
  ['ringkasan', 'Ringkasan'],
  ['pekerjaan', 'Pekerjaan'],
  ['keahlian', 'Kemampuan'],
  ['telegram', 'Saluran'],
  ['whatsapp', 'WhatsApp'],
  ['ingatan', 'Ingatan'],
] as const
type TabId = (typeof TABS)[number][0]

// A row that opens the Atur dialog, so the card stays the one place to change colour and precision without a second button.
function SettingRow({ label, value, onClick }: { label: string; value: React.ReactNode; onClick: () => void }) {
  return (
    <li>
      <button
        type="button"
        onClick={onClick}
        style={{ display: 'flex', alignItems: 'center', gap: 12, width: '100%', minHeight: 44, padding: '4px 0', border: 0, background: 'transparent', textAlign: 'left', cursor: 'pointer' }}
      >
        <b>{label}</b>
        <span className="quiet small" style={{ marginLeft: 'auto', textAlign: 'right' }}>
          {value}
        </span>
        <span aria-hidden="true" style={{ flex: 'none', color: 'var(--muted)' }}>
          <Icon d={CHEVRON} size={14} />
        </span>
      </button>
    </li>
  )
}

export function AgentDetail({ id }: { id: string }) {
  const { bots, setDialog } = useData()
  const admin = useAdminMode()
  const backHref = admin ? '#/agen' : '#/'
  const backLabel = admin ? 'Semua pegawai AI' : 'Beranda'
  const botFn = useCallback(() => api.bot(id), [id])
  const bot = useLoad(botFn)
  // A package employee carries its role code; the detail panel reads that package once (skills, approvals, limits).
  const packageCode = bot.state === 'ok' ? (bot.data as BotDetail).template_code : ''
  const pkgFn = useCallback(() => (packageCode ? api.template(packageCode) : Promise.resolve(null)), [packageCode])
  const pkg = useLoad(pkgFn)
  // Telegram has its own endpoint per agent; the first agent page asks it once, later pages reuse the answer.
  const telegram = useFeatureState('telegram')
  useEffect(() => {
    if (telegram === 'unknown') probeFeature('telegram', id)
  }, [telegram, id])
  const extraFn = useCallback(
    () =>
      Promise.all([
        api.sessions(id).then((r) => r.items),
        api.runs('recent', 8, id),
        api.usageBots('month'),
        api.usageBots('all'),
        api.models().catch(() => null),
      ]),
    [id],
  )
  const extra = useLoad(extraFn)
  const [tab, setTab] = useState<TabId>(() => {
    const t = new URLSearchParams(location.hash.split('?')[1] ?? '').get('tab')
    return TABS.some(([id]) => id === t) ? (t as TabId) : 'ringkasan'
  })
  const [allText, setAllText] = useState(false)
  const [wide] = useState(() => window.matchMedia('(min-width: 901px)').matches)
  const tablist = useRef<HTMLDivElement>(null)

  // The WhatsApp tab exists only for an employee that may answer WhatsApp (K2). A link that asks for it
  // on anybody else falls back to Ringkasan instead of opening a tab that is not there.
  const loaded = bot.state === 'ok' ? (bots.find((x) => x.id === id) ?? (bot.data as BotDetail)) : undefined
  const allowWhatsApp = !!loaded && canWhatsApp(loaded)
  useEffect(() => {
    if (loaded && tab === 'whatsapp' && !allowWhatsApp) setTab('ringkasan')
  }, [loaded, allowWhatsApp, tab])
  // Telegram is hidden until its endpoint exists: a link that asks for the tab falls back, not into an empty panel.
  useEffect(() => {
    if (tab === 'telegram' && telegram === 'off') setTab('ringkasan')
  }, [tab, telegram])

  // A narrow screen shows only part of the tab row; keep the selected tab centred without moving the page.
  useEffect(() => {
    const box = tablist.current
    const a = box?.querySelector<HTMLElement>('[aria-selected="true"]')
    if (!box || !a || box.scrollWidth <= box.clientWidth) return
    const r = a.getBoundingClientRect(), b = box.getBoundingClientRect()
    box.scrollLeft += r.left - b.left - (b.width - r.width) / 2
  }, [tab, bot.state, allowWhatsApp])

  if (bot.state === 'loading' || telegram === 'unknown') return <section className="page"><Preparing what="pegawai ini" min={320} /></section>
  if (bot.state === 'error')
    return (
      <section className="page">
        <a className="back" href={backHref}>
          {backLabel}
        </a>
        {/Tidak ditemukan|tidak ditemukan/.test(bot.error) ? <Empty title="Pegawai tidak ditemukan">Mungkin sudah dihapus.</Empty> : <ErrorLine text={bot.error} onRetry={bot.retry} />}
      </section>
    )
  // FE-3: the Atur dialog puts the saved bot into the shared list, so the card, avatar and values here follow at once
  // instead of waiting for a page reload. The detail snapshot still supplies what the list does not carry (persona).
  const live = bots.find((x) => x.id === id)
  const b = live ? { ...(bot.data as BotDetail), ...live } : (bot.data as BotDetail)
  const tabs = TABS.filter(([tid]) => (tid !== 'whatsapp' || canWhatsApp(b)) && (tid !== 'telegram' || telegram === 'on'))

  function onTabKey(e: React.KeyboardEvent) {
    const i = tabs.findIndex(([tid]) => tid === tab)
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    const next = d ? tabs[(i + d + tabs.length) % tabs.length][0] : e.key === 'Home' ? tabs[0][0] : e.key === 'End' ? tabs[tabs.length - 1][0] : undefined
    if (!next) return
    e.preventDefault()
    setTab(next)
    document.getElementById('tab-' + next)?.focus()
  }
  const [sessions, runs, um, ua] = extra.data ?? [[], [], [], []]
  const month = um.find((x) => x.bot_id === id)
  const all = ua.find((x) => x.bot_id === id)
  const persona = b.persona || (b.builtin ? 'Dikelola sistem.' : 'Belum ada petunjuk tugas. Klik Atur untuk menulisnya.')
  const long = (b.persona ?? '').length > 200
  const kpis = admin
    ? [
        { label: 'Percakapan', value: sessions.length },
        { label: 'Pemakaian bulan ini', value: month?.total ?? 0 },
        ...((all?.total ?? 0) === (month?.total ?? 0) ? [] : [{ label: 'Pemakaian total', value: all?.total ?? 0 }]),
        { label: 'Tugas total', value: all?.runs ?? 0 },
      ]
    : [
        { label: 'Percakapan', value: sessions.length },
        { label: 'Tugas dikerjakan', value: all?.runs ?? 0 },
      ]

  return (
    <section className="page">
      <a className="back" href={backHref}>
        {backLabel}
      </a>
      <header className="page-head" style={{ ['--bot' as string]: botColor(b) }}>
        <div className="row" style={{ width: 'auto', padding: 0 }}>
          <BotAvatar bot={b} size={48} />
          <div>
            <h1>{b.name}</h1>
            <p className="quiet">
              {roleLabel(b.role)} · {teamLabel(b.team)} · {statusText(b)}
            </p>
          </div>
        </div>
        <div className="head-actions">
          <a className="btn primary" href={'#' + botPath(b.id)}>
            Ajak bicara
          </a>
          <button className="btn outline" onClick={() => setDialog({ kind: 'edit', bot: b })}>
            Atur
          </button>
          {!b.builtin && (
            <button className="btn danger" onClick={() => setDialog({ kind: 'delete', bot: b })}>
              Hapus
            </button>
          )}
        </div>
      </header>

      <TabTrack active={Math.max(0, tabs.findIndex(([tid]) => tid === tab))} label="Bagian detail pegawai" onKeyDown={onTabKey} className="tabs" trackRef={tablist}>
        {tabs.map(([tid, label]) => (
          <button
            key={tid}
            id={'tab-' + tid}
            type="button"
            role="tab"
            aria-selected={tab === tid}
            aria-controls={'panel-' + tid}
            tabIndex={tab === tid ? 0 : -1}
            onClick={() => setTab(tid)}
          >
            {label}
          </button>
        ))}
      </TabTrack>

      <div id={'panel-' + tab} role="tabpanel" aria-labelledby={'tab-' + tab} className="tab-body">
        {tab === 'ringkasan' && (
          <>
            {extra.state === 'loading' && <Preparing what="pemakaian" size="sm" min={96} />}
            {extra.state === 'error' && <ErrorLine text={extra.error} onRetry={extra.retry} />}
            {extra.state === 'ok' && (
              <dl className={admin ? (kpis.length === 4 ? 'kpis k4' : 'kpis') : 'kpis k2'}>
                {kpis.map((k) => (
                  <div key={k.label}>
                    <dt>{k.label}</dt>
                    <dd className="num">{nf.format(k.value)}</dd>
                  </div>
                ))}
              </dl>
            )}

      <div className="two perm-block">
        <section className="cbox perm-edit" aria-labelledby="perm-edit-h">
          <header className="perm-head">
            <h2 id="perm-edit-h">Pengaturan pegawai</h2>
          </header>
          <ul className="perm-list">
            {!b.builtin && (
              <>
                <li>
                  <b>Jenis</b>
                  <small className="quiet small">Dibuat oleh Anda</small>
                </li>
                <li>
                  <b>Nama</b>
                  <small className="quiet small">{b.name}</small>
                </li>
                <li>
                  <b>Tugas dan gaya bicara</b>
                  <small className="quiet small">Petunjuk yang mengatur cara {b.name} bekerja</small>
                </li>
              </>
            )}
            <SettingRow
              label="Warna"
              value={
                <>
                  <span className="swatch-chip" style={{ background: botColor(b) }} />
                  {colorLabel(b.color || 'plain')}
                </>
              }
              onClick={() => setDialog({ kind: 'edit', bot: b })}
            />
            {telegram === 'on' && <TelegramRow bot={b} onOpen={() => setTab('telegram')} />}
            <WhatsAppRow bot={b} onOpen={() => setTab('whatsapp')} />
          </ul>
          <p className="quiet small">Perubahan berlaku mulai tugas berikutnya.</p>
        </section>
        <details className="cbox perm-locked" open={wide}>
          <summary>
            <h2 id="perm-locked-h">
              <Icon d={LOCK} size={16} /> Pengaturan tetap
            </h2>
            <Icon d={I.down} size={16} />
          </summary>
          <ul className="perm-list">
            <li>
              <b>Aturan inti</b>
              <small className="quiet small">Cara dasar {b.name} bekerja dan menjaga data bisnis Anda.</small>
            </li>
            <li>
              <b>Izin keamanan</b>
              <small className="quiet small">Tindakan berisiko, misalnya menghapus berkas atau mengirim email, selalu menunggu izin Anda.</small>
            </li>
            <li>
              <b>Siapa yang dapat mengubah</b>
              <small className="quiet small">Hanya Pemilik dan Admin. Karyawan memakai {b.name} tanpa mengubah pengaturannya.</small>
            </li>
          </ul>
          <p className="quiet small">
            Bagian ini menjaga data bisnis Anda. Bila perlu aturan berbeda, buat pegawai baru dengan pilihan yang sesuai.
          </p>
        </details>
      </div>

      <div className="cbox">
        <h2>Tugas dan gaya bicara</h2>
        <p className={'persona' + (long && !allText ? ' persona-clamp' : '')}>{persona}</p>
        {long && (
          <button type="button" className="btn link small" aria-expanded={allText} onClick={() => setAllText((v) => !v)}>
            {allText ? 'Tampilkan lebih sedikit' : 'Baca selengkapnya'}
          </button>
        )}
      </div>

      {b.createdAt > 0 && <p className="quiet small">Dibuat {stamp(b.createdAt)}</p>}

      {pkg.data && <PackageFacts t={pkg.data} admin={admin} />}

      {admin && (
        <p className="quiet small">
          <a className="btn link" href={'#' + agenPath(b.id, 'ubah')}>
            Pengaturan lanjutan
          </a>
        </p>
      )}
          </>
        )}

        {tab === 'pekerjaan' &&
          (extra.state === 'loading' ? (
            <Preparing what="pekerjaan" min={240} />
          ) : extra.state === 'error' ? (
            <ErrorLine text={extra.error} onRetry={extra.retry} />
          ) : (
            <div className="block">
              <header>
                <h2>Tugas terakhir</h2>
              </header>
              {runs.length === 0 ? (
                <Empty title="Belum ada tugas">
                  <a className="btn primary" href={'#' + botPath(b.id)}>
                    Ajak {b.name} bicara
                  </a>
                </Empty>
              ) : (
                <div className="table-wrap">
                  <table className="plain">
                    <thead>
                      <tr>
                        <th>Waktu</th>
                        <th>Tugas</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {runs.map((r) => (
                        <tr key={r.id}>
                          <td className="num" data-label="Waktu">{stamp(r.started_at)}</td>
                          <td data-label="Tugas">
                            <span className="clamp2" title={taskLine(r.input || '')}>{taskLine(r.input || '') || '–'}</span>
                          </td>
                          <td data-label="Status">
                            <span className={`pill ${RUN_PILL[r.status] ?? 'idle'} run-status`}>{RUN_STATUS[r.status] ?? r.status}</span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ))}

        {tab === 'keahlian' && (
          <div className="cbox">
            <h2>Kemampuan pegawai</h2>
            <AgentSkills slug={id} packageCode={b.template_code} />
          </div>
        )}

        {tab === 'telegram' && telegram === 'on' && <TelegramTab bot={b} />}

        {tab === 'whatsapp' && canWhatsApp(b) && <WhatsAppTab bot={b} />}

        {tab === 'ingatan' && <AgentMemory bot={b} />}
      </div>
    </section>
  )
}

// What a package employee does by default, what it must ask first, and what it may never touch.
// Plain language for the owner; model tier and channel ids stay in admin mode.
function PackageFacts({ t, admin }: { t: Template; admin: boolean }) {
  const facts: [string, string[]][] = [
    ['Jadwal dan tugas rutin', t.schedules.map((s) => `${s.title} · ${s.when}`)],
    ['Menunggu persetujuan Anda', t.approvals],
    ['Hanya dikerjakan manusia', t.human_only],
  ]
  const channelNames: Record<string, string> = {
    whatsapp: 'WhatsApp',
    telegram: 'Telegram',
    instagram_dm: 'Instagram',
    marketplace_chat: 'Marketplace',
    email_outbound: 'Email',
    customer_outbound: 'Email ke pelanggan',
    web_dashboard: 'Layar kerja',
    triggers: 'Pemicu otomatis',
  }
  const tierNames: Record<string, string> = { fast: 'Cepat', balanced: 'Seimbang', advanced: 'Teliti', multimodal: 'Bisa membaca gambar' }
  return (
    <div className="cbox pkg-facts" aria-labelledby="pkg-facts-h">
      <h2 id="pkg-facts-h">Ketentuan dari paket {t.title || t.code}</h2>
      {t.summary && <p className="quiet">{t.summary}</p>}
      <div className="pkg-grid">
        {facts.map(([title, rows]) => (
          <section key={title} className="pkg-block">
            <h3>{title}</h3>
            {rows.length === 0 ? (
              <p className="quiet small">Tidak ada.</p>
            ) : (
              <ul className="pkg-list">
                {rows.map((row) => (
                  <li key={row}>{row}</li>
                ))}
              </ul>
            )}
          </section>
        ))}
        <section className="pkg-block">
          <h3>Info yang boleh dibaca</h3>
          {t.knowledge.allowed.length === 0 ? (
            <p className="quiet small">Belum ditentukan.</p>
          ) : (
            <ul className="pkg-list">
              {t.knowledge.allowed.map((row) => (
                <li key={row}>{row}</li>
              ))}
            </ul>
          )}
        </section>
        <section className="pkg-block">
          <h3>Info yang tidak boleh dibaca</h3>
          {t.knowledge.denied.length === 0 ? (
            <p className="quiet small">Tidak ada batasan tambahan.</p>
          ) : (
            <ul className="pkg-list">
              {t.knowledge.denied.map((row) => (
                <li key={row}>{row}</li>
              ))}
            </ul>
          )}
        </section>
        <section className="pkg-block">
          <h3>Fitur yang belum tersedia</h3>
          {t.tools_unavailable.length === 0 ? (
            <p className="quiet small">Semua kebutuhan pegawai ini sudah tersedia.</p>
          ) : (
            <ul className="pkg-list">
              {t.tools_unavailable.map((row) => (
                <li key={row}>
                  {row} <span className="pill plain">Belum tersedia</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
      {admin && (
        <dl className="kv kv-wide">
          <dt>Tingkat model</dt>
          <dd>{tierNames[t.model_tier] ?? (t.model_tier || 'Seimbang')}</dd>
          <dt>Kanal</dt>
          <dd>{t.channels.length ? t.channels.map((c) => channelNames[c] ?? c).join(', ') : 'Belum ada'}</dd>
          <dt>Kode paket</dt>
          <dd>{t.code}</dd>
          <dt>Kemampuan bawaan</dt>
          <dd>{t.skills.length} kemampuan</dd>
        </dl>
      )}
    </div>
  )
}

// ---------- Ubah ----------
// Same limits as the create dialog and the BFF: name/role/team 1-40 chars, persona 1-2000.
function check(f: { name: string; role: string; team: string; persona: string }, personaRequired = true) {
  const e: Partial<Record<'name' | 'role' | 'team' | 'persona', string>> = {}
  for (const [k, label] of [['name', 'Nama'], ['role', 'Peran'], ['team', 'Tim']] as const) {
    const v = f[k].trim()
    if (!v) e[k] = `${label} wajib diisi.`
    else if (v.length > 40) e[k] = `${label} maksimal 40 karakter.`
  }
  if (!e.name && !/[a-z0-9]/i.test(f.name.normalize('NFKD'))) e.name = 'Nama harus memuat huruf atau angka.'
  if (personaRequired) {
    if (!f.persona.trim()) e.persona = 'Persona wajib diisi.'
    else if (f.persona.length > 2000) e.persona = 'Persona maksimal 2.000 karakter.'
  }
  return e
}

export function AgentEdit({ id }: { id: string }) {
  const { bots, refreshBots, flash, setDialog } = useData()
  const admin = useAdminMode()
  const botFn = useCallback(() => api.bot(id), [id])
  const bot = useLoad(botFn)
  const choices = useModelChoices()
  const [f, setF] = useState({ name: '', role: '', team: '', color: 'plain', persona: '', model: '', effort: '' })
  const [newTeam, setNewTeam] = useState(false)
  const [touched, setTouched] = useState(false)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const d = bot.data

  useEffect(() => {
    if (d) setF({ name: d.name, role: d.role, team: d.team, color: d.color || 'plain', persona: d.persona, model: modelKey(d.provider, d.model), effort: d.effort })
  }, [d])

  // The technical edit page is admin-only: everyone else gets the simple dialog over the detail page.
  useEffect(() => {
    if (admin || !d) return
    go(agenPath(id), true)
    setDialog({ kind: 'edit', bot: d })
  }, [admin, d, id, setDialog])

  if (!admin) return null
  if (bot.state === 'loading') return <section className="page"><Preparing what="pegawai ini" min={320} /></section>
  if (bot.state === 'error' || !d)
    return (
      <section className="page">
        <a className="back" href="#/agen">
          Semua pegawai AI
        </a>
        <ErrorLine text={bot.error} onRetry={bot.retry} />
      </section>
    )

  const ro = d.builtin // builtin: only the colour (the BFF enforces the same)
  // A package employee's persona is the package's own: the BFF refuses an edit, so do not offer or send one.
  const personaRo = ro || !!d.template_code
  const errs = ro ? {} : check(f, !personaRo)
  const teams = [...new Set(bots.map((b) => b.team))]
  const set = (k: keyof typeof f, v: string) => setF((x) => ({ ...x, [k]: v }))

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setTouched(true)
    if (Object.keys(errs).length) return
    const patch: Record<string, string | null> = {}
    if (!ro) for (const k of ['name', 'role', 'team'] as const) if (f[k].trim() !== d![k].trim()) patch[k] = f[k].trim()
    if (f.color !== (d!.color || 'plain')) patch.color = f.color
    if (f.model !== modelKey(d!.provider, d!.model)) Object.assign(patch, splitModel(f.model))
    if (f.effort !== d!.effort) patch.reasoning_effort = f.effort || null
    if (!Object.keys(patch).length) return setProblem('Belum ada yang diubah.')
    setBusy(true)
    setProblem('')
    try {
      await api.updateBot(id, patch)
      await refreshBots().catch(() => [])
      flash(`Pegawai AI ${f.name.trim()} disimpan`)
      go(agenPath(id))
    } catch (err) {
      setProblem(errText(err))
      setBusy(false)
    }
  }

  const fe = (k: 'name' | 'role' | 'team' | 'persona') => (touched || f[k] !== d[k]) && errs[k]
  return (
    <section className="page">
      <a className="back" href={'#' + agenPath(id)}>
        {d.name}
      </a>
      <PageHead title={`Ubah ${d.name}`} />
      <form className="form-page" onSubmit={(e) => void submit(e)} noValidate>
        {ro && <p className="note-box">Pegawai bawaan: nama, peran, bagian, dan petunjuk tugas dikelola sistem. Warna, model, dan tingkat berpikir bisa diubah.</p>}
        {!ro && d.template_code && <p className="note-box">Pegawai dari paket: petunjuk tugas mengikuti paketnya. Nama, peran, bagian, dan warna bisa diubah.</p>}
        <fieldset disabled={busy} className="form-page">
          <label className="field">
            <span>Nama</span>
            <input value={f.name} maxLength={40} disabled={ro} aria-invalid={!!fe('name')} onChange={(e) => set('name', e.target.value)} />
            {fe('name') && <small className="err" role="alert">{errs.name}</small>}
          </label>
          <label className="field">
            <span>Peran</span>
            <input value={f.role} maxLength={40} disabled={ro} aria-invalid={!!fe('role')} onChange={(e) => set('role', e.target.value)} />
            {fe('role') && <small className="err" role="alert">{errs.role}</small>}
          </label>
          <label className="field">
            <span>Bagian</span>
            <select
              value={newTeam ? '__new' : f.team}
              disabled={ro}
              onChange={(e) => (e.target.value === '__new' ? (setNewTeam(true), set('team', '')) : (setNewTeam(false), set('team', e.target.value)))}
            >
              {teams.map((t) => (
                <option key={t} value={t}>
                  {teamLabel(t)}
                </option>
              ))}
              <option value="__new">Bagian baru…</option>
            </select>
            {newTeam && <input value={f.team} maxLength={40} placeholder="Nama bagian baru" aria-label="Nama bagian baru" aria-invalid={!!fe('team')} onChange={(e) => set('team', e.target.value)} />}
            {fe('team') && <small className="err" role="alert">{errs.team}</small>}
          </label>
          <div className="field">
            <span id="clr">Warna <Opt /></span>
            <div className="swatches" role="radiogroup" aria-labelledby="clr">
              {Object.entries(COLORS).map(([c, hex]) => (
                <button key={c} type="button" role="radio" aria-checked={c === f.color} aria-label={`Warna ${c}`} className="swatch" style={{ background: hex }} onClick={() => set('color', c)} />
              ))}
            </div>
          </div>
          <label className="field">
            <span>Persona</span>
            <textarea value={f.persona} rows={8} maxLength={2000} disabled={personaRo} aria-invalid={!!fe('persona')} onChange={(e) => set('persona', e.target.value)} />
            {fe('persona') && <small className="err" role="alert">{errs.persona}</small>}
            <small className="counter num">{f.persona.length} / 2.000</small>
            {!personaRo && d.template && <small className="quiet">Pegawai ini dibuat dari paket. Menyimpan petunjuk baru menggantikan teks paket.</small>}
          </label>
          <ModelPicker label="Model" choices={choices} value={f.model} onChange={(v) => set('model', v)} />
          <EffortSelect value={f.effort} onChange={(v) => set('effort', v)} />
          <small className="quiet">Bawaan memakai model standar agen ini. Pilihan baru berlaku di tugas berikutnya.</small>
        </fieldset>
        {problem && (
          <p className="problem-bar" role="alert">
            {problem}
          </p>
        )}
        <div className="form-actions">
          <button type="submit" className="btn primary" disabled={busy}>
            {busy ? 'Menyimpan...' : 'Simpan'}
          </button>
          <a className="btn quiet-btn" href={'#' + agenPath(id)}>
            Batal
          </a>
        </div>
      </form>
    </section>
  )
}

// #/agen/baru: the create dialog is reused; this route only opens it over the list.
export function AgentNew() {
  const { setDialog } = useData()
  useEffect(() => {
    go('/agen', true)
    setDialog({ kind: 'bot' })
  }, [setDialog])
  return null
}

export type { Bot }
