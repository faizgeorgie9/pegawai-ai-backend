import { Component, Suspense, lazy, useEffect, useRef, useState } from 'react'
import type { ComponentType, ReactNode } from 'react'
import { resetActions, seedActions, useActions } from './actions'
import { roleName, setAuthRole, useAdminMode, useIsAdmin } from './adminMode'
import { ApiError, api, canWhatsApp, errText, onSessionEnd } from './bff'
import type { AuthUser, BootstrapPayload } from './bff'
import { DataProvider, seedWorkspaceReads, useData, warmAplikasiReads, warmBerandaReads, warmSessionReads } from './data'
import { resetFeatures, seedFeatures, useFeatures, warmFeatures } from './features'
import { seedHandover, useHandoverQueue } from './handover'
import { botPath, canonicalPath, go, groupPath, parse, useRoute } from './router'
import type { Route } from './router'
import { clearReads, onLinkIntent } from './session-cache'
import { AiGlyph, Preparing } from './ai-alive'
import './shell.css'
import { BotAvatar, CLOSE, ErrorLine, I, Icon, MENU, elapsed } from './ui'

// Pages load when first opened. The shell and the small shared pieces stay in the first chunk, so
// Beranda paints without paying for chat, the board, the admin screens or the sign-in form.
// Named exports are wrapped here instead of adding a default export to every page. The module may
// export hooks beside its components, so only the picked key is narrowed to a component.
const lazyNamed = <T, K extends keyof T>(load: () => Promise<T>, key: K) =>
  lazy(() => load().then((m) => ({ default: m[key] as unknown as ComponentType<any> })))

const LoginModal = lazy(() => import('./LoginModal').then((m) => ({ default: m.LoginModal })))
const ChangePassword = lazy(() => import('./ChangePassword'))
const Marketing = lazy(() => import('./Marketing'))
const Obrolan = lazy(() => import('./Obrolan'))
const AlatAdmin = lazy(() => import('./AlatAdmin'))
const PaketQueue = lazy(() => import('./PermintaanPaket'))
const Dashboard = lazy(() => import('./Dashboard'))
const Uji = lazy(() => import('./Uji'))
const CS = lazy(() => import('./CS'))
const Activity = lazy(() => import('./Activity'))
const Kanban = lazy(() => import('./Kanban'))
const Settings = lazy(() => import('./Settings'))
const Pengetahuan = lazy(() => import('./Pengetahuan'))
const Kemampuan = lazyNamed(() => import('./Platform'), 'Kemampuan')
const AppsPage = lazyNamed(() => import('./connections'), 'AppsPage')
const AgentList = lazyNamed(() => import('./Agents'), 'AgentList')
const AgentNew = lazyNamed(() => import('./Agents'), 'AgentNew')
const AgentDetail = lazyNamed(() => import('./Agents'), 'AgentDetail')
const AgentEdit = lazyNamed(() => import('./Agents'), 'AgentEdit')
const Dialogs = lazyNamed(() => import('./Dialogs'), 'Dialogs')
const Output = lazy(() => import('./Output'))
const Pelanggan = lazy(() => import('./Pelanggan'))
const Mulai = lazy(() => import('./Mulai'))
const Join = lazy(() => import('./Join'))

// A page chunk that fails to arrive (an old tab after a deploy) shows one honest line instead of a
// blank screen. `main.tsx` already reloads once for a preload error; this covers the rest.
class RouteBoundary extends Component<{ children: ReactNode; resetKey?: string }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  // A new screen clears an earlier failure without remounting the next screen (chat keeps its state).
  componentDidUpdate(prev: { resetKey?: string }) {
    if (this.state.failed && prev.resetKey !== this.props.resetKey) this.setState({ failed: false })
  }
  render() {
    if (!this.state.failed) return this.props.children
    return (
      <section className="page">
        <ErrorLine text="Halaman ini gagal dimuat. Biasanya karena aplikasi baru saja diperbarui." onRetry={() => location.reload()} />
      </section>
    )
  }
}

const pageFallback = (
  <section className="page">
    <Preparing what="halaman" min={320} />
  </section>
)

