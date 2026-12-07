import { Suspense, lazy, useState } from 'react'
import { api, errText, isSocialAction } from './bff'
import type { PendingAction } from './bff'
import './action-card.css'

// The Instagram/Canva card is only needed once a publish request is on screen. Loading it lazily also keeps
// social-ui, attachments and their two stylesheets out of the first load (they were 20 KB JS + 11 KB CSS there).
const PostApprovalCard = lazy(() => import('./social-ui').then((m) => ({ default: m.PostApprovalCard })))

// The pending card is a preview block plus two buttons; the skeleton reserves the same height so the list
// below it does not jump when the chunk arrives.
const SocialCardSkeleton = () => (
  <div className="approval action-card action-skel" data-s="pending" role="status" aria-busy="true">
    <span className="sr">Memuat kartu unggahan...</span>
    <div className="skel-body" aria-hidden="true">
      <i className="skel-bar w40" />
      <i className="skel-block" />
      <div className="skel-two"><i className="skel-bar w15" /><i className="skel-bar w15" /></div>
    </div>
  </div>
)

// An email card shows what is stored for sending (recipients, subject, full body), never the agent's own description of it.
function emailOf(a: PendingAction) {
  if (a.kind !== 'gmail_send' && a.kind !== 'gmail_send_draft') return null
  const p = a.payload
  const rt = p.reply_to as { from?: string; subject?: string } | undefined
  return {
    to: Array.isArray(p.to) ? p.to.join(', ') : String(p.to ?? ''),
    subject: String(p.subject ?? ''),
    body: String(p.body ?? ''),
    reply: rt ? [rt.subject, rt.from && `dari ${rt.from}`].filter(Boolean).join(' ') : '',
  }
}

// A publish request has its own preview and words; every other action keeps the card below.
export function ActionCard({ action }: { action: PendingAction }) {
  if (isSocialAction(action))
    return (
      <Suspense fallback={<SocialCardSkeleton />}>
        <PostApprovalCard action={action} />
      </Suspense>
    )
  return <GenericActionCard action={action} />
}

function GenericActionCard({ action }: { action: PendingAction }) {
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const [local, setLocal] = useState<PendingAction | null>(null) // the answer to our own click: final, so it stays
  const a = local ?? action

  async function decide(approve: boolean) {
    setBusy(true)
    setProblem('')
    try {
      setLocal(await (approve ? api.approveAction(a.id) : api.rejectAction(a.id)))
    } catch (e) {
      setProblem(errText(e))
    } finally {
      setBusy(false)
    }
  }

  const pending = a.status === 'pending'
  const mail = emailOf(a)
  const ok = a.status === 'done'
  return (
    <div className="approval action-card" data-s={a.status} role="group" aria-label="Persetujuan tindakan pegawai">
      <p className="approval-title">{a.summary}</p>
      {a.payload.preview && <p className="action-preview">{a.payload.preview}</p>}
      {mail && (
        <div className="action-preview mail-preview" aria-label="Isi email yang akan dikirim">
          <div>
            <b>Kepada:</b> {mail.to}
          </div>
          <div>
            <b>Subjek:</b> {mail.subject || '(tanpa subjek)'}
          </div>
          {mail.reply && (
            <div>
              <b>Membalas:</b> {mail.reply}
            </div>
          )}
          <div className="mail-body">{mail.body}</div>
        </div>
      )}
      {a.payload.link && pending && (
        <a className="action-link" href={a.payload.link} target="_blank" rel="noreferrer">
          Lihat berkasnya
        </a>
      )}
      {pending ? (
        <>
          <p className="plan-note">Pegawai tidak melakukan apa-apa sebelum Anda setuju.</p>
          <div className="approval-actions">
            <button className="btn primary" disabled={busy} onClick={() => void decide(true)}>
              Setujui
            </button>
            <button className="btn soft" disabled={busy} onClick={() => void decide(false)}>
              Tolak
            </button>
          </div>
        </>
      ) : (
        <p className={ok ? 'plan-done' : 'action-result'} role="status">
          <b>{ok ? 'Selesai. ' : a.status === 'rejected' ? 'Ditolak. ' : a.status === 'expired' ? 'Kedaluwarsa. ' : 'Gagal. '}</b>
          {a.status === 'rejected' || a.status === 'expired' ? '' : a.result}
        </p>
      )}
      {problem && (
        <p className="plan-problem" role="alert">
          {problem}
        </p>
      )}
    </div>
  )
}
