import { useCallback, useId, useState } from 'react'
import { api, errText } from './bff'
import type { ArchivedView, LimitInfo, Me, Plan, PlanOptions } from './bff'
import { useData } from './data'
import { ErrorLine, nf } from './ui'
import { Preparing } from './ai-alive'
import { useLoad } from './ui-basic'
import { StaggerUl } from './stagger'
import './plan.css'

// Pengaturan > Paket & pemakaian: the owner asks for a package; the platform team answers. Nothing switches
// by itself, and a downgrade first releases capacity on a screen of its own. Plain Indonesian, no prices.

type Kind = 'bots' | 'groups' | 'members'
const KIND_WORD: Record<Kind, string> = { bots: 'pegawai AI', groups: 'grup', members: 'anggota tim' }
const KIND_LABEL: Record<Kind, string> = { bots: 'Pegawai AI', groups: 'Grup', members: 'Anggota tim' }

type Need = { kind: Kind; used: number; limit: number; release: number }
function shortfall(plan: Plan, usage: PlanOptions['usage']): Need[] {
  const out: Need[] = []
  if (usage.bots > plan.max_bots) out.push({ kind: 'bots', used: usage.bots, limit: plan.max_bots, release: usage.bots - plan.max_bots })
  if (usage.groups > plan.max_groups) out.push({ kind: 'groups', used: usage.groups, limit: plan.max_groups, release: usage.groups - plan.max_groups })
  if (usage.members > plan.max_seats) out.push({ kind: 'members', used: usage.members, limit: plan.max_seats, release: usage.members - plan.max_seats })
  return out
}

// The package cards and the request they create. A downgrade opens the release screen first.
export function PaketChoices({ me }: { me: Me }) {
  const { flash, refreshMe } = useData()
  const fn = useCallback(() => api.planOptions(), [])
  const o = useLoad(fn)
  const [target, setTarget] = useState<Plan | null>(null)
  const [picked, setPicked] = useState<Record<Kind, string[]>>({ bots: [], groups: [], members: [] })
  const [busy, setBusy] = useState('')
  const [problem, setProblem] = useState('')

  if (o.state === 'loading' && !o.data) return <Preparing what="paket" min={200} />
  if (o.state === 'error' && !o.data) return <ErrorLine text={o.error} onRetry={o.retry} />
  const data = o.data
  if (!data) return null
  const d: PlanOptions = data
  const pending = d.pending
  const needs = target ? shortfall(target, d.usage) : []
  const ready = needs.length > 0 && needs.every((n) => picked[n.kind].length === n.release)

  function start(p: Plan) {
    setProblem('')
    const needs = shortfall(p, d.usage)
    if (needs.length === 0) {
      void send(p, { bots: [], groups: [], members: [] })
      return
    }
    setPicked({ bots: [], groups: [], members: [] })
    setTarget(p)
  }

  async function send(p: Plan, release: Record<Kind, string[]>) {
    setBusy(p.id)
    setProblem('')
    try {
      await api.createPlanRequest(p.id, release)
      setTarget(null)
      flash(`Permintaan paket ${p.name} dikirim. Tim Pegawai AI akan mengonfirmasi.`)
      o.retry()
      void refreshMe()
    } catch (e) {
      setProblem(errText(e))
    } finally {
      setBusy('')
    }
  }

  async function cancel(id: string) {
    setBusy(id)
    setProblem('')
    try {
      await api.cancelPlanRequest(id)
      flash('Permintaan paket dibatalkan.')
      o.retry()
    } catch (e) {
      setProblem(errText(e))
    } finally {
      setBusy('')
    }
  }

  function toggle(kind: Kind, id: string, need: number) {
    setPicked((cur) => {
      const list = cur[kind]
      if (list.includes(id)) return { ...cur, [kind]: list.filter((x) => x !== id) }
      if (list.length >= need) return cur // exactly what must be released; no need to guess more
      return { ...cur, [kind]: [...list, id] }
    })
  }

  return (
    <section className="set-sec" aria-labelledby="paket-pilihan">
      <h2 className="set-h" id="paket-pilihan">
        Paket
      </h2>
      <p className="quiet">Paket berlaku untuk seluruh ruang kerja. Tim Pegawai AI mengonfirmasi setiap permintaan.</p>

      {pending && (
        <div className="panel-card plan-request" role="status">
          <div className="plan-request-top">
            <span className="pill warn">{pending.status_label}</span>
            <span className="quiet small">
              {pending.from.name} → {pending.to.name} · diajukan{' '}
              {new Date(pending.created_at ?? '').toLocaleDateString('id-ID', { day: 'numeric', month: 'long', year: 'numeric' })}
            </span>
          </div>
          <p className="plan-request-say">
            Permintaan naik/turun paket Anda sudah diterima. Paket baru dipakai setelah tim Pegawai AI menyetujuinya.
          </p>
          {pending.release.bots.length + pending.release.groups.length + pending.release.members.length > 0 && (
            <p className="quiet small">
              Yang dilepas bila disetujui: {releaseText(pending.release)}.
            </p>
          )}
          <button type="button" className="btn quiet-btn" disabled={!!busy} onClick={() => void cancel(pending.id)}>
            {busy === pending.id ? 'Membatalkan...' : 'Batalkan permintaan'}
          </button>
        </div>
      )}

      {!pending && d.requests[0]?.status === 'rejected' && (
        <p className="note-box" role="status">
          Permintaan paket {d.requests[0].to.name} ditolak tim Pegawai AI
          {d.requests[0].note ? `: ${d.requests[0].note}` : '.'} Anda bisa mengajukan paket lain di bawah.
        </p>
      )}

      {problem && (
        <p className="problem-bar" role="alert">
          {problem}
        </p>
      )}

      {target ? (
        <div className="plan-release" aria-labelledby="plan-release-h">
          <h3 id="plan-release-h">Sesuaikan dulu sebelum pindah</h3>
          <p className="quiet">
            Paket {target.name} lebih kecil dari pemakaian sekarang. Pilih yang dilepas; pilihan ini baru berlaku
            setelah tim Pegawai AI menyetujui permintaan.
          </p>
          {needs.map((n) => (
            <ReleasePick
              key={n.kind}
              need={n}
              planName={target.name}
              options={d.items[n.kind].map((x) => ({ id: x.id, label: x.name, sub: 'role' in x ? x.role : '' }))}
              selected={picked[n.kind]}
              onToggle={(id) => toggle(n.kind, id, n.release)}
              disabled={!!busy}
            />
          ))}
          <div className="plan-release-foot">
            <button type="button" className="btn quiet-btn" disabled={!!busy} onClick={() => setTarget(null)}>
              Batal
            </button>
            <button type="button" className="btn primary" disabled={!ready || !!busy} onClick={() => void send(target, picked)}>
              {busy === target.id ? 'Mengirim...' : 'Ajukan turun paket'}
            </button>
          </div>
        </div>
      ) : (
        <StaggerUl className="plan-grid">
          {d.plans.map((p) => {
            const current = me.plan.id === p.id
            return (
              <li key={p.id} className="plan" data-current={current || undefined}>
                <h3>{p.name}</h3>
                <ul className="plan-limits num">
                  <li>{nf.format(p.max_bots)} pegawai AI</li>
                  <li>{nf.format(p.max_groups)} grup</li>
                  <li>{nf.format(p.max_seats)} kursi anggota tim</li>
                </ul>
                {current ? (
                  <p className="pill ok">Paket Anda</p>
                ) : (
                  <button type="button" className="btn soft" disabled={!!busy || !!pending} onClick={() => start(p)}>
                    {busy === p.id ? 'Mengirim...' : 'Ajukan paket ini'}
                  </button>
                )}
              </li>
            )
          })}
        </StaggerUl>
      )}
    </section>
  )
}

