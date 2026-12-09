import { useCallback, useState } from 'react'
import { api, errText } from './bff'
import type { PlanRequest } from './bff'
import { useData } from './data'
import { ErrorLine } from './ui'
import { Preparing } from './ai-alive'
import { PageHead, useLoad } from './ui-basic'
import './pages.css'
import './plan.css'

// Alat admin > Permintaan paket: the platform team's queue. One business asked to move; approving applies the
// plan and the release it carries (AI employees/groups archived, members deactivated). Everyone else is refused
// by the BFF; this page is never listed for them.
const stamp = (iso: string | null) =>
  iso ? new Date(iso).toLocaleDateString('id-ID', { day: 'numeric', month: 'long', year: 'numeric' }) : ''

export default function PermintaanPaket() {
  const fn = useCallback(() => api.platformPlanRequests(), [])
  const list = useLoad(fn)
  if (list.state === 'loading' && !list.data) return <Preparing what="permintaan paket" min={240} />
  if (list.state === 'error' && !list.data) return <ErrorLine text={list.error} onRetry={list.retry} />
  const d = list.data
  return (
    <section className="page alat-page">
      <PageHead
        title="Permintaan paket"
        sub="Pemilik usaha mengajukan paket di Pengaturan > Paket. Menyetujui langsung memakai paket baru itu."
      />
      {!d || d.requests.length === 0 ? (
        <p className="quiet">Belum ada permintaan paket.</p>
      ) : (
        <ul className="req-list">
          {d.requests.map((r) => (
            <li key={r.id}>
              <RequestCard request={r} onDone={() => list.retry()} />
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function RequestCard({ request: r, onDone }: { request: PlanRequest; onDone: () => void }) {
  const { flash, refreshMe } = useData()
  const [note, setNote] = useState('')
  const [ask, setAsk] = useState<'approve' | 'reject' | null>(null)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const released = r.release.bots.length + r.release.groups.length + r.release.members.length
  const pending = r.status === 'pending'

  async function decide(approve: boolean) {
    setBusy(true)
    setProblem('')
    try {
      await api.decidePlanRequest(r.id, approve, note.trim())
      flash(approve ? `Paket ${r.to.name} disetujui untuk ${r.business}.` : `Permintaan ${r.business} ditolak.`)
      setAsk(null)
      onDone()
      void refreshMe()
    } catch (e) {
      setProblem(errText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <article className="panel-card req-card" data-status={r.status}>
      <div className="req-top">
        <h2>{r.business}</h2>
        <span className={`pill ${pending ? 'warn' : r.status === 'approved' ? 'ok' : r.status === 'rejected' ? 'bad' : 'plain'}`}>
          {r.status_label}
        </span>
      </div>
      <p className="req-line">
        <b>{r.from.name}</b> → <b>{r.to.name}</b>
        <span className="quiet"> · diajukan {stamp(r.created_at)}</span>
      </p>
      {released > 0 && (
        <p className="quiet small">
          Melepas: {describeRelease(r)}.
        </p>
      )}
      {!pending && r.note && <p className="note-box">Catatan: {r.note}</p>}
      {problem && (
        <p className="problem-bar" role="alert">
          {problem}
        </p>
      )}
      {pending && (
        <div className="req-actions">
          <label className="req-note">
            <span className="quiet small">Catatan untuk pemilik usaha (opsional)</span>
            <input
              type="text"
              value={note}
              maxLength={500}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Contoh: pembayaran sudah diterima."
              disabled={busy}
            />
          </label>
          {ask ? (
            <div className="req-confirm" role="group" aria-label="Konfirmasi jawaban">
              <p>
                {ask === 'approve'
                  ? `Setujui paket ${r.to.name} untuk ${r.business}?${released ? ' Yang dipilih pemilik akan diarsipkan atau dinonaktifkan.' : ''}`
                  : `Tolak permintaan ${r.business}? Paket ${r.from.name} tetap dipakai.`}
              </p>
              <div className="req-buttons">
                <button type="button" className="btn quiet-btn" disabled={busy} onClick={() => setAsk(null)}>
                  Batal
                </button>
                <button type="button" className="btn primary" disabled={busy} onClick={() => void decide(ask === 'approve')}>
                  {busy ? 'Menyimpan...' : ask === 'approve' ? 'Ya, setujui' : 'Ya, tolak'}
                </button>
              </div>
            </div>
          ) : (
            <div className="req-buttons">
              <button type="button" className="btn soft" disabled={busy} onClick={() => setAsk('reject')}>
                Tolak
              </button>
              <button type="button" className="btn primary" disabled={busy} onClick={() => setAsk('approve')}>
                Setujui
              </button>
            </div>
          )}
        </div>
      )}
    </article>
  )
}

function describeRelease(r: PlanRequest): string {
  const parts = [
    r.release.bots.length ? `${r.release.bots.length} pegawai AI (${r.release.bots.map((x) => x.name).join(', ')})` : '',
    r.release.groups.length ? `${r.release.groups.length} grup (${r.release.groups.map((x) => x.name).join(', ')})` : '',
    r.release.members.length ? `${r.release.members.length} anggota tim (${r.release.members.map((x) => x.name).join(', ')})` : '',
  ]
  return parts.filter(Boolean).join('; ')
}
