// "Fitur siap": which screens this backend can serve yet.
//
// Every screen built against a contract the BFF does not serve yet is hidden here until its endpoint exists,
// and appears by itself once it does: no rebuild, no toggle. When the BFF publishes `GET /api/features`
// (docs-kaf/sprint6/kontrak-tambahan-fe-platform.md, K6) that one answer decides everything. Until then each
// gated endpoint is asked once per tab session, off the critical path: 404 = absent, 2xx = present,
// 401/403 = present but not for this account (the route exists). The answers are cached in sessionStorage
// under a hash of the token, so a reload paints the right menu without asking again; a new tab or a fresh
// login checks once more, which is how a backend deploy reaches an open browser without a rebuild.
//
// Mock mode (`npm run dev:mock`) reads the `features` scenario instead (on | off | partial): all on by default.

import { useMemo, useSyncExternalStore } from 'react'

export type FeatureKey = 'output' | 'pelanggan' | 'aiAccounts' | 'telegram' | 'skillFiles' | 'social'
export type FeatureState = 'unknown' | 'on' | 'off'

// Keys as the backend will spell them. A key the answer omits is off: the response is the whole truth.
const WIRE: Record<FeatureKey, string> = {
  output: 'output',
  pelanggan: 'pelanggan',
  aiAccounts: 'ai_accounts',
  telegram: 'telegram',
  skillFiles: 'skill_files',
  social: 'social',
}
const KEYS = Object.keys(WIRE) as FeatureKey[]
// The probes that need no agent id; the shell waits for these. Telegram and skill files are asked when an
// agent's page opens, because their probe needs that agent's id.
const FIXED: FeatureKey[] = ['output', 'pelanggan', 'aiAccounts', 'social']
const PROBE: Partial<Record<FeatureKey, string>> = {
  output: '/artifacts?limit=1',
  pelanggan: '/conversations?channel=whatsapp&state=needs_human&limit=1',
  aiAccounts: '/ai-accounts',
  social: '/social/posts?platform=instagram&limit=1',
}

const MOCK = import.meta.env.VITE_MOCK_API === '1'
const BASE = '/bff/api'
const CACHE_KEY = 'pa.features'
const TOKEN_KEY = 'pegawai_ai_token'
const PROBE_TIMEOUT = 4000 // ms; a probe must never hold the menu hostage
// Rupiah per US dollar until /features answers. The BFF owns the real value (config.USD_TO_IDR); this is only
// the first frame's placeholder, so a cost never flashes a dollar figure.
export const RATE_IDR = 16500

type State = Record<FeatureKey, FeatureState>
interface Snapshot {
  ready: boolean // the shared checks are settled, so the menu can paint its final shape
  scope: string // hash of the token the answer belongs to
  state: State
  rate: number // rupiah per US dollar
  full: boolean // the answer came from /features, not from the fallback probes
}
interface Cached {
  scope: string
  full: boolean
  state: Partial<Record<FeatureKey, boolean>>
  rate?: number
}

const BLANK: State = { output: 'unknown', pelanggan: 'unknown', aiAccounts: 'unknown', telegram: 'unknown', skillFiles: 'unknown', social: 'unknown' }
const rateOf = (v: unknown) => (typeof v === 'number' && Number.isFinite(v) && v > 0 ? Math.round(v) : RATE_IDR)
const EMPTY: Snapshot = { ready: false, scope: '', state: BLANK, rate: RATE_IDR, full: false }

// ---- session cache (per tab, per account) ----
function token(): string {
  try {
    return localStorage.getItem(TOKEN_KEY) ?? ''
  } catch {
    return '' // private mode: no session to scope by
  }
}

// The cache names the token by a short hash, so the credential is not duplicated in yet another storage slot.
function scopeOf(t: string): string {
  let h = 0
  for (let i = 0; i < t.length; i++) h = (Math.imul(h, 31) + t.charCodeAt(i)) | 0
  return `${t.length}.${(h >>> 0).toString(36)}`
}

function readCache(scope: string): Cached | null {
  try {
    const raw = sessionStorage.getItem(CACHE_KEY)
    if (!raw) return null
    const c = JSON.parse(raw) as Partial<Cached>
    if (c.scope !== scope || typeof c.full !== 'boolean' || !c.state || typeof c.state !== 'object') return null
    return c as Cached
  } catch {
    return null // malformed or storage blocked: probe again
  }
}

function cachedState(c: Cached): State {
  const state = { ...BLANK }
  for (const k of KEYS) {
    if (c.full) state[k] = c.state[k] === true ? 'on' : 'off'
    else if (k in c.state) state[k] = c.state[k] === true ? 'on' : 'off'
  }
  return state
}

