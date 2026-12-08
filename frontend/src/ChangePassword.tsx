import { useState } from 'react'
import { api, errText } from './bff'
import './pages.css'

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
    <main className="page cp-page" aria-labelledby="cp-h">
      <form className="cp-card" onSubmit={(e) => void submit(e)} noValidate>
        <span className="cp-brand">Pegawai AI</span>
        <h1 id="cp-h">{forced ? 'Buat kata sandi Anda' : 'Ganti kata sandi'}</h1>
        <p className="quiet">
          {forced
            ? 'Anda masuk dengan kata sandi sementara dari pemilik usaha. Buat kata sandi sendiri dulu supaya hanya Anda yang tahu.'
            : 'Pakai kata sandi yang tidak dipakai di akun lain.'}
        </p>
        <label className="field">
          <span>{forced ? 'Kata sandi sementara' : 'Kata sandi saat ini'}</span>
          <input type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} autoFocus />
        </label>
        <label className="field">
          <span>Kata sandi baru</span>
          <input type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} aria-describedby="cp-rule" />
          <small id="cp-rule" className="quiet">
            Minimal 8 karakter.
          </small>
        </label>
        {tooShort && <small className="err" role="alert">Kata sandi baru minimal 8 karakter.</small>}
        <label className="field">
          <span>Ulangi kata sandi baru</span>
          <input type="password" autoComplete="new-password" value={repeat} onChange={(e) => setRepeat(e.target.value)} />
        </label>
        {mismatch && <small className="err" role="alert">Kata sandi yang diulang belum sama.</small>}
        {problem && (
          <p className="problem-bar" role="alert">
            {problem}
          </p>
        )}
        <button type="submit" className="btn primary cp-submit" disabled={!ready || busy}>
          {busy ? 'Menyimpan...' : 'Simpan kata sandi'}
        </button>
        {onLogout && (
          <button type="button" className="btn quiet-btn" onClick={() => void onLogout()}>
            Keluar dari akun ini
          </button>
        )}
      </form>
    </main>
  )
}