function ReleasePick({
  need,
  planName,
  options,
  selected,
  onToggle,
  disabled,
}: {
  need: Need
  planName: string
  options: { id: string; label: string; sub?: string }[]
  selected: string[]
  onToggle: (id: string) => void
  disabled: boolean
}) {
  const id = useId()
  const word = KIND_WORD[need.kind]
  const left = need.release - selected.length
  return (
    <fieldset className="plan-pick" aria-describedby={id}>
      <legend>
        {KIND_LABEL[need.kind]}
      </legend>
      <p className="quiet small" id={id} aria-live="polite">
        Paket {planName} memuat {nf.format(need.limit)} {word}. Pilih {nf.format(need.release)} dari{' '}
        {nf.format(need.used)} yang dilepas.{' '}
        {left > 0 ? `Masih perlu ${nf.format(left)} pilihan.` : 'Pilihan sudah cukup.'}
      </p>
      {options.length === 0 ? (
        <p className="quiet">Tidak ada {word} yang bisa dilepas.</p>
      ) : (
        <ul className="plan-pick-list">
          {options.map((o) => {
            const on = selected.includes(o.id)
            const full = !on && selected.length >= need.release
            return (
              <li key={o.id}>
                <label className="pick-row" data-on={on || undefined} aria-disabled={disabled || full || undefined}>
                  <input
                    type="checkbox"
                    checked={on}
                    disabled={disabled || full}
                    onChange={() => onToggle(o.id)}
                  />
                  <span className="plan-pick-name">
                    <b>{o.label}</b>
                    {o.sub && <small className="quiet">{o.sub}</small>}
                  </span>
                </label>
              </li>
            )
          })}
        </ul>
      )}
    </fieldset>
  )
}

function releaseText(r: { bots: { name: string }[]; groups: { name: string }[]; members: { name: string }[] }): string {
  const parts = [
    r.bots.length ? `${r.bots.map((x) => x.name).join(', ')} (pegawai AI)` : '',
    r.groups.length ? `${r.groups.map((x) => x.name).join(', ')} (grup)` : '',
    r.members.length ? `${r.members.map((x) => x.name).join(', ')} (anggota tim)` : '',
  ].filter(Boolean)
  return parts.join('; ') || 'tidak ada'
}