// The sign-in screen is its own chunk: logged-in users never pay for the auth CSS or form code. Its
// fallback paints the same cream ground, so a cold login shows no unstyled frame.
const authFallback = (
  <main
    role="status"
    aria-live="polite"
    style={{
      minHeight: '100svh',
      display: 'grid',
      placeItems: 'center',
      padding: 24,
      background: 'var(--ground)',
      color: 'var(--muted)',
    }}
  >
    Memuat…
  </main>
)

// A gated screen opened by an old link or a typed address while the backend does not serve it yet. It is not an
// error: just a plain statement and the way back home.
function FeatureOff() {
  return (
    <section className="page">
      <div className="empty" style={{ margin: '12vh auto 0' }}>
        <h1>Fitur ini belum tersedia.</h1>
        <p>Fitur ini belum bisa dipakai di ruang kerja Anda.</p>
        <a className="btn soft" href="#/">
          Kembali ke Beranda
        </a>
      </div>
    </section>
  )
}

const TOKEN_KEY = 'pegawai_ai_token'
const SESSION_ENDED = 'Sesi Anda berakhir, silakan masuk lagi.'
// Routes behind the Admin sidebar group. A member is sent back to Beranda instead of seeing them.
const ADMIN_ROUTES: Record<string, true> = {
  marketing: true,
  pengetahuan: true,
  aplikasi: true,
  'alat-admin': true,
  cs: true,
  agen: true,
  'agen-baru': true,
  'agen-detail': true,
  'agen-ubah': true,
  tools: true,
  'computer-use': true,
  uji: true,
  aktivitas: true,
  mulai: true,
}

// Alat admin and every screen it leads to belong to the Pegawai AI team (config.PLATFORM_ADMIN_EMAILS), not to
// the business that hired the employees. An owner who types the address lands on Beranda like an employee does.
const PLATFORM_ROUTES: Record<string, true> = {
  'alat-admin': true,
  cs: true,
  uji: true,
  aktivitas: true,
  tools: true,
  'computer-use': true,
}

