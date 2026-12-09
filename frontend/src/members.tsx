import { useCallback, useRef, useState } from 'react'
import { api, errText } from './bff'
import type { WorkspaceInfo, WorkspaceInvite, WorkspaceMember } from './bff'
import { useData } from './data'
import { ErrorLine, nf } from './ui'
import { Preparing } from './ai-alive'
import { useLoad } from './ui-basic'
import './pages.css'
import './workspace.css'

// Pengaturan > Anggota tim: one business, one list of people. The only way to add somebody is an invite
// link (single use, seven days, that email only). The owner and admins manage people; an employee never
// reaches this screen (the BFF refuses it).

const day = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' }) : '')

function SeatsLine({ info, pending }: { info: WorkspaceInfo; pending: number }) {
  const { max, plan, contact } = info.seats
  const used = info.seats.used + pending
  const full = used >= max
  return (
    <div className="set-sec">
      <h2 className="set-h">Kursi</h2>
      <p className="plan-seats">
        <b className="num">{used}</b> dari <b className="num">{max}</b> kursi terpakai di paket {plan}.
      </p>
      {pending > 0 && (
        <p className="quiet small">Termasuk {nf.format(pending)} undangan yang masih menunggu dijawab.</p>
      )}
      {full && (
        <p className="problem-bar" role="alert">
          Kursi paket {plan} sudah penuh ({used} dari {max}). Butuh lebih?{' '}
          <a href={`mailto:${contact}?subject=${encodeURIComponent(`Tambah kursi paket ${plan}`)}`}>Hubungi tim Pegawai AI</a>
        </p>
      )}
    </div>
  )
}

function StateBadge({ m }: { m: WorkspaceMember }) {
  if (!m.is_active) return <span className="pill plain">Nonaktif</span>
  if (m.must_change_password) return <span className="pill">Belum ganti kata sandi</span>
  return <span className="pill ok">Aktif</span>
}

function MemberRow({ m, me, onToggle, busy }: { m: WorkspaceMember; me: string | null; onToggle: (m: WorkspaceMember) => void; busy: string | null }) {
  const [asking, setAsking] = useState(false)
  const own = m.id === me
  return (
    <li className="member-row" data-off={!m.is_active || undefined}>
      <span className="member-who">
        <b>{m.name}</b>
        <small className="quiet">{m.email}</small>
      </span>
      <span className="member-role">
        <span className={`pill ${m.role_label === 'Pemilik' ? 'ok' : 'plain'}`}>{m.role_label}</span>
        <StateBadge m={m} />
      </span>
      {m.is_owner ? (
        <span className="member-act quiet small">Pemilik usaha</span>
      ) : own ? (
        <span className="member-act quiet small">Akun Anda</span>
      ) : asking ? (
        <span className="confirm-actions" role="alert">
          <button type="button" className="btn danger sm" disabled={busy === m.id} onClick={() => onToggle(m)}>
            {busy === m.id ? 'Menyimpan...' : m.is_active ? 'Nonaktifkan' : 'Aktifkan'}
          </button>
          <button type="button" className="btn quiet-btn sm" onClick={() => setAsking(false)}>
            Batal
          </button>
        </span>
      ) : (
        <button type="button" className="btn soft sm member-act" onClick={() => setAsking(true)}>
          {m.is_active ? 'Nonaktifkan' : 'Aktifkan'}
        </button>
      )}
    </li>
  )
}

function InviteRow({ i, onCancel, busy }: { i: WorkspaceInvite; onCancel: (i: WorkspaceInvite) => void; busy: string | null }) {
  const joined = i.status === 'joined'
  const waiting = i.status === 'waiting'
  return (
    <li className="member-row invite-row">
      <span className="member-who">
        <b>{joined ? i.joined_name || i.email : i.email}</b>
        <small className="quiet">
          {joined
            ? [i.email, i.joined_at ? `bergabung ${day(i.joined_at)}` : ''].filter(Boolean).join(' · ')
            : [i.role_label, i.expires_at ? `berlaku sampai ${day(i.expires_at)}` : ''].filter(Boolean).join(' · ')}
        </small>
      </span>
      <span className="member-role">
        <span className={`pill ${joined ? 'ok' : waiting ? 'warn' : 'plain'}`}>{i.status_label}</span>
      </span>
      <span className="member-act">
        {waiting && (
          <button type="button" className="btn soft sm" disabled={busy === i.id} onClick={() => onCancel(i)}>
            {busy === i.id ? 'Membatalkan...' : 'Batalkan'}
          </button>
        )}
      </span>
    </li>
  )
}

