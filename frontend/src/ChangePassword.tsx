import { useState } from 'react'
import { api, errText } from './bff'
import { AuthBanner, AuthBrand, AuthHead, AuthShell } from './auth-shell'

// The forced first step of a new member: the owner hands over a temporary password, and the app asks for a
// real one before anything else opens. Also reachable from Pengaturan > Keamanan for everyone else.
export default function ChangePassword({
  forced,
  onDone,
  onLogout,
}: {
  forced: boolean
  onDone: () => void | Promise<void>
  onLogout?: () => void | Promise<void>
}) {
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [repeat, setRepeat] = useState('')
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const tooShort = next.length > 0 && next.length < 8
  const mismatch = repeat.length > 0 && repeat !== next
  const ready = current.length > 0 && next.length >= 8 && next === repeat

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    if (!ready || busy) return
    setBusy(true)
    setProblem('')
    try {
      await api.auth.changePassword(current, next)
      await onDone()
    } catch (err) {
      setProblem(errText(err))
      setBusy(false)
    }
  }

  return (
    <AuthShell>
      <style>{`
        .cp-err { font-size: 12px; line-height: 1.4; color: var(--bad-ink); }
      `}</style>

      <AuthBrand />
      <AuthHead
        title={forced ? 'Buat kata sandi Anda' : 'Ganti kata sandi'}
        lead={
          forced
            ? 'Anda masuk dengan kata sandi sementara dari pemilik usaha. Buat kata sandi sendiri dulu supaya hanya Anda yang tahu.'
            : 'Pakai kata sandi yang tidak dipakai di akun lain.'
        }
      />

      <form className="auth-form" onSubmit={(e) => void submit(e)} noValidate>
        <div className="auth-field">
          <label htmlFor="cp-current">{forced ? 'Kata sandi sementara' : 'Kata sandi saat ini'}</label>
          <input
            id="cp-current"
            type="password"
            autoComplete="current-password"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            autoFocus
          />
        </div>
        <div className="auth-field">
          <label htmlFor="cp-next">Kata sandi baru</label>
          <input
            id="cp-next"
            type="password"
            autoComplete="new-password"
            value={next}
            onChange={(e) => setNext(e.target.value)}
            aria-describedby="cp-rule"
          />
          <small id="cp-rule" className="auth-hint">
            Minimal 8 karakter.
          </small>
        </div>
        {tooShort && (
          <small className="cp-err" role="alert">
            Kata sandi baru minimal 8 karakter.
          </small>
        )}
        <div className="auth-field">
          <label htmlFor="cp-repeat">Ulangi kata sandi baru</label>
          <input
            id="cp-repeat"
            type="password"
            autoComplete="new-password"
            value={repeat}
            onChange={(e) => setRepeat(e.target.value)}
          />
        </div>
        {mismatch && (
          <small className="cp-err" role="alert">
            Kata sandi yang diulang belum sama.
          </small>
        )}
        {problem && (
          <AuthBanner kind="error" key={problem}>
            {problem}
          </AuthBanner>
        )}
        <button type="submit" className="btn primary auth-submit" disabled={!ready || busy}>
          {busy ? 'Menyimpan...' : 'Simpan kata sandi'}
        </button>
        {onLogout && (
          <button type="button" className="btn quiet-btn auth-quiet" onClick={() => void onLogout()}>
            Keluar dari akun ini
          </button>
        )}
      </form>
    </AuthShell>
  )
}