const storedToken = () => {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

// Beranda is the default screen and its chunk carries the page stylesheets it needs. Starting that chunk
// while the stored session is validated lets the first frame paint as soon as the data is in, instead of
// paying for one more round trip after it. The page's own reads (task board, knowledge items, connections)
// start in the same moment, beside /auth/me, so the guide and both panels fill in parallel with validation
// rather than one round trip behind it. Only on the home route and only with a token, so Login and a direct
// link to another screen fetch nothing extra. A 401 clears the session and these reads with it.
const MOCK_BOOT = import.meta.env.VITE_MOCK_API === '1'
let bootPromise: Promise<BootstrapPayload> | null = null

function seedBootstrap(b: BootstrapPayload) {
  if (b.features) seedFeatures(b.features)
  seedWorkspaceReads(b)
  if (b.actions) seedActions(b.actions)
  if (b.handover) seedHandover(b.handover)
}

const bootBeranda = !!storedToken() && parse(location.hash).name === 'home'
if (bootBeranda) {
  void import('./Dashboard')
  warmBerandaReads()
}
// The gated-entry check and core workspace reads run in a single /bootstrap request beside token validation.
if (storedToken()) {
  if (MOCK_BOOT) {
    warmFeatures()
    warmSessionReads()
  } else {
    bootPromise = api.bootstrap()
  }
}
// A visitor with no session lands on Masuk/Daftar. Start that chunk in the first frame so the form paints
// straight away; signed-in users never request the form code or the auth stylesheet.
if (!storedToken()) void import('./LoginModal')

// Everything this browser kept about the signed-in account goes on logout, so the next account starts clean.
function clearSession() {
  try {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem('pegawai_ai_user') // cached profile from older builds; only the token is trusted now
    localStorage.removeItem('pa.lastBot')
    localStorage.removeItem('pa.lastGroup')
  } catch {
    /* private mode: nothing persisted */
  }
  bootPromise = null
  setAuthRole(null)
  clearReads() // a session that ended drops what it read, so nothing is served to the next account
  resetFeatures() // the next account starts with its own menu, never the previous one's
  resetActions()
}

// The app is only mounted after the stored session is validated, so no data or event stream is fetched before login.
export default function App() {
  return <AuthGate />
}

function AuthGate() {
  const route = useRoute()
  const [user, setUser] = useState<AuthUser | null>(null)
  const [booting, setBooting] = useState(() => !!storedToken())
  const [notice, setNotice] = useState('')

  useEffect(
    () =>
      onSessionEnd(() => {
        clearSession()
        setUser(null)
        setBooting(false)
        setNotice(SESSION_ENDED)
        go('/', true)
      }),
    [],
  )

  useEffect(() => {
    if (!storedToken()) return
    let cancelled = false
    const onOk = (userNext: AuthUser) => {
      if (cancelled) return
      setAuthRole(userNext.role)
      setUser(userNext)
      setBooting(false)
    }
    const onErr = (e: unknown) => {
      if (cancelled) return
      setBooting(false)
      // A network or server problem says nothing about the session: keep the token and show what happened.
      if (!(e instanceof ApiError) || e.status === 0 || e.status >= 500) {
        setNotice(errText(e))
        return
      }
      clearSession()
      setNotice(SESSION_ENDED)
    }
    if (MOCK_BOOT) {
      api.auth.me().then((res) => onOk(res.user), onErr)
    } else {
      const p = bootPromise ?? api.bootstrap()
      bootPromise = null
      p.then(
        (res) => {
          if (cancelled) return
          if (!res.must_change_password && !res.user.must_change_password) seedBootstrap(res)
          onOk(res.user)
        },
        (e) => {
          if (cancelled) return
          // Only a rejected session (401/403) ends the boot here. A missing endpoint (older BFF) or a failure in
          // any one of the combined reads must not block entry: fall back to the separate reads, where
          // /auth/me alone decides the session as before.
          if (!(e instanceof ApiError && (e.status === 401 || e.status === 403))) {
            warmFeatures()
            warmSessionReads()
            api.auth.me().then((res) => onOk(res.user), onErr)
            return
          }
          onErr(e)
        },
      )
    }
    return () => {
      cancelled = true
    }
  }, [])

  function signIn(next: AuthUser, token: string) {
    try {
      localStorage.setItem(TOKEN_KEY, token)
      localStorage.removeItem('pa.lastBot')
      localStorage.removeItem('pa.lastGroup')
    } catch {
      /* private mode: the session lasts until reload */
    }
    setAuthRole(next.role)
    setNotice('')
    const enter = () => {
      go('/', true)
      setUser(next)
      setBooting(false)
    }
    if (MOCK_BOOT || next.must_change_password) return enter()
    // Wait for the one combined read: entering first would start the separate reads as well, and a late answer could be
    // stored for whoever is signed in by then. If it fails, the workspace reads its data the separate way.
    setBooting(true)
    void api
      .bootstrap()
      .then((res) => {
        if (!res.must_change_password && !res.user.must_change_password) seedBootstrap(res)
      })
      .catch(() => undefined)
      .then(enter)
  }

  async function signOut() {
    try {
      await api.auth.logout()
    } catch {
      /* the server ack is best-effort: the local session is cleared anyway */
    }
    clearSession()
    setNotice('')
    go('/', true)
    setUser(null)
  }

  // An invite link is public: it opens before (or instead of) the login screen, and joining signs the new
  // account in through the same `signIn` the login form uses.
  if (route.name === 'undangan') {
    return (
      <Suspense
        fallback={
          <main
            role="status"
            aria-live="polite"
            style={{
              minHeight: '100svh',
              display: 'grid',
              placeItems: 'center',
              padding: 24,
              background: 'var(--ground)',
              color: 'var(--muted)',
            }}
          >
            Memuat undangan…
          </main>
        }
      >
        <Join token={route.token} onJoined={signIn} />
      </Suspense>
    )
  }
  if (booting) {
    return (
      <main
        role="status"
        aria-live="polite"
        style={{
          minHeight: '100svh',
          display: 'grid',
          placeItems: 'center',
          padding: 24,
          background: 'var(--ground)',
          color: 'var(--muted)',
          textAlign: 'center',
        }}
      >
        <div>
          <Mark />
          <p style={{ marginTop: 12, fontSize: 14 }}>Menyiapkan ruang kerja Anda…</p>
        </div>
      </main>
    )
  }
  if (!user)
    return (
      <Suspense fallback={authFallback}>
        <LoginModal notice={notice} onSuccess={signIn} />
      </Suspense>
    )
  // A member created from Pengaturan starts with a temporary password: nothing else opens until it is replaced.
  if (user.must_change_password) {
    return (
      <Suspense fallback={pageFallback}>
        <ChangePassword
          forced
          onLogout={signOut}
          onDone={async () => {
            const res = await api.auth.me()
            setAuthRole(res.user.role)
            setUser({ ...res.user, must_change_password: false })
          }}
        />
      </Suspense>
    )
  }
  return (
    <DataProvider key={user.id}>
      <Shell authUser={user} onLogout={signOut} />
    </DataProvider>
  )
}

// Colorbox as a box: three flat faces (top, ink, the one blue).
function Mark() {
  return (
    <svg className="mark" viewBox="0 0 32 32" width="26" height="26" aria-hidden="true">
      <path d="M16 3 28 9.500 16 16 4 9.500z" fill="var(--control)" />
      <path d="M4 9.500 16 16v13L4 22.500z" fill="var(--text)" />
      <path d="M28 9.500 16 16v13l12-6.500z" fill="var(--accent)" />
    </svg>
  )
}

function Shell({ authUser, onLogout }: { authUser: AuthUser; onLogout: () => void | Promise<void> }) {
  const route = useRoute()
  const { conn, toasts, dismissToast, notifyAsk, answerNotify, dialog, me } = useData()
  const [drawer, setDrawer] = useState(false)
  const isAdmin = useIsAdmin()
  const features = useFeatures()

  useEffect(() => setDrawer(false), [route])

  // The notification question is a nudge, not a task: if it is ignored it withdraws after 20 s (the once-per-
  // account answer is remembered), so it never sits over the finished conversation (P2-7).
  const answerNotifyRef = useRef(answerNotify)
  useEffect(() => {
    answerNotifyRef.current = answerNotify
  }, [answerNotify])
  useEffect(() => {
    if (!notifyAsk) return
    const t = window.setTimeout(() => answerNotifyRef.current(false), 20_000)
    return () => window.clearTimeout(t)
  }, [notifyAsk])

  // A stored link or the address bar may still carry an old address (#/chat, #/grup, #/uji, #/pengaturan/akun-ai).
  // It lands on the page that owns the content now, once, without adding a history entry.
  useEffect(() => {
    const next = canonicalPath(route)
    if (next && '#' + next !== location.hash) go(next, true)
  }, [route])

  // The menu warms the page chunk while the pointer or focus is still on the link, so the click
  // lands on content. Marketing, CS and Evaluasi are admin-only and stay cold.
  useEffect(() => {
    onLinkIntent('a[href="#/obrolan"]', () => void import('./Obrolan'))
    onLinkIntent('a[href="#/aplikasi"]', () => void import('./connections'))
    onLinkIntent('a[href="#/aplikasi"]', warmAplikasiReads, 'aplikasi-data')
    onLinkIntent('a[href="#/kanban"]', () => void import('./Kanban'))
    onLinkIntent('a[href="#/pengaturan"]', () => void import('./Settings'))
    onLinkIntent('a[href="#/pengetahuan"]', () => void import('./Pengetahuan'))
    onLinkIntent('a[href="#/agen"]', () => void import('./Agents'))
    onLinkIntent('a[href="#/output"]', () => void import('./Output'))
    onLinkIntent('a[href="#/pelanggan"]', () => void import('./Pelanggan'))
  }, [])

  // Nothing is fetched in idle time: every page chunk starts downloading on hover/focus of its menu link
  // (the onLinkIntent calls above), so the click lands on content without the first screen paying for
  // Kanban's markdown renderer (48,7 KB gzip) or the settings forms.
  // A member who reaches an admin route (old link, typed hash, restored tab) goes back to Beranda.
  const platform = me?.user.platform_admin === true
  useEffect(() => {
    if (!isAdmin && ADMIN_ROUTES[route.name]) go('/', true)
    // Only once the account is known: before /me lands, nobody is the platform team and the page must not bounce.
    else if (me && PLATFORM_ROUTES[route.name] && !platform) go('/', true)
  }, [route.name, isAdmin, me, platform])

  // Phone drawer: focus moves into it when it opens; Escape closes it and gives focus back to the menu button.
  const menuBtn = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (!drawer) return
    document.querySelector<HTMLElement>('.side a[href], .side button')?.focus()
    const esc = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || e.defaultPrevented) return
      setDrawer(false)
      menuBtn.current?.focus()
    }
    document.addEventListener('keydown', esc)
    return () => document.removeEventListener('keydown', esc)
  }, [drawer])

  return (
    <div className="app" data-drawer={drawer || undefined}>
      <a
        className="skip-link"
        href="#isi"
        onClick={(e) => {
          e.preventDefault() // the hash is the router: a real #isi jump would leave the page
          document.getElementById('isi')?.focus()
        }}
      >
        Lewati ke isi halaman
      </a>
      <header className="mbar">
        <button ref={menuBtn} className="icon-btn" aria-label="Buka menu" onClick={() => setDrawer(true)}>
          <Icon d={MENU} size={20} />
        </button>
        <span className="brand">
          <Mark />
          Pegawai AI
        </span>
        <RunsPill />
      </header>
      <Sidebar route={route} authUser={authUser} onLogout={onLogout} onClose={() => setDrawer(false)} />
      {drawer && <button className="scrim" aria-label="Tutup menu" onClick={() => setDrawer(false)} />}

      <main className="stage" id="isi" tabIndex={-1}>
        {conn === 'retry' && (
          <p className="conn-bar" role="status">
            <span className="dots" aria-hidden="true" />
            Menyambung ulang…
          </p>
        )}
        <RouteBoundary resetKey={route.name}>
          <div className="route-in">
            <Suspense fallback={pageFallback}>
              {(route.name === 'bot' || route.name === 'chat' || route.name === 'grup' || route.name === 'grup-list') && <Obrolan route={route} />}
              {isAdmin && platform && route.name === 'alat-admin' &&
                (location.hash.startsWith('#/alat-admin/permintaan-paket') ? (
                  <PaketQueue />
                ) : (
                  <AlatAdmin />
                ))}
              {isAdmin && platform && route.name === 'aktivitas' && <Activity />}
              {route.name === 'kanban' && <Kanban />}
              {route.name === 'home' && <Dashboard />}
              {isAdmin && route.name === 'agen' && <AgentList />}
              {isAdmin && route.name === 'agen-baru' && <AgentNew />}
              {isAdmin && route.name === 'agen-detail' && <AgentDetail key={route.id} id={route.id} />}
              {isAdmin && route.name === 'agen-ubah' && <AgentEdit key={route.id} id={route.id} />}
              {isAdmin && platform && (route.name === 'tools' || route.name === 'computer-use') && <Kemampuan tab={route.name} />}
              {route.name === 'aplikasi' && <AppsPage />}
              {route.name === 'pengetahuan' && <Pengetahuan />}
              {isAdmin && route.name === 'marketing' && <Marketing />}
              {isAdmin && platform && route.name === 'cs' && <CS />}
              {isAdmin && platform && route.name === 'uji' && <Uji />}
              {route.name === 'pengaturan' && !features.ready && pageFallback}
              {route.name === 'pengaturan' && features.ready && <Settings section={route.section} />}
              {route.name === 'output' && (!features.ready ? pageFallback : features.output ? <Output /> : <FeatureOff />)}
              {route.name === 'pelanggan' &&
                (!features.ready ? pageFallback : features.pelanggan && me?.user.colorbox === true ? <Pelanggan id={route.id} /> : <FeatureOff />)}
              {isAdmin && route.name === 'mulai' && <Mulai />}
            </Suspense>
            </div>
        </RouteBoundary>
      </main>

      <div className="toasts" aria-live="polite">
        {notifyAsk && (
          <div className="toast toast-ask">
            <p>Mau diberi tahu saat pegawai selesai bekerja, walau tab ini tidak dibuka?</p>
            <div className="toast-actions">
              <button className="btn primary" onClick={() => answerNotify(true)}>
                Aktifkan
              </button>
              <button className="btn quiet-btn" onClick={() => answerNotify(false)}>
                Nanti
              </button>
            </div>
          </div>
        )}
        {toasts.map((t) => (
          <div key={t.id} className="toast">
            <button
              className="toast-main"
              onClick={() => {
                dismissToast(t.id)
                if (t.href) go(t.href)
              }}
            >
              {t.text}
            </button>
            <button className="icon-btn" aria-label="Tutup" onClick={() => dismissToast(t.id)}>
              <Icon d={CLOSE} size={14} />
            </button>
          </div>
        ))}
      </div>
      {dialog && (
        <RouteBoundary>
          <Suspense fallback={null}>
            <Dialogs />
          </Suspense>
        </RouteBoundary>
      )}
    </div>
  )
}

