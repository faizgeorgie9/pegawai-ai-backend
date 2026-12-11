import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { ApiError, api, errText } from './bff'
import type { Bot, Template } from './bff'
import { BusinessProfileForm } from './business-profile'
import { useData } from './data'
import { agenPath } from './router'
import { divisionSections, freeDefaultName, roleSections, sectorMatches, splitSectorName, suggestedCount } from './industry-catalog'
import type { RoleRow as SectorRole } from './industry-catalog'
import { settleStart } from './onboarding-start'
import { StaggerUl } from './stagger'
import { BotAvatar, ErrorLine, roleLabel } from './ui'
import { Empty, useLoad } from './ui-basic'
import { AiGlyph, Preparing } from './ai-alive'
import { ModelPicker, modelChoiceLabel, splitModel, useModelChoices } from './ui-extra'
import { useCountUp } from './motion'
import './pages.css'
import './start.css'

// Onboarding by business sector (#/mulai, owner only): pick one of the sectors the catalog ships (22 today, or
// "Usaha lain" to pick the employees yourself), the page ticks the core roles for it, and the owner renames /
// unticks / adds roles, chooses one model for the team, then the page creates the employees and puts each
// division's team together. Plain Indonesian only, no dead rows: every role listed comes from the package
// catalog, so every one of them can be hired.

type Step = 'profil' | 'usaha' | 'pilih' | 'proses' | 'selesai'
type PickState = { on: boolean; name: string; model: string; values: Record<string, string> }
type RunStatus = 'wait' | 'doing' | 'done' | 'error'

interface RunRow {
  key: string
  name: string
  title: string
  role: string
  team: string
  templateId: string
  divisionId: string
  division: string
  status: RunStatus
  error: string
  bot: Bot | null
  values: Record<string, string>
  model: string
  provider: string
}

interface TeamRow {
  id: string // division id
  name: string
  status: 'doing' | 'done' | 'error'
  error: string
}

interface Choice {
  code: string
  tpl: Template
}

// Satu kelompok baris pegawai: kelompok relevansi sebuah sektor, atau kelompok divisi pada pilihan "Usaha lain".
type Section = { key: string; label: string; hint: string; collapsed: boolean; rows: SectorRole[] }

const statusWantsProfile = (e: unknown) => e instanceof ApiError && e.status === 409

const STATUS_PILL: Record<RunStatus, string> = { wait: 'idle', doing: 'run', done: 'ok', error: 'bad' }
const STATUS_TEXT: Record<RunStatus, string> = { wait: 'Menunggu', doing: 'Membuat…', done: 'Selesai', error: 'Gagal' }

// The count in "N pegawai sudah bekerja" ticks once when the result screen opens. It is its own component so the
// hook starts on that screen, not while the employees are still being made.
function ReadyCount({ n }: { n: number }) {
  const shown = useCountUp(n, 600)
  return (
    <b className="num start-ready-n">
      {shown}
    </b>
  )
}