// A plain notice when the month's allowance is nearly or fully spent; below 80%, or on a plan without a monthly limit,
// nothing shows. On Beranda it links to the details; an employee cannot open those, so they are told whom to ask.
export function QuotaWarning({ u, on = 'paket' }: { u: LimitInfo & { period_end?: string }; on?: 'paket' | 'beranda' | 'staff' }) {
  if (!u.limit || (u.state !== 'warning' && u.state !== 'exceeded')) return null
  const until = u.period_end ? new Date(u.period_end).toLocaleDateString('id-ID', { day: 'numeric', month: 'long', year: 'numeric' }) : 'bulan depan'
  const next =
    on === 'staff' ? (
      'Beri tahu pemilik usaha bila paket perlu dinaikkan.'
    ) : on === 'beranda' ? (
      <a href="#/pengaturan/paket">Lihat rincian</a>
    ) : (
      'Naikkan paket di bawah ini bila perlu.'
    )
  if (u.state === 'exceeded')
    return (
      <p className="problem-bar plan-quota" role="alert">
        Pemakaian paket bulan ini sudah habis. Pegawai AI bisa bekerja lagi mulai {until}. {next}
      </p>
    )
  return (
    <p className="note-box plan-quota" role="status">
      Pemakaian paket sudah {u.percent ?? 0}%. Kalau habis, pegawai AI berhenti menerima pekerjaan baru sampai {until}. {next}
    </p>
  )
}

// The quiet "Diarsipkan" list: what a downgrade put away, and one way to bring each item back when the package
// has room. Archived items keep their memory, history and settings; they are not deleted.
export function ArchivedPanel({ kinds = ['bots', 'groups', 'members'] }: { kinds?: Kind[] }) {
  const { flash, refreshMe, refreshBots, refreshGroups } = useData()
  const fn = useCallback(() => api.archive(), [])
  const a = useLoad(fn)
  const [busy, setBusy] = useState('')
  const [problem, setProblem] = useState('')
  if (!a.data) return a.state === 'error' ? <ErrorLine text={a.error} onRetry={a.retry} /> : null
  const d: ArchivedView = a.data
  const groups: { kind: Kind; rows: { id: string; name: string; sub: string }[] }[] = []
  if (kinds.includes('bots') && d.bots.length)
    groups.push({ kind: 'bots', rows: d.bots.map((x) => ({ id: x.id, name: x.name, sub: x.role || 'Tidak aktif' })) })
  if (kinds.includes('groups') && d.groups.length)
    groups.push({ kind: 'groups', rows: d.groups.map((x) => ({ id: x.id, name: x.name, sub: 'Grup' })) })
  if (kinds.includes('members') && d.members.length)
    groups.push({ kind: 'members', rows: d.members.map((x) => ({ id: x.id, name: x.name, sub: x.email || 'Tidak aktif' })) })
  if (groups.length === 0) return null

  async function restore(kind: Kind, id: string) {
    setBusy(id)
    setProblem('')
    try {
      await api.reactivateArchived(kind, id)
      flash('Berhasil diaktifkan lagi.')
      a.retry()
      void refreshMe()
      if (kind === 'bots') refreshBots()
      if (kind === 'groups') refreshGroups()
    } catch (e) {
      setProblem(errText(e))
    } finally {
      setBusy('')
    }
  }

  return (
    <section className="set-sec archived" aria-labelledby="arsip-h">
      <h2 className="set-h" id="arsip-h">
        Diarsipkan
      </h2>
      <p className="quiet small">
        Data, riwayat, dan pengaturan tetap tersimpan. Yang diarsipkan tidak dihitung ke paket dan tidak bekerja
        sampai diaktifkan lagi.
      </p>
      {problem && (
        <p className="problem-bar" role="alert">
          {problem}
        </p>
      )}
      {groups.map((g) => (
        <div key={g.kind} className="archived-group">
          <h3>{KIND_LABEL[g.kind]}</h3>
          <ul className="ledger">
            {g.rows.map((x) => (
              <li key={x.id} className="ledger-row archived-row">
                <span className="ledger-main">
                  <b>{x.name}</b>
                  <small className="quiet">{x.sub}</small>
                </span>
                <button
                  type="button"
                  className="btn soft sm"
                  disabled={!!busy || !d.can[g.kind]}
                  title={!d.can[g.kind] ? `Belum ada ruang di paket ${d.plan.name}.` : undefined}
                  onClick={() => void restore(g.kind, x.id)}
                >
                  {busy === x.id ? 'Mengaktifkan...' : 'Aktifkan lagi'}
                </button>
              </li>
            ))}
          </ul>
          {!d.can[g.kind] && (
            <p className="quiet small">
              Belum ada ruang di paket {d.plan.name} ({nf.format(d.limits[g.kind])} {KIND_WORD[g.kind]}). Arsipkan
              atau hapus satu dulu, atau ajukan naik paket.
            </p>
          )}
        </div>
      ))}
    </section>
  )
}

// The Pegawai AI page keeps a quiet list of its own archived employees.
export function ArchivedBots() {
  return <ArchivedPanel kinds={['bots']} />
}