const fixedSettled = (s: State) => FIXED.every((k) => s[k] !== 'unknown')

function initial(): Snapshot {
  if (MOCK) return EMPTY
  const t = token()
  if (!t) return EMPTY
  const scope = scopeOf(t)
  const c = readCache(scope)
  if (!c) return EMPTY
  const state = cachedState(c)
  return { ready: c.full || fixedSettled(state), scope, state, rate: rateOf(c.rate), full: c.full }
}

let snap: Snapshot = initial()
let startedFor = snap.ready ? snap.scope : ''
let attempt = 0 // a reset makes replies from the previous account inadmissible
const inflight = new Set<FeatureKey>()
const listeners = new Set<() => void>()

function notify() {
  listeners.forEach((fn) => fn())
}

function save() {
  if (!snap.scope) return
  const state: Partial<Record<FeatureKey, boolean>> = {}
  for (const k of KEYS) if (snap.state[k] !== 'unknown') state[k] = snap.state[k] === 'on'
  try {
    sessionStorage.setItem(CACHE_KEY, JSON.stringify({ scope: snap.scope, full: snap.full, state, rate: snap.rate } satisfies Cached))
  } catch {
    /* private mode: this tab probes once and keeps the answer in memory */
  }
}

function decide(key: FeatureKey, on: boolean) {
  const value: FeatureState = on ? 'on' : 'off'
  if (snap.state[key] === value) return
  const state = { ...snap.state, [key]: value }
  snap = { ...snap, state, ready: snap.ready || fixedSettled(state) }
  save()
  notify()
}

function markReady() {
  if (snap.ready) return
  snap = { ...snap, ready: true }
  save()
  notify()
}

// ---- one cheap request ----
async function ask(path: string): Promise<Response | null> {
  if (typeof fetch !== 'function') return null
  const ctrl = new AbortController()
  const timer = window.setTimeout(() => ctrl.abort(), PROBE_TIMEOUT)
  try {
    const t = token()
    return await fetch(BASE + path, { signal: ctrl.signal, headers: t ? { Authorization: `Bearer ${t}` } : undefined })
  } catch {
    return null // network, timeout or a blocked request: keep the last answer (off on a first run)
  } finally {
    window.clearTimeout(timer)
  }
}

function probePath(key: FeatureKey, slug?: string): string {
  if (key === 'telegram') return slug ? `/agents/${encodeURIComponent(slug)}/telegram` : ''
  if (key === 'skillFiles') return slug ? `/agents/${encodeURIComponent(slug)}/skill-files` : ''
  return PROBE[key] ?? ''
}

async function probe(key: FeatureKey, slug: string | undefined, mine: number): Promise<void> {
  if (mine !== attempt || snap.state[key] !== 'unknown' || inflight.has(key)) return
  const path = probePath(key, slug)
  if (!path) return
  inflight.add(key)
  const res = await ask(path)
  inflight.delete(key)
  if (mine !== attempt) return
  // The contract answer may have landed while this fallback probe was in flight; it is authoritative.
  if (snap.state[key] !== 'unknown') return
  if (!res) return decide(key, false)
  void res.text().catch(() => '') // release the body; the status is the whole answer
  decide(key, res.ok || res.status === 401 || res.status === 403)
}

async function load(mine: number): Promise<void> {
  const res = await ask('/features')
  if (mine !== attempt) return
  if (res?.ok) {
    let raw: Record<string, unknown> = {}
    try {
      raw = (await res.json()) as Record<string, unknown>
    } catch {
      /* an empty 2xx body means nothing is ready */
    }
    if (mine !== attempt) return
    const state = { ...BLANK }
    for (const k of KEYS) state[k] = raw[WIRE[k]] === true ? 'on' : 'off'
    snap = { ...snap, state, rate: rateOf(raw.usd_to_idr), ready: true, full: true }
    save()
    notify()
    return
  }
  if (res) void res.text().catch(() => '')
  // A rejected session says nothing about the endpoints: stay off, and let the shell surface the ended session.
  if (res?.status === 401) {
    const state = { ...snap.state }
    for (const k of FIXED) if (state[k] === 'unknown') state[k] = 'off'
    snap = { ...snap, state, ready: true }
    save()
    notify()
    return
  }
  // No /features route (404), a server error or no connection: ask each fixed endpoint once.
  await Promise.all(FIXED.map((k) => probe(k, undefined, mine)))
  markReady()
}

