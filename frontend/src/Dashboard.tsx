import { useCallback, useEffect, useRef, useState } from 'react'
import { ActionCard } from './ActionCard'
import { useVisibleActions } from './actions'
import { useAdminMode, useIsAdmin } from './adminMode'
import { api } from './bff'
import type { ToolsInfo } from './bff'
import { readBoard, readConnections, readKb, useData } from './data'
import { HandoverAlert } from './handover-alert'
import { Onboarding, DEFAULT_NAME, hasName, onboardingClosed } from './Onboarding'
import type { Step } from './Onboarding'
import { groupPath } from './router'
import { StartChoice } from './start-choice'
import { TimAnda } from './TimAnda'
import { toolLabel } from './steps'
import { ErrorLine, nf, stamp } from './ui'
import { CapChip, CostMeter, Empty, PageHead, useLoad } from './ui-basic'
import type { Cap } from './ui-basic'
import './pages.css'

const startOfToday = () => new Date().setHours(0, 0, 0, 0) / 1000
const TOOLS_WAIT = 8000 // ms before "Tools" stops saying it is loading
// The newest runs answer "Tugas hari ini". 20 fills a busy day; past that the figure carries "+" like it did with 100,
// and the read is 18 KB smaller.
const RECENT_RUNS = 20
// /tools takes ~2 s in the BFF and only labels one row far down the page. The row reads this until it is on screen.
const toolsPending: Promise<ToolsInfo> = new Promise(() => {})

type Row = { href: string; name: string; detail: string; cap: Cap; label?: string }

// What waits for the user and what is next, from the task board: the Perlu Anda cards and the queue's scheduled tasks.
// shortcut: reads the board's first cards of each column (up to 40); a board that long needs its own endpoint.
async function loadWork() {
  const board = await readBoard()
  const col = (id: string) => board.columns.find((c) => c.id === id)?.cards ?? []
  const plans = board.columns.flatMap((c) => c.cards).filter((c) => c.kind === 'plan')
  const upcoming = col('queue')
    .filter((c) => c.kind === 'task' && c.status === 'scheduled' && c.scheduled_at > 0)
    .sort((a, b) => a.scheduled_at - b.scheduled_at)
    .slice(0, 3)
  return { waiting: col('needs_you'), upcoming, anyPlan: plans.length > 0, approved: plans.some((c) => c.status !== 'review') }
}

// One line that holds the height of the empty note, so a panel that finishes empty does not jump (CLS).
const PanelWaiting = () => (
  <p className="quiet state-note" role="status">
    Memuat…
  </p>
)

