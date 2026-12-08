import { useCallback } from 'react'
import { ActionCard } from './ActionCard'
import { useVisibleActions } from './actions'
import { useIsAdmin } from './adminMode'
import type { Connection, KbItem } from './bff'
import { readBoard, readConnections, readKb, useData } from './data'
import { HandoverAlert } from './handover-alert'
import { Onboarding, DEFAULT_NAME, hasName } from './Onboarding'
import type { Step } from './Onboarding'
import { groupPath } from './router'
import { StartChoice } from './start-choice'
import { ProfileReminder } from './profile-reminder'
import { useAutoStart } from './onboarding-start'
import { TimAnda } from './TimAnda'
import { ErrorLine, stamp, taskLine } from './ui'
import { Empty, PageHead, useLoad } from './ui-basic'
import { useRp } from './rupiah'
import { QuotaWarning } from './plan'
import './pages.css'


// What waits for the user and what is next, from the task board: the "Menunggu Anda" cards and the queue's scheduled tasks.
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

// Beranda answers one question: what do I need to do today? The owner sees the business; an employee sees only
// the work that waits for them (no bill, no setup guide, no admin tools).
export default function Dashboard() {
  const { bots, groups, settings, loadState, error, reload } = useData()
  const isAdmin = useIsAdmin()
  const workFn = useCallback(() => loadWork(), [])
  const work = useLoad(workFn)
  const kbFn = useCallback(() => (isAdmin ? readKb() : Promise.resolve<KbItem[]>([])), [isAdmin])
  const kb = useLoad(kbFn)
  const connFn = useCallback(() => (isAdmin ? readConnections() : Promise.resolve<Connection[]>([])), [isAdmin])
  const conn = useLoad(connFn)
  const approvals = useVisibleActions() // risky agent actions waiting for the user (and the ones just decided)
  const ready = loadState === 'ok'
  useAutoStart(isAdmin, ready, bots)

  // A failed first load keeps its own screen: the panels below would only repeat the same error.
  if (loadState === 'error')
    return (
      <section className="page">
        <PageHead title="Beranda" sub={isAdmin ? 'Yang perlu Anda kerjakan hari ini.' : 'Pekerjaan yang menunggu Anda hari ini.'} />
        <ErrorLine text={error} onRetry={reload} />
      </section>
    )

  const team = groups[0] // "Beri tugas ke tim" opens the first team (Marketing) with the message box ready
  const ask = team ? `#${groupPath(team.id)}?tulis=1` : '#/obrolan/grup'
  const w = work.data
  const upcoming = w?.upcoming ?? []
  const waiting = w?.waiting ?? []
  const waitingCount = approvals.length + waiting.length
  const defaultName = settings.company_name.trim() === DEFAULT_NAME
  // A brand-new workspace: the owner picks a way to get the first employees instead of the guide (its steps need them).
  const freshStart = ready && isAdmin && bots.length === 0

  const steps: Step[] = [
    {
      id: 'name',
      title: 'Isi nama bisnis',
      hint: 'Nama bisnis Anda tampil di menu samping.',
      done: hasName(settings.company_name),
      href: '#/pengaturan/bisnis',
      action: defaultName ? 'Ganti nama' : 'Isi nama',
      secondary: true,
    },
    { id: 'kb', title: 'Tambahkan pengetahuan bisnis', hint: 'Unggah berkas atau link agar pegawai AI mengenal bisnis Anda.', done: (kb.data?.length ?? 0) > 0, href: '#/pengetahuan', action: 'Tambah' },
    { id: 'drive', title: 'Sambungkan Google Drive', hint: 'Ambil berkas langsung dari Drive.', done: !!conn.data?.some((c) => c.provider === 'gdrive' && (c.status === 'connected' || c.status === 'needs_scope')), href: '#/aplikasi', action: 'Sambungkan', optional: true },
    { id: 'plan', title: 'Minta rencana konten pertama', hint: 'Beri tugas ke tim Marketing: minta rencana konten.', done: !!w?.anyPlan, href: ask, action: 'Beri tugas' },
    { id: 'approve', title: 'Setujui rencana konten', hint: 'Tim mulai bekerja setelah Anda setuju.', done: !!w?.approved, href: waiting.some((c) => c.kind === 'plan') ? '#/kanban' : ask, action: 'Periksa' },
  ]
  const stepsReady = work.state !== 'loading' && kb.state !== 'loading' && conn.state !== 'loading'

  return (
    <section className="page">
      <PageHead
        inline
        title="Beranda"
        sub={isAdmin ? 'Yang perlu Anda kerjakan hari ini.' : 'Pekerjaan yang menunggu Anda hari ini.'}
        actions={
          isAdmin && ready && bots.length >= 2 ? (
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
      {isAdmin && ready && bots.length > 0 && <ProfileReminder />}
      {isAdmin && !freshStart && !stepsReady && <div className="panel-card onboard-row onb-skel" aria-hidden="true" />}
      {isAdmin && !freshStart && stepsReady && <Onboarding steps={steps} />}

      <section className="panel-card" aria-labelledby="need-h">
        <h2 id="need-h">
          {isAdmin ? 'Perlu tindakan Anda' : 'Untuk Anda'}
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
        {w && waiting.length === 0 && approvals.length === 0 && (
          <p className="quiet state-note">{isAdmin ? 'Tidak ada yang menunggu.' : 'Belum ada pekerjaan untuk Anda. Obrolan terakhir ada di bawah.'}</p>
        )}
        {waiting.length > 0 && (
          <ul className="ledger">
            {waiting.slice(0, 5).map((c) => (
              <li key={c.id} className="ledger-row">
                <span className="ledger-main">
                  <b>{c.title}</b>
                  <small>{[c.assignee?.name, taskLine(c.line)].filter(Boolean).join(': ')}</small>
                </span>
                <a className="btn soft sm" href="#/kanban">
                  {isAdmin ? 'Periksa' : 'Lihat'}
                </a>
              </li>
            ))}
            {waiting.length > 5 && (
              <li>
                <a className="ledger-row ledger-more" href="#/kanban">
                  Dan {waiting.length - 5} lainnya di papan tugas
                </a>
              </li>
            )}
          </ul>
        )}
        {waitingCount > 0 && (
          <a className="btn link small" href="#/kanban">
            {isAdmin ? 'Lihat semua yang menunggu' : 'Lihat semua tugas saya'}
          </a>
        )}
      </section>

      <div className="two two--fit">
        <section className="panel-card" aria-labelledby="today-h">
          <h2 id="today-h">Hari ini</h2>
          {work.state === 'error' && <ErrorLine text={work.error} onRetry={work.retry} />}
          {work.state !== 'error' && !w && <PanelWaiting />}
          {w && upcoming.length === 0 && <p className="quiet state-note">Belum ada jadwal hari ini.</p>}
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
                  Lihat jadwal
                </a>
              </li>
            </ul>
          )}
        </section>

        <Usage owner={isAdmin} />
      </div>

      {ready && <TimAnda />}
      {isAdmin && ready && bots.length === 0 && <Empty title="Belum ada pegawai AI">Mulai dari salah satu pilihan di atas untuk membuat pegawai pertama.</Empty>}
    </section>
  )
}