// ---------- sidebar ----------
// The main group for everyone (Pelanggan only when a customer-service employee exists or the handover queue
// is readable); the Admin group (developer and QA screens) belongs to admin roles and can be decluttered with
// the Mode admin switch. Members are redirected away from those routes in Shell.
function Sidebar({ route, authUser, onLogout, onClose }: { route: Route; authUser: AuthUser | null; onLogout: () => void; onClose: () => void }) {
  const { settings, bots, loadState, me } = useData()
  // The Sidebar is where the Pelanggan entry is decided. With a CS employee on the list the queue also feeds
  // the badge, so it polls; without one the entry is hidden and the first read is only a probe: if the endpoint
  // answers (a staff member may not see the employees they hand over to) the entry appears and polling starts,
  // and if it does not exist it is not asked again this session.
  const hasCs = bots.some(canWhatsApp)
  const hv = useHandoverQueue(hasCs)
  const features = useFeatures()
  // WhatsApp customer conversations exist only in the Colorbox example; every other business would open an
  // empty screen that answers 404, so the entry is not offered there at all.
  const pelanggan = me?.user.colorbox === true && features.pelanggan
  const showPelanggan = pelanggan && (hasCs || hv.ready)
  // The menu paints its final shape once: the account's own data has landed (the CS employee decides whether
  // Pelanggan belongs) and the gated entries are decided. No item is inserted after the first paint, so the
  // links never move under the pointer.
  const navReady = features.ready && loadState !== 'loading' && (!pelanggan || hasCs || hv.settled)
  const admin = useAdminMode()
  const waiting = useActions().filter((a) => a.status === 'pending').length // risky agent actions (delete a file, send an email) waiting for the user
  const { nav, ind } = useNavIndicator(route.name, navReady, admin)
  return (
    <aside className="side" aria-label="Menu utama">
      <div className="side-top">
        <span className="brand">
          <Mark />
          <span className="brand-text">
            Pegawai AI
            <small>{settings.company_name}</small>
          </span>
        </span>
        <button className="icon-btn close-drawer" aria-label="Tutup menu" onClick={onClose}>
          <Icon d={CLOSE} />
        </button>
      </div>

      <nav className="side-scroll" aria-label="Halaman" ref={nav}>
        <span className="nav-ind" ref={ind} aria-hidden="true" />
        {navReady ? (
          <>
            <NavGroup>
              <NavItem href="#/" icon={I.home} current={route.name === 'home'} badge={waiting}>
                Beranda
              </NavItem>
              <NavItem href="#/obrolan" icon={I.chat} current={route.name === 'chat' || route.name === 'bot' || route.name === 'grup' || route.name === 'grup-list'}>
                Obrolan
              </NavItem>
              <NavItem href="#/kanban" icon={I.board} current={route.name === 'kanban'}>
                Tugas
              </NavItem>
              {features.output && (
                <NavItem href="#/output" icon={I.output} current={route.name === 'output'}>
                  Hasil kerja
                </NavItem>
              )}
              {showPelanggan && (
                <NavItem href="#/pelanggan" icon={I.support} current={route.name === 'pelanggan'} badge={hv.counts.needs_human} badgeLabel="pelanggan menunggu Anda">
                  Pelanggan
                </NavItem>
              )}
              {!admin && (
                <NavItem href="#/pengaturan" icon={I.settings} current={route.name === 'pengaturan'}>
                  Pengaturan
                </NavItem>
              )}
            </NavGroup>

            {admin && (
              <>
                <NavGroup label="Kelola">
                  <NavItem href="#/agen" icon={I.agent} current={route.name.startsWith('agen')}>
                    Pegawai AI
                  </NavItem>
                  <NavItem href="#/pengetahuan" icon={I.book} current={route.name === 'pengetahuan'}>
                    Pengetahuan
                  </NavItem>
                  <NavItem href="#/aplikasi" icon={I.apps} current={route.name === 'aplikasi'}>
                    Aplikasi
                  </NavItem>
                  <NavItem href="#/pengaturan" icon={I.settings} current={route.name === 'pengaturan'}>
                    Pengaturan
                  </NavItem>
                </NavGroup>
                <AdminNav routeName={route.name} platform={me?.user.platform_admin === true} />
              </>
            )}
          </>
        ) : (
          // Same slot, same footer: bars are replaced by links without moving anything around them.
          <Preparing what="menu" size="sm" min={220} />
        )}
      </nav>

      <footer className="side-foot">
        {authUser && (
          <div className="side-user">
            <div className="side-user-who">
              <b title={authUser.name}>{authUser.name}</b>
              <small>{roleName(authUser.role)}{authUser.company ? ` · ${authUser.company}` : ''}</small>
            </div>
            <button type="button" className="btn quiet-btn sm side-user-out" onClick={onLogout} title="Keluar dari akun">
              Keluar
            </button>
          </div>
        )}
        <div className="runs-slot">
          <RunsPill />
        </div>
      </footer>
    </aside>
  )
}