export default function MembersSection({ me }: { me: string | null }) {
  const { flash } = useData()
  const fn = useCallback(() => api.workspace(), [])
  const w = useLoad(fn)
  const invFn = useCallback(() => api.invites(), [])
  const inv = useLoad(invFn)

  // Invite link (primary)
  const [invEmail, setInvEmail] = useState('')
  const [invRole, setInvRole] = useState<'member' | 'admin'>('member')
  const [invBusy, setInvBusy] = useState(false)
  const [invProblem, setInvProblem] = useState('')
  const [listProblem, setListProblem] = useState('')
  const [created, setCreated] = useState<{ email: string; link: string } | null>(null)
  const [copied, setCopied] = useState(false)
  const [cancelBusy, setCancelBusy] = useState<string | null>(null)
  const linkRef = useRef<HTMLInputElement>(null)

  // The member list: which row is saving, and why the last change was refused.
  const [busyRow, setBusyRow] = useState<string | null>(null)
  const [problem, setProblem] = useState('')

  const inviteReady = invEmail.trim().length > 0

  async function sendInvite(e: React.FormEvent) {
    e.preventDefault()
    if (!inviteReady || invBusy) return
    setInvBusy(true)
    setInvProblem('')
    try {
      const r = await api.createInvite({ email: invEmail.trim(), role: invRole })
      const link = `${location.origin}${location.pathname}#/undangan/${encodeURIComponent(r.token)}`
      setCreated({ email: r.invite.email, link })
      setInvEmail('')
      setInvRole('member')
      inv.retry()
      w.retry()
    } catch (err) {
      setInvProblem(errText(err))
    }
    setInvBusy(false)
  }

  async function copyLink() {
    if (!created) return
    try {
      await navigator.clipboard.writeText(created.link)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 2500)
    } catch {
      linkRef.current?.select()
    }
  }

  async function cancelInvite(i: WorkspaceInvite) {
    setCancelBusy(i.id)
    setListProblem('')
    try {
      await api.cancelInvite(i.id)
      inv.retry()
      w.retry()
      flash('Undangan dibatalkan')
    } catch (err) {
      setListProblem(errText(err))
    }
    setCancelBusy(null)
  }

  async function toggle(m: WorkspaceMember) {
    setBusyRow(m.id)
    setProblem('')
    try {
      await api.setMemberActive(m.id, !m.is_active)
      w.retry()
      flash(m.is_active ? `${m.name} tidak bisa masuk lagi` : `${m.name} bisa masuk lagi`)
    } catch (err) {
      setProblem(errText(err))
    }
    setBusyRow(null)
  }

  if (w.state === 'loading' && !w.data) return <Preparing what="anggota tim" min={200} />
  if (w.state === 'error' && !w.data) return <ErrorLine text={w.error} onRetry={w.retry} />
  if (!w.data) return <p className="quiet">Anggota tim belum terbaca.</p>
  const info = w.data
  const people = info.members ?? []
  const invites = inv.data ?? []
  const pending = invites.filter((i) => i.status === 'waiting').length
  const seatsUsed = info.seats.used + pending
  const seatsFull = seatsUsed >= info.seats.max
  const waText = created
    ? `Halo! Anda diundang bergabung ke ${info.workspace.name} di Pegawai AI. Buka tautan ini untuk membuat akun: ${created.link}`
    : ''

  return (
    <div className="set-sec">
      <h2 className="set-h">Anggota tim</h2>
      <p className="quiet">Orang yang boleh memakai akun ini. Karyawan bisa mengobrol dengan pegawai AI, melihat hasil kerja dan pemakaian, serta menangani pelanggan. Mengubah pengaturan tetap hanya untuk Pemilik dan Admin.</p>

      <SeatsLine info={info} pending={pending} />

      <h3 className="set-sub">Undang anggota</h3>
      <p className="quiet small">Kirim tautan undangan. Tautan hanya bisa dipakai sekali, berlaku 7 hari, dan hanya untuk email yang Anda tulis.</p>
      {seatsFull ? (
        <p className="problem-bar" role="alert">
          Kursi paket {info.seats.plan} sudah penuh ({seatsUsed} dari {info.seats.max}). Butuh lebih?{' '}
          <a href={`mailto:${info.seats.contact}?subject=${encodeURIComponent(`Tambah kursi paket ${info.seats.plan}`)}`}>Hubungi tim Pegawai AI</a>
        </p>
      ) : (
        <form className="member-form" aria-label="Undang anggota" onSubmit={(e) => void sendInvite(e)} noValidate>
          <label className="field">
            <span>Email</span>
            <input type="email" value={invEmail} maxLength={120} onChange={(e) => setInvEmail(e.target.value)} placeholder="nama@perusahaan.com" autoComplete="off" />
          </label>
          <label className="field">
            <span>Peran</span>
            <select value={invRole} onChange={(e) => setInvRole(e.target.value === 'admin' ? 'admin' : 'member')}>
              <option value="member">Karyawan — mengobrol, melihat hasil, menangani pelanggan</option>
              <option value="admin">Admin — boleh mengubah semua pengaturan</option>
            </select>
          </label>
          {invProblem && (
            <p className="problem-bar" role="alert">
              {invProblem}
            </p>
          )}
          <div className="member-form-foot">
            <small className="quiet">Undangan yang menunggu ikut dihitung sebagai kursi.</small>
            <button type="submit" className="btn primary" disabled={!inviteReady || invBusy}>
              {invBusy ? 'Membuat tautan...' : 'Buat tautan undangan'}
            </button>
          </div>
        </form>
      )}

      {created && (
        <section className="temp-pass" aria-labelledby="inv-h">
          <h3 id="inv-h">Tautan undangan untuk {created.email}</h3>
          <p>Sampaikan tautan ini ke orang yang Anda undang. Hanya bisa dipakai sekali dan berlaku 7 hari.</p>
          <div className="temp-pass-row">
            <input ref={linkRef} className="code invite-link" readOnly value={created.link} aria-label="Tautan undangan" onFocus={(e) => e.currentTarget.select()} />
            <button type="button" className="btn soft" onClick={() => void copyLink()}>
              {copied ? 'Tersalin' : 'Salin tautan'}
            </button>
            <a className="btn soft" href={`https://wa.me/?text=${encodeURIComponent(waText)}`} target="_blank" rel="noopener noreferrer">
              Kirim lewat WhatsApp
            </a>
            <button type="button" className="btn quiet-btn" onClick={() => setCreated(null)}>
              Sudah
            </button>
          </div>
        </section>
      )}

      <h3 className="set-sub">Undangan</h3>
      {listProblem && (
        <p className="problem-bar" role="alert">
          {listProblem}
        </p>
      )}
      {inv.state === 'loading' && !inv.data && <Preparing what="undangan" size="sm" min={120} />}
      {inv.state === 'error' && !inv.data && <ErrorLine text={inv.error} onRetry={inv.retry} />}
      {inv.data && invites.length === 0 && <p className="empty-box quiet">Belum ada undangan.</p>}
      {invites.length > 0 && (
        <ul className="member-list invite-list">
          {invites.map((i) => (
            <InviteRow key={i.id} i={i} onCancel={(x) => void cancelInvite(x)} busy={cancelBusy} />
          ))}
        </ul>
      )}

      <h3 className="set-sub">Daftar anggota</h3>
      {problem && (
        <p className="problem-bar" role="alert">
          {problem}
        </p>
      )}
      <ul className="member-list">
        {people.map((m) => (
          <MemberRow key={m.id} m={m} me={me} onToggle={(x) => void toggle(x)} busy={busyRow} />
        ))}
      </ul>
    </div>
  )
}
