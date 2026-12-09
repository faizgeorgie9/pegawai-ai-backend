import { useCallback, useEffect, useState } from 'react'
import { api, errText } from './bff'
import type { AuthUser, InvitePreview } from './bff'
import { go } from './router'
import { Icon, LOCK } from './ui'
import { AuthBanner, AuthBrand, AuthHead, AuthShell } from './auth-shell'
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
  const [shake, setShake] = useState(0)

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

  // Every new problem remounts the banner so its single 4 px shake plays again.
  function fail(text: string) {
    setProblem(text)
    setShake((n) => n + 1)
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    if (busy) return
    if (!name.trim()) {
      fail('Isi nama lengkap Anda.')
      return
    }
    if (password.length < 8) {
      fail('Kata sandi minimal 8 karakter.')
      return
    }
    setBusy(true)
    setProblem('')
    try {
      const res = await api.acceptInvite(token, name.trim(), password)
      onJoined(res.user, res.token)
    } catch (err) {
      fail(errText(err))
    }
    setBusy(false)
  }

  const inv = preview?.ok ? preview.invitation : undefined
  return (
    <AuthShell>
      <AuthBrand />

      {state === 'loading' && (
        <AuthHead title="Memuat undangan…" lead="Sebentar, kami membuka tautan undangan Anda." />
      )}

      {state === 'error' && (
        <>
          <AuthHead title="Undangan belum bisa dibuka" lead={loadError} />
          <div className="auth-actions">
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
          <AuthHead
            title="Undangan tidak bisa dipakai"
            lead={preview?.message ?? 'Tautan undangan tidak berlaku. Minta tautan baru ke pemilik usaha.'}
          />
          <button type="button" className="btn primary auth-submit" onClick={() => go('/')}>
            Ke halaman masuk
          </button>
        </>
      )}

      {state === 'ok' && inv && (
        <>
          <AuthHead
            title="Anda diundang bergabung"
            lead={
              <>
                ke <b>{inv.business}</b> sebagai <b>{inv.role_label}</b>.
              </>
            }
          />

          {inv.email_taken ? (
            <>
              <p className="auth-note">
                Email <b>{inv.email}</b> sudah punya akun. Masuk dengan akun itu. Akun tidak bisa digabung otomatis.
              </p>
              <button type="button" className="btn primary auth-submit" onClick={() => go('/')}>
                Masuk dengan akun itu
              </button>
            </>
          ) : (
            <form className="auth-form" onSubmit={submit} noValidate>
              <div className="auth-field">
                <label htmlFor="join-email">Email</label>
                <span className="join-email">
                  <input id="join-email" className="join-locked" value={inv.email} readOnly aria-readonly="true" aria-describedby="join-email-hint" />
                  <Icon d={LOCK} />
                </span>
                <small className="auth-hint" id="join-email-hint">
                  Undangan untuk email ini. Tidak bisa diubah.
                </small>
              </div>
              <div className="auth-field">
                <label htmlFor="join-name">Nama lengkap</label>
                <input
                  id="join-name"
                  value={name}
                  maxLength={60}
                  autoComplete="name"
                  placeholder="Nama Anda"
                  onChange={(e) => setName(e.target.value)}
                />
              </div>
              <div className="auth-field">
                <label htmlFor="join-password">Kata sandi</label>
                <div className="auth-password">
                  <input
                    id="join-password"
                    type={reveal ? 'text' : 'password'}
                    autoComplete="new-password"
                    placeholder="Minimal 8 karakter"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                  />
                  <button
                    type="button"
                    className="auth-eye"
                    aria-label={reveal ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi'}
                    aria-pressed={reveal}
                    onClick={() => setReveal(!reveal)}
                  >
                    {reveal ? 'Sembunyikan' : 'Lihat'}
                  </button>
                </div>
              </div>
              {problem && (
                <AuthBanner kind="error" key={shake}>
                  {problem}
                </AuthBanner>
              )}
              <button type="submit" className="btn primary auth-submit" disabled={busy}>
                {busy ? 'Membuat akun…' : 'Gabung dan masuk'}
              </button>
            </form>
          )}
        </>
      )}
    </AuthShell>
  )
}