// The Admin group of the menu. "Buat konten" is the business's own marketing screen; Alat admin and the tools
// behind it are the Pegawai AI team's, so the row is drawn only for a platform account.
export function AdminNav({ routeName, platform }: { routeName: Route['name']; platform: boolean }) {
  return (
    <NavGroup label="Admin">
      <NavItem href="#/marketing" team="marketing" icon={I.marketing} current={routeName === 'marketing'}>
        Buat konten
      </NavItem>
      {platform && (
        <NavItem
          href="#/alat-admin"
          icon={I.skills}
          quiet
          current={routeName === 'alat-admin' || routeName === 'uji' || routeName === 'cs' || routeName === 'aktivitas' || routeName === 'tools' || routeName === 'computer-use'}
        >
          Alat admin
        </NavItem>
      )}
    </NavGroup>
  )
}

function NavItem({ href, icon, current, team, badge, badgeLabel, quiet, children }: { href: string; icon: string; current: boolean; team?: string; badge?: number; badgeLabel?: string; quiet?: boolean; children: React.ReactNode }) {
  return (
    <a className="nav-link" data-team={team} data-quiet={quiet || undefined} href={href} aria-current={current ? 'page' : undefined}>
      <Icon d={icon} size={16} />
      {children}
      {!!badge && (
        <span className="nav-badge" aria-label={`${badge} ${badgeLabel ?? 'menunggu persetujuan'}`}>
          {badge}
        </span>
      )}
    </a>
  )
}

