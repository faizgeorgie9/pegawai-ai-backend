import { Suspense, lazy } from 'react'
import type { ReactNode } from 'react'
import './auth.css'

// The two-column auth shell shared by Masuk/Daftar, Undangan and Ganti kata sandi. The sample
// conversation is its own chunk: the login route paints the form without waiting for it.
const AuthPreview = lazy(() => import('./auth-preview'))

export function AuthBrand() {
  return (
    <div className="auth-brand">
      <svg className="mark" viewBox="0 0 32 32" width={28} height={28} aria-hidden="true">
        <path d="M16 3 28 9.500 16 16 4 9.500z" fill="var(--control)" />
        <path d="M4 9.500 16 16v13L4 22.500z" fill="var(--text)" />
        <path d="M28 9.500 16 16v13l12-6.500z" fill="var(--accent)" />
      </svg>
      <h1>Pegawai AI</h1>
    </div>
  )
}

export function AuthHead({ title, lead }: { title: string; lead: ReactNode }) {
  return (
    <div className="auth-head">
      <h2 className="auth-title">{title}</h2>
      <p className="auth-lead">{lead}</p>
    </div>
  )
}

/** One banner. Give it a new `key` when a second problem arrives, so the 4 px shake plays again. */
export function AuthBanner({ kind, children }: { kind: 'error' | 'notice'; children: ReactNode }) {
  return (
    <p className={`auth-banner ${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      <span className="auth-banner-icon" aria-hidden="true">
        !
      </span>
      <span>{children}</span>
    </p>
  )
}

export function AuthShell({ children }: { children: ReactNode }) {
  return (
    <main className="auth-page">
      <div className="auth-shell">
        <div className="auth-pane">{children}</div>
        <aside className="auth-preview" aria-label="Contoh percakapan dengan Rian">
          <Suspense fallback={<div className="auth-preview-wait" aria-hidden="true" />}>
            <AuthPreview />
          </Suspense>
        </aside>
      </div>
    </main>
  )
}