export default function Mulai() {
  const { bots, me, settings, setDialog, flash, refreshBots, refreshGroups, refreshMe } = useData()
  const [step, setStep] = useState<Step>('profil')
  const [sectorId, setSectorId] = useState('')
  const [manual, setManual] = useState(false)
  const [query, setQuery] = useState('')
  const [picked, setPicked] = useState<Record<string, PickState>>({})
  const [teamModel, setTeamModel] = useState('')
  const [modelTouched, setModelTouched] = useState(false)
  const [modelRow, setModelRow] = useState('')
  const [rows, setRows] = useState<RunRow[]>([])
  const [teams, setTeams] = useState<TeamRow[]>([])
  const [progress, setProgress] = useState(0)
  const [problem, setProblem] = useState('')
  const [profileBlocked, setProfileBlocked] = useState(false)
  const [fieldErr, setFieldErr] = useState<Record<string, string>>({})
  const rowsRef = useRef<RunRow[]>([])
  const teamsRef = useRef<TeamRow[]>([])
  const started = useRef(false)
  const headRef = useRef<HTMLHeadingElement>(null)
  const fieldRefs = useRef<Record<string, HTMLInputElement | null>>({})
  const prevStep = useRef<Step>(step)
  const [focusKey, setFocusKey] = useState('')

  const catalogFn = useCallback(() => api.start(), [])
  const catalog = useLoad(catalogFn)
  const tpls = catalog.data?.templates ?? []
  const sectors = catalog.data?.sectors ?? []
  const byId = new Map(tpls.map((t) => [t.id, t]))
  const sector = sectors.find((s) => s.id === sectorId)
  // "Usaha lain": every role grouped by division. Built once per catalog load.
  const manualSections = useMemo(() => divisionSections(tpls), [tpls])
  const sections: Section[] = manual ? manualSections : roleSections(sector, byId)
  const shownSectors = sectors.filter((s) => sectorMatches(s, query))
  // One model control for the whole team: the plan's default until the owner changes it.
  const choices = useModelChoices()
  const teamChoice = modelTouched ? teamModel : (choices?.default_model ?? '')

  const profileFn = useCallback(() => api.businessProfile(), [])
  const profile = useLoad(profileFn)
  const profileChecked = useRef(false)
  const skipFocus = useRef(false)
  const [profileFilled, setProfileFilled] = useState(false)
  const hasProfile = profileFilled || (profile.state === 'ok' && profile.data?.complete === true)
  // First load: a complete Profil Bisnis skips straight to the sector list; a missing one is filled first.
  // That move is the data answering, not the owner clicking "Lanjut": the heading must not take focus (a page-wide
  // focus ring around a heading nobody asked for).
  useEffect(() => {
    if (profileChecked.current || profile.state === 'loading') return
    profileChecked.current = true
    const next: Step = profile.state === 'ok' && profile.data?.complete ? 'usaha' : 'profil'
    if (next !== step) skipFocus.current = true
    setStep(next)
  }, [profile.state, profile.data, step])

  const preselect = new Set(sections.flatMap((s) => s.rows.filter((r) => r.preselect).map((r) => r.code)))
  const takenNames = new Set(bots.map((b) => b.name.trim().toLowerCase()))

  // A tick, a name, the model, and the optional role fields per employee. Role fields start empty: the default is
  // a hint (the field placeholder), never a submitted value, so the BFF can resolve {{…}} against the real profile.
  // Until the owner touches a row the sector decides: core roles are ticked, and the name is the one this workspace
  // does not use yet.
  const entry = (code: string, tpl: Template): PickState =>
    picked[code] ?? { on: preselect.has(code), name: freeDefaultName(tpl, takenNames), model: '', values: {} }

  const setEntry = (code: string, tpl: Template, patch: Partial<PickState>) =>
    setPicked((p) => ({ ...p, [code]: { ...entry(code, tpl), ...patch } }))

  const selected: Choice[] = []
  for (const section of sections) {
    for (const row of section.rows) {
      if (entry(row.code, row.tpl).on) selected.push({ code: row.code, tpl: row.tpl })
    }
  }
  const n = selected.length

  const syncRows = (next: RunRow[]) => {
    rowsRef.current = next
    setRows(next)
  }
  const syncTeams = (next: TeamRow[]) => {
    teamsRef.current = next
    setTeams(next)
  }
  const patchRow = (i: number, patch: Partial<RunRow>) => {
    const next = rowsRef.current.map((r, j) => (j === i ? { ...r, ...patch } : r))
    syncRows(next)
  }

  // Name checks run on "Buat", so the owner is not interrupted while typing. Duplicates count both the list
  // being created and the employees that already work here.
  const validate = (): boolean => {
    const errs: Record<string, string> = {}
    const seen = new Map<string, number>()
    for (const c of selected) {
      const name = entry(c.code, c.tpl).name.trim().toLowerCase()
      if (name) seen.set(name, (seen.get(name) ?? 0) + 1)
    }
    const existing = new Set(bots.map((b) => b.name.trim().toLowerCase()))
    for (const c of selected) {
      const name = entry(c.code, c.tpl).name.trim()
      const low = name.toLowerCase()
      if (!name) errs[c.code] = 'Nama wajib diisi.'
      else if (name.length > 40) errs[c.code] = 'Nama maksimal 40 karakter.'
      else if (!/\p{L}/u.test(name)) errs[c.code] = 'Nama harus memuat huruf.'
      else if (existing.has(low) || (seen.get(low) ?? 0) > 1) errs[c.code] = 'Nama ini dipakai dua pegawai.'
    }
    setFieldErr(errs)
    const firstBad = selected.find((c) => errs[c.code])
    if (firstBad) setFocusKey(firstBad.code)

    const needsProfile = selected.length > 0 && !hasProfile
    const over = me ? Math.max(0, bots.length + n - me.limits.max_bots) : 0
    const next = over > 0 ? `Paket Anda memuat ${me!.limits.max_bots} pegawai. Kurangi ${over} pilihan.` : Object.keys(errs).length ? 'Periksa nama pegawai yang ditandai.' : ''
    setProfileBlocked(needsProfile)
    setProblem(needsProfile ? 'Lengkapi Profil Bisnis dulu sebelum membuat pegawai siap pakai.' : next)
    return next === '' && !needsProfile
  }

  const create = () => {
    if (n === 0 || !validate()) return
    setProfileBlocked(false)
    const list: RunRow[] = selected.map((c) => {
      const e = entry(c.code, c.tpl)
      const chosen = splitModel(e.model || teamChoice)
      return {
        key: c.code,
        name: e.name.trim(),
        title: c.tpl.title,
        role: c.tpl.title,
        team: c.tpl.division?.name || c.tpl.team,
        templateId: c.tpl.id,
        divisionId: c.tpl.division?.id || c.tpl.team,
        division: c.tpl.division?.name || c.tpl.team,
        status: 'wait',
        error: '',
        bot: null,
        values: e.values,
        model: chosen.model ?? '',
        provider: chosen.provider ?? '',
      }
    })
    syncRows(list)
    syncTeams([])
    setProgress(1)
    setStep('proses')
  }

  // Sequential on purpose: the BFF has no bulk-create, and each employee can take up to 40 seconds. Teams are
  // made after the people, one per division with at least two members (at most six). A team that fails never
  // undoes an employee.
  async function runAll() {
    const successes: { divisionId: string; division: string; botId: string }[] = []
    for (const r of rowsRef.current) {
      if (r.status === 'done' && r.bot) successes.push({ divisionId: r.divisionId, division: r.division, botId: r.bot.id })
    }
    let attempted = successes.length
    setProgress(Math.max(1, attempted))

    for (let i = 0; i < rowsRef.current.length; i++) {
      if (rowsRef.current[i].status === 'done') continue
      const row = rowsRef.current[i]
      attempted += 1
      setProgress(attempted)
      patchRow(i, { status: 'doing', error: '' })
      try {
        const values = Object.fromEntries(Object.entries(row.values).filter(([, v]) => v.trim() !== ''))
        const bot = await api.createBot({
          name: row.name,
          role: row.role,
          team: row.team,
          template: row.templateId,
          ...(Object.keys(values).length ? { values } : {}),
          ...(row.model && row.provider ? { model: row.model, provider: row.provider } : {}),
        })
        patchRow(i, { status: 'done', bot })
        successes.push({ divisionId: row.divisionId, division: row.division, botId: bot.id })
      } catch (e) {
        if (statusWantsProfile(e)) setProfileBlocked(true)
        patchRow(i, { status: 'error', error: errText(e) })
      }
    }

    const groups = new Map<string, { label: string; ids: string[] }>()
    for (const s of successes) {
      const g = groups.get(s.divisionId) ?? { label: s.division, ids: [] }
      g.ids.push(s.botId)
      groups.set(s.divisionId, g)
    }
    for (const [id, g] of groups) {
      if (g.ids.length < 2) continue
      const prev = teamsRef.current.find((t) => t.id === id)
      if (prev?.status === 'done') continue
      const name = `Tim ${g.label}`
      const keep = (t: TeamRow) => syncTeams([...teamsRef.current.filter((x) => x.id !== id), t])
      keep({ id, name, status: 'doing', error: '' })
      try {
        const group = await api.createGroup(name, g.ids.slice(0, 6))
        keep({ id, name: group.name.trim() || name, status: 'done', error: '' })
      } catch (e) {
        keep({ id, name, status: 'error', error: errText(e) })
      }
    }

    const finalRows = rowsRef.current
    const done = finalRows.filter((r) => r.status === 'done').length
    if (done > 0 && done === finalRows.length) flash(`${done} pegawai siap bekerja`)
    refreshMe()
    // A failed final read must not hide the result: the employees were created and this screen reads the
    // rows made so far, while the next page load re-reads the lists. Without this the run stops silently on
    // the progress step with every row saying "Selesai" and no button left.
    await Promise.all([refreshBots(), refreshGroups()]).catch(() => [])
    setStep('selesai')
  }

  // Reaching the result (all made, partly made, or none) counts as finishing: no forced trip back here.
  useEffect(() => {
    if (step === 'selesai') settleStart()
  }, [step])

  // StrictMode runs the effect twice in development; the guard keeps one pass (each pass creates employees).
  useEffect(() => {
    if (step !== 'proses' || started.current) return
    started.current = true
    void runAll()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step])

  // A new step moves focus to its heading, so a keyboard or screen-reader user lands on the new question.
  // The first step is already on screen at a direct load, so it must not take focus or show a focus ring;
  // comparing against the previous step also survives StrictMode's double effect run in development.
  useEffect(() => {
    if (prevStep.current === step) return
    prevStep.current = step
    if (skipFocus.current) {
      skipFocus.current = false
      return
    }
    headRef.current?.focus()
  }, [step])

  // After a failed check, the first input with a message gets focus and is scrolled into view; the owner
  // otherwise only sees the summary line while the field itself is off-screen.
  useEffect(() => {
    if (!focusKey) return
    const el = fieldRefs.current[focusKey]
    setFocusKey('')
    if (!el) return
    el.focus({ preventScroll: true })
    el.scrollIntoView({ block: 'center', inline: 'nearest' })
  }, [focusKey])

  const retry = () => {
    const next = rowsRef.current.map((r) => (r.status === 'error' ? { ...r, status: 'wait' as RunStatus, error: '' } : r))
    syncRows(next)
    setProgress(next.filter((r) => r.status === 'done').length)
    setStep('proses')
    void runAll()
  }

  // On "Usaha lain" there is no sector name to print; the sentences that mention the business fall back to
  // "usaha Anda" so the result screen still reads as a finished sentence.
  const businessLabel = sector?.name_id ?? 'usaha Anda'

  const sub =
    step === 'profil'
      ? 'Cukup nama usaha dulu, lalu pilih pegawai yang cocok.'
      : step === 'usaha'
        ? 'Pilih satu bidang, lalu lihat pegawai yang kami sarankan.'
        : step === 'pilih'
          ? 'Centang yang perlu, ubah nama dan modelnya bila suka.'
          : undefined

  // The rail counts the questions, not the two closing states: 3 questions without a complete Profil Bisnis,
  // 2 with one. It fills from the left as the owner moves.
  const railSteps: Exclude<Step, 'proses' | 'selesai'>[] = hasProfile ? ['usaha', 'pilih'] : ['profil', 'usaha', 'pilih']
  const railIndex = step === 'proses' || step === 'selesai' ? railSteps.length : Math.max(0, railSteps.indexOf(step))
  const railFraction = (railIndex + (step === 'proses' || step === 'selesai' ? 0 : 1)) / railSteps.length
  const railLabel =
    step === 'proses' ? 'Menyiapkan tim' : step === 'selesai' ? 'Selesai' : `Langkah ${railIndex + 1} dari ${railSteps.length}`

  const failed = rows.filter((r) => r.status === 'error')
  const allDone = rows.length > 0 && failed.length === 0
  const allFailed = rows.length > 0 && failed.length === rows.length
  const madeTeams = teams.filter((t) => t.status === 'done')
  const teamFailed = teams.some((t) => t.status === 'error')
  const runDone = rows.filter((r) => r.status === 'done').length

  // One row of the suggested list: tick, editable name, the role it does, and (when something is chosen) the
  // model it will use plus the optional role fields.
  const roleRow = (row: SectorRole, i: number) => {
    if (!byId.has(row.code)) return null
    const e = entry(row.code, row.tpl)
    const err = fieldErr[row.code]
    const fieldId = `nm-${row.code}`
    const rowModel = e.model || teamChoice
    return (
      <li key={row.code} className="start-emp" data-on={e.on || undefined} style={{ ['--i' as string]: i }}>
        <div className="start-emp-row" onClick={(ev) => {
          const t = ev.target as HTMLElement
          if (t.closest('input, label, button, a, select')) return
          setEntry(row.code, row.tpl, { on: !e.on })
        }}>
          <span className="start-emp-av" aria-hidden="true">
            {((e.name || row.tpl.title).trim().charAt(0) || '?').toUpperCase()}
          </span>
          <span className="start-emp-id">
            <input
              className="start-emp-name"
              ref={(el) => {
                fieldRefs.current[row.code] = el
              }}
              value={e.name}
              maxLength={40}
              autoComplete="off"
              placeholder="Tulis nama…"
              aria-label={`Nama untuk ${row.tpl.title}`}
              aria-invalid={err ? true : undefined}
              aria-describedby={err ? `${fieldId}-err` : undefined}
              onChange={(ev) => setEntry(row.code, row.tpl, { name: ev.target.value })}
            />
            <span className="start-emp-role">{row.tpl.title}</span>
            <small className="start-emp-why quiet">{row.tpl.summary}</small>
            {err && (
              <small className="err" role="alert" id={`${fieldId}-err`}>
                {err}
              </small>
            )}
          </span>
          <span className="start-emp-pick">
            <input
              className="start-emp-input"
              type="checkbox"
              checked={e.on}
              aria-label={row.tpl.title}
              onChange={(ev) => setEntry(row.code, row.tpl, { on: ev.target.checked })}
            />
            <span className="start-emp-check" aria-hidden="true" />
          </span>
        </div>
        {e.on && choices !== null && (
          <div className="start-emp-model">
            <small className="quiet small">Model: {modelChoiceLabel(choices, rowModel)}</small>
            <button
              type="button"
              className="btn link small"
              aria-expanded={modelRow === row.code}
              onClick={() => setModelRow(modelRow === row.code ? '' : row.code)}
            >
              {modelRow === row.code ? 'Tutup' : 'Ubah'}
            </button>
          </div>
        )}
        {e.on && modelRow === row.code && choices !== null && (
          <div className="start-emp-fields">
            <ModelPicker
              compact
              label={`Model untuk ${e.name || row.tpl.title}`}
              choices={choices}
              value={rowModel}
              summaryName={e.name || row.tpl.title}
              onChange={(v: string) => setEntry(row.code, row.tpl, { model: v })}
            />
          </div>
        )}
        {e.on && (row.tpl.fields ?? []).length > 0 && (
          <details className="start-more start-emp-more">
            <summary>Sesuaikan isian {row.tpl.title} (opsional)</summary>
            <div className="start-emp-fields">
              <div className="start-fields">
                <p className="quiet small">Kosongkan untuk memakai isian bawaan.</p>
                <div className="fields">
                  {row.tpl.fields.map((f) => (
                    <label className="field" key={f.key}>
                      <span>{f.label}</span>
                      <input
                        value={e.values[f.key] ?? ''}
                        maxLength={500}
                        autoComplete="off"
                        placeholder={f.default || undefined}
                        onChange={(ev) => setEntry(row.code, row.tpl, { values: { ...e.values, [f.key]: ev.target.value } })}
                      />
                      {f.help && <small className="quiet">{f.help}</small>}
                    </label>
                  ))}
                </div>
              </div>
            </div>
          </details>
        )}
      </li>
    )
  }

  return (
    <section className="page start-page" data-step={step}>
      <header className="start-head">
        <a className="back" href="#/">
          ← Beranda
        </a>
        <div className="start-head-row">
          <div className="start-titles">
            <h1>Siapkan pegawai AI Anda</h1>
            {sub && <p className="quiet">{sub}</p>}
          </div>
          {step !== 'proses' && step !== 'selesai' && (
            <p className="start-skip">
              <a className="btn link" href="#/" onClick={settleStart}>
                Lewati, saya tambah sendiri
              </a>
            </p>
          )}
        </div>
        <div className="start-rail">
          <span className="start-rail-track" aria-hidden="true">
            <i className="start-rail-fill" style={{ transform: `scaleX(${railFraction})` }} />
          </span>
          <span className="start-rail-count num">{railLabel}</span>
        </div>
      </header>

      {step === 'profil' && (
        <div className="start-step">
          <h2 ref={headRef} tabIndex={-1}>
            Kenali usaha Anda dulu
          </h2>
          <p className="quiet">
            Cukup nama usaha. Kontak hanya dipakai saat pegawai perlu keputusan Anda, dan isian lain bisa dilengkapi nanti di
            Pengaturan.
          </p>
          <div className="panel-card">
            <BusinessProfileForm
              light
              brandPrefill={settings.company_name}
              submitLabel="Simpan dan lanjut"
              onSaved={() => {
                setProfileFilled(true)
                setStep('usaha')
              }}
            />
          </div>
          {profile.state === 'error' && (
            <button type="button" className="btn quiet-btn" onClick={() => setStep('usaha')}>
              Lanjut tanpa Profil Bisnis
            </button>
          )}
        </div>
      )}

      {step === 'usaha' && (
        <div className="start-step">
          {bots.length > 0 && (
            <p className="note-box">Anda sudah punya {bots.length} pegawai. Pilihan di sini ditambahkan, tidak mengganti yang ada.</p>
          )}
          {hasProfile ? (
            <p className="quiet small">
              Profil Bisnis sudah lengkap.{' '}
              <a href="#/pengaturan/profil-bisnis">Ubah</a>
            </p>
          ) : (
            <p className="note-box">
              Profil Bisnis belum lengkap.{' '}
              <button type="button" className="btn link" onClick={() => setStep('profil')}>
                Isi sekarang
              </button>{' '}
              supaya pegawai siap pakai bisa dibuat.
            </p>
          )}
          <h2 ref={headRef} tabIndex={-1}>
            Usaha Anda bergerak di bidang apa?
          </h2>
          {catalog.state === 'loading' && <Preparing what="pilihan bidang usaha" size="sm" min={140} />}
          {catalog.state === 'error' && <ErrorLine text={catalog.error} onRetry={catalog.retry} />}
          {catalog.state === 'ok' && (
            <div className="start-search">
              <input
                type="search"
                value={query}
                onChange={(ev) => setQuery(ev.target.value)}
                placeholder="Cari jenis usaha…"
                aria-label="Cari jenis usaha"
                autoComplete="off"
              />
              <p className="start-search-note quiet small" role="status">
                {query.trim() === ''
                  ? `${sectors.length} jenis usaha`
                  : shownSectors.length > 0
                    ? `${shownSectors.length} dari ${sectors.length} jenis usaha cocok`
                    : 'Belum ada yang cocok. Coba kata lain, atau pilih "Usaha lain".'}
              </p>
            </div>
          )}
          {catalog.state === 'ok' && (
            <StaggerUl className="tpl-grid start-industries">
              {shownSectors.map((s) => {
                const { title, detail } = splitSectorName(s.name_id)
                return (
                  <li key={s.id}>
                    <button
                      type="button"
                      className="tpl"
                      title={s.name_id}
                      aria-pressed={!manual && sectorId === s.id}
                      onClick={() => {
                        setManual(false)
                        setSectorId(s.id)
                        setPicked({})
                        setModelRow('')
                      }}
                    >
                      <b className="start-industry-name">{title}</b>
                      <small className="start-industry-meta">
                        {detail || `${suggestedCount(s)} pegawai disarankan`}
                      </small>
                    </button>
                  </li>
                )
              })}
              <li>
                <button
                  type="button"
                  className="tpl start-industry-other"
                  aria-pressed={manual}
                  onClick={() => {
                    setManual(true)
                    setSectorId('')
                    setPicked({})
                    setModelRow('')
                  }}
                >
                  <b className="start-industry-name">Usaha lain</b>
                  <small className="start-industry-meta">Pilih pegawai sendiri</small>
                </button>
              </li>
            </StaggerUl>
          )}
          <div className="start-foot start-foot-sticky">
            <a className="btn quiet-btn" href="#/" onClick={settleStart}>
              Batal
            </a>
            <button type="button" className="btn primary" disabled={!sectorId && !manual} onClick={() => setStep('pilih')}>
              Lanjut
            </button>
          </div>
        </div>
      )}

      {step === 'pilih' && (
        <div className="start-step">
          <div className="start-biz">
            <span className="start-biz-label">{manual ? 'Pilihan' : 'Bidang usaha'}</span>
            <strong>{manual ? 'Usaha lain' : sector?.name_id}</strong>
            <button type="button" className="btn link small" onClick={() => setStep('usaha')}>
              Ubah
            </button>
          </div>
          <h2 ref={headRef} tabIndex={-1}>
            {manual ? 'Pilih pegawai sendiri' : `Pegawai yang kami sarankan untuk ${sector?.name_id}`}
          </h2>
          {manual && (
            <p className="quiet small">Centang pegawai yang cocok untuk usaha Anda. Nama dan model bisa diubah di tiap baris.</p>
          )}
          {sector?.example_needs_id && <p className="start-sector-line">{sector.example_needs_id}</p>}
          {sector?.special_boundary_id && <p className="start-sector-note quiet small">{sector.special_boundary_id}</p>}

          {catalog.state === 'error' && (
            <div className="start-step">
              <ErrorLine text={catalog.error} onRetry={catalog.retry} />
              <button type="button" className="btn soft" onClick={() => setDialog({ kind: 'bot' })}>
                Tambah satu per satu
              </button>
            </div>
          )}

          {catalog.state === 'loading' && <Preparing what="pilihan pegawai" size="sm" min={140} />}

          {catalog.state === 'ok' && choices !== null && choices.models.length > 0 && (
            <div className="start-model">
              <ModelPicker value={teamChoice} onChange={(v: string) => {
                setModelTouched(true)
                setTeamModel(v)
              }} choices={choices} label="Model AI untuk tim ini" summaryName="Tim ini" />
              <p className="quiet small">Berlaku untuk pegawai yang dibuat sekarang. Model tiap pegawai bisa diubah di barisnya.</p>
            </div>
          )}

          {catalog.state === 'ok' && sections.length > 0 && (
            <div className="start-groups" data-stagger>
              {sections.map((section) => {
                const chosen = section.rows.filter((r) => entry(r.code, r.tpl).on).length
                const list = (
                  <ul className="start-list" data-stagger>
                    {section.rows.map((row, i) => roleRow(row, i))}
                  </ul>
                )
                return (
                  <section key={section.key} className="start-div" aria-labelledby={`rel-${section.key}`}>
                    <div className="start-div-head">
                      <h3 id={`rel-${section.key}`}>{section.label}</h3>
                      {chosen > 0 && <span className="pill ok">{chosen} dipilih</span>}
                      {section.hint && <span className="quiet small">{section.hint}</span>}
                    </div>
                    {section.collapsed ? (
                      <details className="start-more">
                        <summary>
                          Lihat {section.rows.length} pilihan lain
                          {chosen > 0 ? ` (${chosen} dipilih)` : ''}
                        </summary>
                        {list}
                      </details>
                    ) : (
                      list
                    )}
                  </section>
                )
              })}
            </div>
          )}

          {catalog.state === 'ok' && sections.length === 0 && (
            <Empty title="Bidang ini belum punya pegawai yang siap">
              <button type="button" className="btn soft" onClick={() => setDialog({ kind: 'bot' })}>
                Tambah satu per satu
              </button>
            </Empty>
          )}

          {problem && (
            <div className="problem-bar" role="alert">
              {problem}
            </div>
          )}
          {profileBlocked && (
            <p className="note-box" role="alert">
              Pegawai siap pakai butuh Profil Bisnis.{' '}
              <a href="#/pengaturan/profil-bisnis">Isi Profil Bisnis dulu</a>.
            </p>
          )}

          <div className="start-foot start-foot-sticky">
            <p id="start-sum" className="quiet" role="status">
              <span className="num">{n}</span> pegawai dipilih
            </p>
            <button
              type="button"
              className="btn quiet-btn"
              onClick={() => {
                setProblem('')
                setFieldErr({})
                setStep('usaha')
              }}
            >
              Kembali
            </button>
            {n > 0 && (
              <button type="button" className="btn primary" onClick={create}>
                Buat {n} pegawai
              </button>
            )}
          </div>
        </div>
      )}

      {step === 'proses' && (
        <div className="start-step">
          <h2 ref={headRef} tabIndex={-1}>
            Menyiapkan pegawai Anda
          </h2>
          <p role="status" className="quiet start-run-line">
            Membuat <span className="num">{progress}</span> dari <span className="num">{rows.length}</span>… Tiap pegawai bisa
            sampai 40 detik. Jangan tutup halaman ini.
          </p>
          <span className="start-run-bar" aria-hidden="true">
            <i style={{ transform: `scaleX(${rows.length ? runDone / rows.length : 0})` }} />
          </span>
          <ul className="start-list start-run-list">
            {rows.map((r) => (
              <li key={r.key} className="start-run" data-status={r.status}>
                <span className="start-run-glyph" aria-hidden="true">
                  <AiGlyph state={r.status === 'doing' ? 'working' : r.status === 'done' ? 'done' : 'idle'} size={22} />
                </span>
                <span className="start-emp-id">
                  <b>{r.name}</b>
                  <small className="quiet">{r.title}</small>
                  {r.status === 'error' && <small className="err">{r.error}</small>}
                </span>
                <span className={`pill ${STATUS_PILL[r.status]}`}>{STATUS_TEXT[r.status]}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {step === 'selesai' && (
        <div className="start-step">
          {allDone ? (
            <div className="start-ready" data-stagger>
              <div className="start-ready-head">
                <span className="start-ready-glyph">
                  <AiGlyph state="done" size={44} title="Selesai" />
                </span>
                <div className="start-ready-text">
                  <h2 ref={headRef} tabIndex={-1}>
                    Tim Anda siap
                  </h2>
                  <p className="start-ready-line">
                    <ReadyCount n={rows.length} /> pegawai sudah bekerja untuk {businessLabel}.
                  </p>
                </div>
              </div>
              <ul className="start-list start-done-list">
                {rows.map((r) => (
                  <li key={r.key} className="start-done">
                    <BotAvatar bot={r.bot ?? undefined} size={28} />
                    <span className="start-emp-id">
                      <b>{r.name}</b>
                      <small className="quiet">{roleLabel(r.role)}</small>
                    </span>
                    {r.bot && (
                      <a className="btn link" href={'#' + agenPath(r.bot.id)}>
                        Lihat
                      </a>
                    )}
                  </li>
                ))}
              </ul>
              {madeTeams.length > 0 && (
                <p className="quiet small">Grup kerja sekaligus dibuat: {madeTeams.map((t) => t.name).join(', ')}.</p>
              )}
              {teamFailed && <p className="note-box">Tim belum bisa dibuat. Anda bisa membuatnya nanti di halaman Tim.</p>}
              <div className="start-actions">
                <a className="btn primary" href="#/pengetahuan">
                  Isi pengetahuan bisnis
                </a>
                <a className="btn soft" href="#/">
                  Ke Beranda
                </a>
              </div>
            </div>
          ) : (
            <div className="start-ready start-ready-problem">
              <div className="start-ready-head">
                <span className="start-ready-glyph">
                  <AiGlyph state="idle" size={44} />
                </span>
                <div className="start-ready-text">
                  <h2 ref={headRef} tabIndex={-1}>
                    {allFailed ? 'Pegawai belum bisa dibuat' : 'Sebagian pegawai belum jadi'}
                  </h2>
                  {allFailed && <p className="quiet">Periksa pesan di tiap baris, lalu coba lagi.</p>}
                </div>
              </div>
              <ul className="start-list start-done-list">
                {rows.map((r) => (
                  <li key={r.key} className="start-run" data-status={r.status}>
                    <span className="start-run-glyph" aria-hidden="true">
                      <AiGlyph state={r.status === 'done' ? 'done' : 'idle'} size={22} />
                    </span>
                    <span className="start-emp-id">
                      <b>{r.name}</b>
                      <small className="quiet">{r.title}</small>
                      {r.status === 'error' && <small className="err">{r.error}</small>}
                    </span>
                    <span className={`pill ${r.status === 'done' ? 'ok' : 'bad'}`}>{r.status === 'done' ? 'Selesai' : 'Gagal'}</span>
                  </li>
                ))}
              </ul>
              {madeTeams.length > 0 && (
                <p className="quiet small">Grup kerja sekaligus dibuat: {madeTeams.map((t) => t.name).join(', ')}.</p>
              )}
              {profileBlocked && (
                <p className="note-box" role="alert">
                  Profil Bisnis belum lengkap.{' '}
                  <a href="#/pengaturan/profil-bisnis">Isi Profil Bisnis dulu</a>, lalu coba lagi.
                </p>
              )}
              <div className="start-actions">
                {failed.length > 0 && (
                  <button type="button" className="btn soft" onClick={retry}>
                    Coba lagi ({failed.length})
                  </button>
                )}
                <a className="btn quiet-btn" href="#/">
                  Ke Beranda
                </a>
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  )
}