function NavGroup({ label, children }: { label?: string; children: React.ReactNode }) {
  return (
    <section className="nav-group" aria-label={label ?? 'Menu'}>
      {label && <p className="nav-group-label">{label}</p>}
      <div className="group-body">{children}</div>
    </section>
  )
}

// The active item's warm layer is one element that travels between the menu's links, so the eye follows the move
// instead of the colour blink. Measured after paint (and again after the display font arrives, which changes heights).
function useNavIndicator(routeKey: string, ready: boolean, admin: boolean) {
  const nav = useRef<HTMLElement>(null)
  const ind = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    const box = nav.current
    const fill = ind.current
    if (!box || !fill) return
    const move = () => {
      const a = box.querySelector<HTMLElement>('.nav-link[aria-current="page"]')
      if (!a) {
        fill.style.opacity = '0'
        return
      }
      fill.style.opacity = '1'
      fill.style.height = `${a.offsetHeight}px`
      fill.style.transform = `translateY(${a.offsetTop}px)`
    }
    move()
    const raf = requestAnimationFrame(move)
    const ro = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(move)
    ro?.observe(box)
    void document.fonts?.ready.then(move).catch(() => undefined)
    return () => {
      cancelAnimationFrame(raf)
      ro?.disconnect()
    }
  }, [routeKey, ready, admin])
  return { nav, ind }
}