// Beranda answers one question: what do I need to do today?
// The head and the panel frames paint before any BFF data: each panel fills on its own, so the first frame is the
// page instead of a full-page skeleton (the skeleton was the whole reason LCP sat 1.5 s behind FCP on a phone).
export default function Dashboard() {
  const { bots, groups, runs, me, settings, loadState, error, reload } = useData()
  const admin = useAdminMode()
  const isAdmin = useIsAdmin()
  const workFn = useCallback(() => loadWork(), [])
  const work = useLoad(workFn)
  const kbFn = useCallback(() => readKb(), [])
  const kb = useLoad(kbFn)
  const connFn = useCallback(() => readConnections(), [])
  const conn = useLoad(connFn)
  const recentFn = useCallback(() => api.runs('recent', RECENT_RUNS), [])
  const actFn = useCallback(() => api.activity({ limit: 5 }), [])
  const recent = useLoad(recentFn)
  const act = useLoad(actFn)
  const approvals = useVisibleActions() // risky agent actions waiting for the user (and the ones just decided)
  const ready = loadState === 'ok'

  // The capability list sits below the fold, and its one dynamic row ("Alat") costs a 2 s BFF read that visits every
  // employee. Start that read when the list scrolls into view; the row waits on "Memeriksa..." until then, as before.
  const capsRef = useRef<HTMLElement>(null)
  const [toolsOn, setToolsOn] = useState(false)
  useEffect(() => {
    if (toolsOn) return
    const el = capsRef.current
    if (!el) return
    if (typeof IntersectionObserver !== 'function') return setToolsOn(true)
    // The bottom 80 px of the viewport do not count: a panel's top edge peeking in is not its rows being read.
    const io = new IntersectionObserver(
      (entries) => {
        if (!entries.some((e) => e.isIntersecting)) return
        setToolsOn(true)
        io.disconnect()
      },
      { rootMargin: '0px 0px -80px 0px' },
    )
    io.observe(el)
    return () => io.disconnect()
  }, [ready, toolsOn])
  const toolsFn = useCallback(() => (toolsOn ? api.tools() : toolsPending), [toolsOn])
  const tools = useLoad(toolsFn)
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    setSlow(false)
    if (!toolsOn || tools.state !== 'loading') return
    const t = window.setTimeout(() => setSlow(true), TOOLS_WAIT)
    return () => window.clearTimeout(t)
  }, [toolsOn, tools.state])

  // A failed first load keeps its own screen: the panels below would only repeat the same error.
  if (loadState === 'error')
    return (
      <section className="page">
        <PageHead inline title="Beranda" sub="Yang perlu Anda lakukan hari ini." />
        <ErrorLine text={error} onRetry={reload} />
      </section>
    )

  const team = groups[0] // "Beri tugas ke tim" opens the first team (Marketing) with the message box ready
  const ask = team ? `#${groupPath(team.id)}?tulis=1` : '#/grup'
  const w = work.data
  const upcoming = w?.upcoming ?? []
  const waitingCount = approvals.length + (w?.waiting.length ?? 0)
  const defaultName = settings.company_name.trim() === DEFAULT_NAME
  // A brand-new workspace: the owner picks a way to get the first employees instead of the guide (its steps need them).
  const freshStart = ready && isAdmin && bots.length === 0

  const steps: Step[] = [
    {
      id: 'name',
      title: 'Isi nama bisnis',
      hint: 'Nama bisnis Anda tampil di menu samping.',
      done: hasName(settings.company_name),
      href: '#/pengaturan/umum',
      action: defaultName ? 'Ganti nama' : 'Isi nama',
    },
    { id: 'kb', title: 'Tambahkan pengetahuan bisnis', hint: 'Unggah berkas atau link agar pegawai AI mengenal bisnis Anda.', done: (kb.data?.length ?? 0) > 0, href: '#/pengetahuan', action: 'Tambah' },
    { id: 'drive', title: 'Sambungkan Google Drive', hint: 'Ambil berkas langsung dari Drive.', done: !!conn.data?.some((c) => c.provider === 'gdrive' && (c.status === 'connected' || c.status === 'needs_scope')), href: '#/aplikasi', action: 'Sambungkan', optional: true },
    { id: 'plan', title: 'Minta rencana konten pertama', hint: 'Beri tugas ke tim Marketing: minta rencana konten.', done: !!w?.anyPlan, href: ask, action: 'Beri tugas' },
    { id: 'approve', title: 'Setujui rencana konten', hint: 'Tim mulai bekerja setelah Anda setuju.', done: !!w?.approved, href: w?.waiting.some((c) => c.kind === 'plan') ? '#/kanban' : ask, action: 'Tinjau' },
  ]
  // Wait for the data the steps are read from, so the card does not flash steps that are already done.
  const stepsReady = work.state !== 'loading' && kb.state !== 'loading' && conn.state !== 'loading'

  const day = startOfToday()
  const todayRuns = (recent.data ?? []).filter((r) => r.started_at >= day).length + runs.filter((r) => r.started_at >= day).length
  const capped = (recent.data?.length ?? 0) >= RECENT_RUNS && (recent.data ?? []).every((r) => r.started_at >= day)
  const toolsets = tools.data ? new Set(tools.data.bots.flatMap((b) => b.toolsets.filter((t) => t.enabled).map((t) => t.name))).size : 0
  const toolsOk = !!tools.data && tools.data.bots.some((b) => b.ok)
  const toolsRow: Row = toolsOk
    ? { href: '#/tools', name: 'Alat', detail: `${toolsets} alat aktif`, cap: 'ok' }
    : tools.state === 'loading' && !slow
      ? { href: '#/tools', name: 'Alat', detail: 'Memeriksa...', cap: 'unknown', label: 'Memeriksa' }
      : { href: '#/tools', name: 'Alat', detail: 'Belum terjawab. Buka Kemampuan untuk mencoba lagi.', cap: 'unknown', label: 'Belum terjawab' }
  const caps: Row[] = [
    { href: '#/agen', name: 'Agen', detail: 'Daftar, buat, ubah, hapus', cap: 'ok' },
    toolsRow,
    { href: '#/marketing', name: 'Marketing', detail: 'Memakai pengetahuan dan katalog Colorbox', cap: 'ok' },
    { href: '#/cs', name: 'Layanan pelanggan', detail: 'Jawaban perlu ditinjau manusia', cap: 'ok' },
    { href: '#/kanban', name: 'Jadwal & tugas', detail: 'Tugas berulang dan rencana konten', cap: 'ok' },
    { href: '#/scheduler', name: 'Jadwal berulang', detail: 'Diatur dari papan Jadwal & tugas', cap: 'ok' },
    { href: '#/computer-use', name: 'Komputer', detail: 'Kendali komputer, belum dibuka', cap: 'blocked' },
  ]
  // The two panels take their compact (empty) form from the first frame, so filling them in never changes their height.
  const needsEmpty = !w || (w.waiting.length === 0 && approvals.length === 0)
  const nextEmpty = !w || upcoming.length === 0

  return (
    <section className="page">
      <PageHead
        inline
        title="Beranda"
        sub="Yang perlu Anda lakukan hari ini."
        actions={
          ready && bots.length >= 2 ? (
            <a className="btn primary" href={ask} aria-label="Beri tugas ke tim">
              <span>
                Beri tugas<span className="hide-sm"> ke tim</span>
              </span>
            </a>
          ) : undefined
        }
      />

      <HandoverAlert />
      {freshStart && <StartChoice />}
      {!freshStart && !stepsReady && !onboardingClosed() && <div className="panel-card onboard-row onb-skel" aria-hidden="true" />}
      {!freshStart && stepsReady && <Onboarding steps={steps} />}

      <div className="two">
        <section className="panel-card" data-empty={needsEmpty ? '' : undefined} aria-labelledby="need-h">
          <h2 id="need-h">
            Perlu persetujuan Anda
            {waitingCount > 0 && <span className="pill warn count-pill">{waitingCount}</span>}
          </h2>
          {work.state === 'error' && <ErrorLine text={work.error} onRetry={work.retry} />}
          {work.state !== 'error' && !w && approvals.length === 0 && <PanelWaiting />}
          {approvals.length > 0 && (
            <div className="action-list">
              {approvals.map((a) => (
                <ActionCard key={a.id} action={a} />
              ))}
            </div>
          )}
          {w && w.waiting.length === 0 && approvals.length === 0 && <p className="quiet state-note">Tidak ada yang menunggu.</p>}
          {w && w.waiting.length > 0 && (
            <ul className="ledger">
              {w.waiting.slice(0, 5).map((c) => (
                <li key={c.id} className="ledger-row">
                  <span className="ledger-main">
                    <b>{c.title}</b>
                    <small>{[c.assignee?.name, c.line].filter(Boolean).join(': ')}</small>
                  </span>
                  <a className="btn primary sm" href="#/kanban">
                    Tinjau
                  </a>
                </li>
              ))}
              {w.waiting.length > 5 && (
                <li>
                  <a className="ledger-row ledger-more" href="#/kanban">
                    Dan {w.waiting.length - 5} lainnya di papan tugas
                  </a>
                </li>
              )}
            </ul>
          )}
        </section>

        <section className="panel-card" data-empty={nextEmpty ? '' : undefined} aria-labelledby="next-h">
          <h2 id="next-h">Jadwal berikutnya</h2>
          {work.state === 'error' && <ErrorLine text={work.error} onRetry={work.retry} />}
          {work.state !== 'error' && !w && <PanelWaiting />}
          {w && upcoming.length === 0 && <p className="quiet state-note">Belum ada jadwal terdekat.</p>}
          {upcoming.length > 0 && (
            <ul className="ledger">
              {upcoming.map((u) => (
                <li key={u.id} className="ledger-row">
                  <span className="ledger-main">
                    <b>{u.title}</b>
                    <small>{u.assignee?.name}</small>
                  </span>
                  <span className="num quiet small">{stamp(u.scheduled_at)}</span>
                </li>
              ))}
              <li>
                <a className="ledger-row ledger-more" href="#/kanban">
                  Lihat jadwal &amp; tugas
                </a>
              </li>
            </ul>
          )}
        </section>
      </div>

      <section className="panel-card cost-card cost-compact" aria-labelledby="cost-h">
        <h2 id="cost-h">Biaya bulan ini</h2>
        {me ? (
          <CostMeter u={me.usage} />
        ) : (
          <div className="cost-meter" role="status">
            <div className="cost-head">
              <span className="cost-spent num">–</span>
              <span className="quiet">Memuat…</span>
            </div>
          </div>
        )}
        <a className="btn link small cost-more" href="#/pengaturan/paket">
          Lihat rincian
        </a>
      </section>

      {/* Everything from here reads the workspace data (bots, runs, me): it appears in one commit once that is in,
          with nothing above it left to move. */}
      {ready && (
        <>
          <TimAnda />

          {admin && (
            <>
              <dl className="kpis">
                <div>
                  <dt>Tugas aktif</dt>
                  <dd className="num">{nf.format(runs.length)}</dd>
                </div>
                <div>
                  <dt>Tugas hari ini</dt>
                  <dd className="num">{recent.state === 'ok' ? `${nf.format(todayRuns)}${capped ? '+' : ''}` : '–'}</dd>
                </div>
                <div>
                  <dt>Pemakaian bulan ini</dt>
                  <dd className="num">{me ? nf.format(me.usage.tokens_month) : '–'}</dd>
                </div>
              </dl>

              <div className="two two--stack">
                <section className="panel-card" ref={capsRef} aria-labelledby="cap-h">
                  <h2 id="cap-h">Status kemampuan</h2>
                  <ul className="ledger">
                    {caps.map((c) => (
                      <li key={c.name}>
                        <a className="ledger-row" href={c.href}>
                          <span className="ledger-main">
                            <b>{c.name}</b>
                            <small>{c.detail}</small>
                          </span>
                          <CapChip cap={c.cap} label={c.label} />
                        </a>
                      </li>
                    ))}
                  </ul>
                </section>

                <section className="panel-card" data-empty={act.state !== 'ok' || act.data!.length === 0 ? '' : undefined} aria-labelledby="act-h">
                  <h2 id="act-h">Aktivitas terbaru</h2>
                  {act.state === 'loading' && <PanelWaiting />}
                  {act.state === 'error' && <ErrorLine text={act.error} onRetry={act.retry} />}
                  {act.state === 'ok' && act.data!.length === 0 && <Empty title="Belum ada aktivitas">Catatan muncul di sini saat agen bekerja.</Empty>}
                  {act.state === 'ok' && act.data!.length > 0 && (
                    <ul className="ledger">
                      {act.data!.slice(0, 5).map((r) => (
                        <li key={r.id} className="ledger-row">
                          <span className="ledger-main">
                            <b>{r.bot_name}</b>
                            <small>
                              {r.tool ? toolLabel(r.tool) : '–'} · <span className="num">{stamp(r.time)}</span>
                            </small>
                          </span>
                          <span className={`pill ${r.status === 'ok' ? 'ok' : 'bad'}`}>{r.status === 'ok' ? 'Berhasil' : 'Gagal'}</span>
                        </li>
                      ))}
                      <li>
                        <a className="ledger-row ledger-more" href="#/aktivitas">
                          Lihat semua
                        </a>
                      </li>
                    </ul>
                  )}
                </section>
              </div>
            </>
          )}
        </>
      )}
    </section>
  )
}
