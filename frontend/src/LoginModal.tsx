import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { ApiError, api, errText } from './bff'
import type { AuthUser, Plan } from './bff'
import { useTabIndicator } from './motion'
import { AuthBanner, AuthBrand, AuthHead, AuthShell } from './auth-shell'

const SignupPlans = lazy(() => import('./SignupPlans'))

interface LoginModalProps {
  onSuccess: (user: AuthUser, token: string) => void
  /** A calm explanation shown above the form, e.g. an expired session. */
  notice?: string
}

type Mode = 'login' | 'register'
type FieldName = 'name' | 'company' | 'email' | 'password'

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export function LoginModal({ onSuccess, notice }: LoginModalProps) {
  const [mode, setMode] = useState<Mode>('login')
  const [name, setName] = useState('')
  const [company, setCompany] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [reveal, setReveal] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  // Which field the current problem belongs to: it gets aria-invalid, a red border and the message under it.
  const [bad, setBad] = useState<FieldName | ''>('')
  // A counter, not the text: every new problem remounts the banner so its one shake plays again.
  const [shake, setShake] = useState(0)
  const nameRef = useRef<HTMLInputElement>(null)
  const companyRef = useRef<HTMLInputElement>(null)
  const emailRef = useRef<HTMLInputElement>(null)
  const passwordRef = useRef<HTMLInputElement>(null)
  const [plans, setPlans] = useState<Plan[]>([])
  const [plansState, setPlansState] = useState<'idle' | 'loading' | 'ok' | 'error'>('idle')
  const [plan, setPlan] = useState('')
  const { track, ind } = useTabIndicator(mode === 'login' ? 0 : 1)

  function loadPlans() {
    setPlansState('loading')
    api.plans().then(
      (p) => {
        setPlans(p)
        setPlan((cur) => (p.some((x) => x.id === cur) ? cur : (p[0]?.id ?? '')))
        setPlansState('ok')
      },
      () => setPlansState('error'),
    )
  }

  // The plan cards only exist for signup; the catalog is public, so they load before anyone signs in.
  useEffect(() => {
    if (mode === 'register' && plansState === 'idle') loadPlans()
  }, [mode, plansState])

  function problem(text: string, field: FieldName | '' = '') {
    setError(text)
    setBad(field)
    setShake((n) => n + 1)
    const el = field === 'name' ? nameRef.current : field === 'company' ? companyRef.current : field === 'email' ? emailRef.current : passwordRef.current
    el?.focus()
  }

  function switchMode(next: Mode) {
    setMode(next)
    setPassword('')
    setReveal(false)
    setError('')
    setBad('')
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    if (loading) return
    const mail = email.trim()
    if (mode === 'register' && !name.trim()) {
      problem('Isi nama lengkap Anda.', 'name')
      return
    }
    if (mode === 'register' && !company.trim()) {
      problem('Isi nama usaha Anda.', 'company')
      return
    }
    if (!mail) {
      problem('Isi email Anda.', 'email')
      return
    }
    if (!EMAIL_RE.test(mail)) {
      problem('Format email belum benar. Contoh: nama@perusahaan.com.', 'email')
      return
    }
    if (!password) {
      problem('Isi kata sandi Anda.', 'password')
      return
    }
    if (mode === 'register' && password.length < 8) {
      problem('Kata sandi minimal 8 karakter.', 'password')
      return
    }
    if (mode === 'register' && !plan) {
      problem('Pilih paket Starter, Pro, atau Bisnis.')
      return
    }
    setLoading(true)
    setError('')
    try {
      const res =
        mode === 'login'
          ? await api.auth.login(mail, password)
          : await api.auth.register(name.trim(), mail, password, company.trim(), plan)
      onSuccess(res.user, res.token)
    } catch (err) {
      problem(err instanceof ApiError && err.status === 401 ? 'Email atau kata sandi salah.' : errText(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthShell>
      <AuthBrand />

      <div className="auth-tabs tab-track" role="group" aria-label="Pilih masuk atau daftar" ref={track}>
        <span className="tab-ind" ref={ind} aria-hidden="true" />
        <button type="button" className="auth-tab" aria-pressed={mode === 'login'} onClick={() => switchMode('login')}>
          Masuk
        </button>
        <button type="button" className="auth-tab" aria-pressed={mode === 'register'} onClick={() => switchMode('register')}>
          Daftar
        </button>
      </div>

      <AuthHead
        title={mode === 'login' ? 'Selamat datang kembali' : 'Buat akun pemilik usaha'}
        lead={
          mode === 'login'
            ? 'Masuk untuk melanjutkan pekerjaan tim Anda.'
            : 'Satu akun untuk mengatur semua pegawai AI Anda.'
        }
      />

      {notice && !error && <AuthBanner kind="notice">{notice}</AuthBanner>}
      {error && (
        <AuthBanner kind="error" key={shake}>
          {error}
        </AuthBanner>
      )}

      <form className="auth-form" onSubmit={submit} noValidate>
        {mode === 'register' && (
          <>
            <div className="auth-field">
              <label htmlFor="login-name">Nama lengkap</label>
              <input
                id="login-name"
                ref={nameRef}
                type="text"
                autoComplete="name"
                placeholder="Nama Anda"
                value={name}
                aria-invalid={bad === 'name' || undefined}
                aria-describedby={bad === 'name' ? 'login-name-err' : undefined}
                onChange={(e) => {
                  setName(e.target.value)
                  if (bad === 'name') setBad('')
                }}
              />
              {bad === 'name' && (
                <small className="auth-err" id="login-name-err">
                  {error}
                </small>
              )}
            </div>
            <div className="auth-field">
              <label htmlFor="login-company">Nama usaha</label>
              <input
                id="login-company"
                ref={companyRef}
                type="text"
                autoComplete="organization"
                placeholder="Nama usaha Anda"
                value={company}
                aria-invalid={bad === 'company' || undefined}
                aria-describedby={bad === 'company' ? 'login-company-err' : undefined}
                onChange={(e) => {
                  setCompany(e.target.value)
                  if (bad === 'company') setBad('')
                }}
              />
              {bad === 'company' && (
                <small className="auth-err" id="login-company-err">
                  {error}
                </small>
              )}
            </div>
          </>
        )}

        <div className="auth-field">
          <label htmlFor="login-email">Email</label>
          <input
            id="login-email"
            ref={emailRef}
            type="email"
            inputMode="email"
            autoComplete="email"
            placeholder="nama@perusahaan.com"
            value={email}
            aria-invalid={bad === 'email' || undefined}
            aria-describedby={bad === 'email' ? 'login-email-err' : undefined}
            onChange={(e) => {
              setEmail(e.target.value)
              if (bad === 'email') setBad('')
            }}
          />
          {bad === 'email' && (
            <small className="auth-err" id="login-email-err">
              {error}
            </small>
          )}
        </div>

        <div className="auth-field">
          <label htmlFor="login-password">Kata sandi</label>
          <div className="auth-password">
            <input
              id="login-password"
              ref={passwordRef}
              type={reveal ? 'text' : 'password'}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              placeholder={mode === 'register' ? 'Minimal 8 karakter' : 'Kata sandi Anda'}
              value={password}
              aria-invalid={bad === 'password' || undefined}
              aria-describedby={bad === 'password' ? 'login-password-err' : undefined}
              onChange={(e) => {
                setPassword(e.target.value)
                if (bad === 'password') setBad('')
              }}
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
          {bad === 'password' && (
            <small className="auth-err" id="login-password-err">
              {error}
            </small>
          )}
        </div>

        {mode === 'register' && (
          <fieldset className="auth-plans">
            <legend>Pilih paket</legend>
            {plansState === 'loading' && <small className="auth-hint">Memuat paket…</small>}
            {plansState === 'error' && (
              <AuthBanner kind="error">
                Paket belum bisa dimuat.{' '}
                <button type="button" className="btn link" onClick={loadPlans}>
                  Coba lagi
                </button>
              </AuthBanner>
            )}
            {plansState === 'ok' && (
              <Suspense fallback={<small className="auth-hint">Memuat pilihan paket…</small>}>
                <SignupPlans plans={plans} plan={plan} onPick={setPlan} />
              </Suspense>
            )}
          </fieldset>
        )}

        <button type="submit" className="btn primary auth-submit login-submit" disabled={loading || (mode === 'register' && plansState !== 'ok')}>
          {loading && <span className="auth-spinner" aria-hidden="true" />}
          {loading ? 'Memeriksa…' : mode === 'login' ? 'Masuk' : 'Daftar dan masuk'}
        </button>
      </form>

      {mode === 'login' ? (
        <>
          <p className="auth-note">
            <b>Setelah masuk</b>
            <br />
            Pilih pegawai AI, atur pekerjaannya, lalu lihat hasilnya di Beranda.
          </p>
          <p className="auth-foot">Lupa kata sandi? Hubungi admin tim Anda.</p>
        </>
      ) : (
        <>
          <p className="auth-note">Karyawan? Tidak perlu daftar. Minta pemilik usaha mengirim tautan undangan.</p>
          <p className="auth-foot">Akun baru langsung aktif setelah didaftarkan.</p>
        </>
      )}
    </AuthShell>
  )
}