// The month's usage. The owner sees rupiah and the plan it belongs to; an employee sees the team's share and
// that the bill is the owner's business, never a dollar figure.
function Usage({ owner }: { owner: boolean }) {
  const { me } = useData()
  const rp = useRp()
  const u = me?.usage
  const pct = u?.percent ?? 0
  return (
    <section className="panel-card" aria-labelledby="usage-h">
      <h2 id="usage-h">{owner ? 'Pemakaian paket' : 'Pemakaian tim'}</h2>
      {!u ? (
        <div className="cost-meter" role="status">
          <div className="cost-head">
            <span className="cost-spent num">–</span>
            <span className="quiet">Memuat…</span>
          </div>
        </div>
      ) : owner ? (
        <div className="cost-meter" data-state={u.limit ? u.state : 'none'}>
          <div className="cost-head">
            <span className="cost-spent num">{rp(u.cost.usd)}</span>
            <small className="usd-note">{u.cost.label}</small>
            <span className="quiet">{u.limit ? `${pct}% dari paket bulan ini` : 'Tanpa batas biaya bulan ini.'}</span>
          </div>
          {u.limit && (
            <span className="set-meter" role="img" aria-label={`${pct} persen dari paket bulan ini`}>
              <span style={{ width: `${Math.min(100, pct)}%` }} />
            </span>
          )}
          <p className="quiet small">
            {u.limit ? `Sisa ${rp(u.remaining?.usd ?? '0')}. Tidak ada biaya tambahan di luar paket.` : 'Tidak ada biaya tambahan di luar paket.'}
          </p>
          <QuotaWarning u={u} plan={me?.plan.name ?? ''} />
          <a className="btn link small" href="#/pengaturan/paket">
            Lihat rincian
          </a>
        </div>
      ) : (
        <div className="cost-meter" data-state={u.limit ? u.state : 'none'}>
          <div className="cost-head">
            <span className="cost-spent num">{pct}%</span>
            <span className="quiet">dari paket tim bulan ini</span>
          </div>
          {u.limit && (
            <span className="set-meter" role="img" aria-label={`${pct} persen dari paket tim bulan ini`}>
              <span style={{ width: `${Math.min(100, pct)}%` }} />
            </span>
          )}
          <p className="quiet small">Tidak ada tagihan untuk staf. Pemilik yang mengatur paket.</p>
        </div>
      )}
    </section>
  )
}
