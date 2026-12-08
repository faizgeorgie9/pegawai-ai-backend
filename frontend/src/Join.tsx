import { useCallback, useEffect, useState } from 'react'
import { api, errText } from './bff'
import type { AuthUser, InvitePreview } from './bff'
import { go } from './router'
import './join.css'

// #/undangan/<token>: the public page an invited colleague opens. It never asks for an email: the address
// comes from the invite and is shown locked, so the account created is exactly the one the owner invited.
// Every dead link (unknown, used, expired, cancelled) ends with one calm sentence and the way back to login.
export default function Join({ token, onJoined }: { token: string; onJoined: (user: AuthUser, token: string) => void }) {
  const [preview, setPreview] = useState<InvitePreview | null>(null)
  const [state, setState] = useState<'loading' | 'ok' | 'error'>('loading')
  const [loadError, setLoadError] = useState('')
  const [name, setName] = useState('')
  const [password, setPassword] = useState('')
  const [reveal, setReveal] = useState(false)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')

  const load = useCallback(() => {
    setState('loading')
    setLoadError('')
    api.invitePreview(token).then(
      (p) => {
        setPreview(p)
        setState('ok')
      },
      (e) => {
        setLoadError(errText(e))
        setState('error')
      },
    )
  }, [token])

  useEffect(load, [load])

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    if (busy) return
    if (!name.trim()) {
      setProblem('Isi nama lengkap Anda.')
      return
    }
    if (password.length < 8) {
      setProblem('Kata sandi minimal 8 karakter.')
      return
    }
    setBusy(true)
    setProblem('')
    try {
      const res = await api.acceptInvite(token, name.trim(), password)
      onJoined(res.user, res.token)
    } catch (err) {
      setProblem(errText(err))
    }
    setBusy(false)
  }

  const inv = preview?.ok ? preview.invitation : undefined
  return (
    <main className="join-page">
      <div className="join-card">
        <div className="join-brand">
          <svg className="mark" viewBox="0 0 32 32" width={26} height={26} aria-hidden="true">
            <path d="M16 3 28 9.500 16 16 4 9.500z" fill="var(--control)" />
            <path d="M4 9.500 16 16v13L4 22.500z" fill="var(--text)" />
            <path d="M28 9.500 16 16v13l12-6.500z" fill="var(--accent)" />
          </svg>
          <span>Pegawai AI</span>
        </div>

        {state === 'loading' && (
          <>
            <h1 className="join-title">Memuat undangan…</h1>
            <p className="join-lead">Sebentar, kami membuka tautan undangan Anda.</p>
          </>
        )}

        {state === 'error' && (
          <>
            <h1 className="join-title">Undangan belum bisa dibuka</h1>
            <p className="join-lead">{loadError}</p>
            <div className="join-actions">
              <button type="button" className="btn primary" onClick={load}>
                Coba lagi
              </button>
              <button type="button" className="btn quiet-btn" onClick={() => go('/')}>
                Ke halaman masuk
              </button>
            </div>
          </>
        )}

        {state === 'ok' && !inv && (
          <>
            <h1 className="join-title">Undangan tidak bisa dipakai</h1>
            <p className="join-lead">{preview?.message ?? 'Tautan undangan tidak berlaku. Minta tautan baru ke pemilik usaha.'}</p>
            <button type="button" className="btn primary join-back" onClick={() => go('/')}>
              Ke halaman masuk
            </button>
          </>
        )}

        {state === 'ok' && inv && (
          <>
            <h1 className="join-title">Anda diundang bergabung</h1>
            <p className="join-lead">
              ke <b>{inv.business}</b> sebagai <b>{inv.role_label}</b>.
            </p>

            {inv.email_taken ? (
              <>
                <p className="join-note">
                  Email <b>{inv.email}</b> sudah punya akun. Masuk dengan akun itu. Akun tidak bisa digabung otomatis.
                </p>
                <button type="button" className="btn primary join-back" onClick={() => go('/')}>
                  Masuk dengan akun itu
                </button>
              </>
            ) : (
              <form className="join-form" onSubmit={submit} noValidate>
                <label className="join-field">
                  <span>Email</span>
                  <input value={inv.email} readOnly aria-readonly="true" />
                </label>
                <label className="join-field">
                  <span>Nama lengkap</span>
                  <input
                    value={name}
                    maxLength={60}
                    autoComplete="name"
                    placeholder="Nama Anda"
                    onChange={(e) => setName(e.target.value)}
                  />
                </label>
                <label className="join-field">
                  <span>Kata sandi</span>
                  <span className="join-password">
                    <input
                      type={reveal ? 'text' : 'password'}
                      autoComplete="new-password"
                      placeholder="Minimal 8 karakter"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                    />
                    <button
                      type="button"
                      className="join-eye"
                      aria-label={reveal ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi'}
                      aria-pressed={reveal}
                      onClick={() => setReveal(!reveal)}
                    >
                      {reveal ? 'Sembunyikan' : 'Lihat'}
                    </button>
                  </span>
                  <small className="join-hint">Minimal 8 karakter.</small>
                </label>
                {problem && (
                  <p className="join-problem" role="alert">
                    {problem}
                  </p>
                )}
                <button type="submit" className="btn primary join-submit" disabled={busy}>
                  {busy ? 'Membuat akun…' : 'Gabung dan masuk'}
                </button>
              </form>
            )}
          </>
        )}
      </div>
    </main>
  )
}