// ---------- active runs ----------
function RunsPill() {
  const { runs, bots } = useData()
  const [open, setOpen] = useState(false)
  const [now, setNow] = useState(Date.now())
  const [problem, setProblem] = useState('')
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    setNow(Date.now())
    const t = window.setInterval(() => setNow(Date.now()), 1000)
    const away = (e: MouseEvent) => {
      if (!box.current?.contains(e.target as Node)) setOpen(false)
    }
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', away)
    document.addEventListener('keydown', esc)
    return () => {
      window.clearInterval(t)
      document.removeEventListener('mousedown', away)
      document.removeEventListener('keydown', esc)
    }
  }, [open])

  async function stop(id: string) {
    setProblem('')
    try {
      await api.stopRun(id)
    } catch (e) {
      setProblem(errText(e))
    }
  }

  return (
    <div className="runs" ref={box}>
      <button className="runs-pill" data-busy={runs.length > 0 || undefined} aria-expanded={open} onClick={() => setOpen(!open)}>
        {runs.length > 0 ? <AiGlyph state="working" size={15} className="runs-glyph" /> : <span className="status-dot" data-s="idle" aria-hidden="true" />}
        Sedang bekerja
        <b className="num">{runs.length}</b>
      </button>
      {open && (
        <div className="runs-pop" role="dialog" aria-label="Tugas yang sedang berjalan">
          {runs.length === 0 && <p className="quiet pad">Tidak ada tugas yang berjalan.</p>}
          {problem && <p className="problem-bar small">{problem}</p>}
          <ul>
            {runs.map((r) => {
              const b = bots.find((x) => x.id === r.bot_id)
              const o = r.origin
              const href = r.group_id ? groupPath(r.group_id) : o.type === 'evaluasi' ? `/alat-admin/uji${o.case_id ? `?case=${encodeURIComponent(o.case_id)}` : ''}` : o.type === 'cs' ? '/alat-admin/cs' : o.type === 'marketing' ? '/marketing' : botPath(r.bot_id, r.session_id)
              const where = o.type === 'evaluasi' ? ['Evaluasi mutu', o.case_id, o.of > 1 ? `giliran ${o.turn} dari ${o.of}` : ''].filter(Boolean).join(' · ') : o.type === 'cs' ? 'Uji jawaban pelanggan' : o.type === 'marketing' ? 'Buat konten' : ''
              return (
                <li key={r.id} className="run-row">
                  <BotAvatar bot={b ?? { name: r.bot_name || '?', color: '' }} size={28} />
                  <a className="run-text" href={'#' + href} onClick={() => setOpen(false)}>
                    <b>{r.bot_name || b?.name || r.bot_id}</b>
                    {where && <small className="run-where">{where}</small>}
                    <small>{r.input || 'Tanpa keterangan'}</small>
                    <small className="num">{r.started_at ? elapsed(r.started_at, now) : ''}</small>
                  </a>
                  <button className="btn quiet-btn stop-sm" onClick={() => void stop(r.id)}>
                    Stop
                  </button>
                </li>
              )
            })}
          </ul>
        </div>
      )}
    </div>
  )
}