function startMock() {
  const scope = scopeOf(token()) || 'mock'
  if (startedFor === scope) return
  startedFor = scope
  const mine = ++attempt
  inflight.clear()
  void import('./mock-api')
    .then(({ mockFeatures }) => {
      if (mine !== attempt) return
      const values = mockFeatures()
      const state = { ...BLANK }
      for (const k of KEYS) state[k] = values[WIRE[k]] === true ? 'on' : 'off'
      snap = { ready: true, scope, state, rate: rateOf(values.usd_to_idr), full: true }
      notify()
    })
    .catch(() => {
      if (mine !== attempt) return
      // The dev mock failed to load: show the sample screens rather than an empty menu.
      const state = { ...BLANK }
      for (const k of KEYS) state[k] = 'on'
      snap = { ready: true, scope, state, rate: RATE_IDR, full: false }
      notify()
    })
}

function start() {
  if (MOCK) return startMock()
  const t = token()
  if (!t) return
  const scope = scopeOf(t)
  if (startedFor === scope) return
  startedFor = scope
  const mine = ++attempt
  inflight.clear()

  const cached = readCache(scope)
  if (snap.scope !== scope) {
    snap = cached
      ? { ready: cached.full || fixedSettled(cachedState(cached)), scope, state: cachedState(cached), rate: rateOf(cached.rate), full: cached.full }
      : { ready: false, scope, state: { ...BLANK }, rate: RATE_IDR, full: false }
    notify()
  }
  if (snap.full || fixedSettled(snap.state)) {
    if (!snap.ready) markReady()
    return
  }
  // A partial cache is the tail of last load's fallback probes: finish those, do not ask /features again in
  // this tab. With no cache at all, the contract is asked first so its one answer replaces every probe.
  const partial = cached !== null && KEYS.some((k) => snap.state[k] !== 'unknown')
  if (partial) void Promise.all(FIXED.map((k) => probe(k, undefined, mine))).then(markReady)
  else void load(mine).finally(markReady)
}

function subscribe(fn: () => void): () => void {
  listeners.add(fn)
  start() // joins the session's check; a different account starts its own
  return () => {
    listeners.delete(fn)
  }
}

const getSnapshot = () => snap

// ---- screens ----
export function useFeatureState(key: FeatureKey): FeatureState {
  return useSyncExternalStore(
    subscribe,
    () => snap.state[key],
    () => 'unknown' as FeatureState,
  )
}

export function useFeature(key: FeatureKey): boolean {
  return useSyncExternalStore(
    subscribe,
    () => snap.state[key] === 'on',
    () => false,
  )
}

export function useFeatures(): { ready: boolean } & Record<FeatureKey, boolean> {
  const s = useSyncExternalStore(subscribe, getSnapshot, getSnapshot)
  return useMemo(
    () => ({
      ready: s.ready,
      output: s.state.output === 'on',
      pelanggan: s.state.pelanggan === 'on',
      aiAccounts: s.state.aiAccounts === 'on',
      telegram: s.state.telegram === 'on',
      skillFiles: s.state.skillFiles === 'on',
      social: s.state.social === 'on',
    }),
    [s],
  )
}

/** Rupiah per US dollar, from the same /features answer the menu reads. */
export function useUsdToIdr(): number {
  return useSyncExternalStore(
    subscribe,
    () => snap.rate,
    () => RATE_IDR,
  )
}

// For an effect that only needs the answer at call time (a read it may skip, not a piece of UI).
export const featureOn = (key: FeatureKey): boolean => snap.state[key] === 'on'

// A screen that knows the agent id asks its own endpoint once; every later screen reuses the answer.
export function probeFeature(key: FeatureKey, slug?: string): void {
  if (MOCK) return // the mock answer covers every key and needs no HTTP probe
  start()
  if (snap.state[key] !== 'unknown') return
  void probe(key, slug, attempt)
}

// App starts the session's check while the boot screen is still validating the token, so the menu does not
// wait for it after the shell mounts. Runs in parallel with `auth/me`; a rejected token is discarded on logout.
export function warmFeatures(): void {
  start()
}

// Seed feature flags from a consolidated /bootstrap response so /features does not need a separate request.
export function seedFeatures(raw: Record<string, unknown> | null | undefined): void {
  if (MOCK || !raw) return
  const t = token()
  if (!t) return
  const scope = scopeOf(t)
  startedFor = scope
  attempt++
  inflight.clear()
  const state = { ...BLANK }
  for (const k of KEYS) state[k] = raw[WIRE[k]] === true ? 'on' : 'off'
  snap = { ready: true, scope, state, rate: rateOf(raw.usd_to_idr), full: true }
  save()
  notify()
}

// Logout: the next account must not inherit this one's menu. The token-scoped cache stays where it is.
export function resetFeatures(): void {
  attempt++
  startedFor = ''
  inflight.clear()
  snap = EMPTY
  notify()
}
