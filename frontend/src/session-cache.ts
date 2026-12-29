// Short-lived cache for read-only lists (connections, app catalog, skills).
// A screen the user returns to paints from memory instead of holding an empty skeleton again,
// and two mounts of the same screen (React StrictMode in dev) share one request.
// A failed read is never kept, so "Coba lagi" starts a real request.

const TTL_MS = 60_000
type Entry = { at: number; scope: string; p: Promise<unknown> }
const store = new Map<string, Entry>()

// The token is part of the entry: after another account signs in, old data cannot be shown to it.
function scope(): string {
  try {
    return localStorage.getItem('pegawai_ai_token') ?? ''
  } catch {
    return ''
  }
}

export function cachedRead<T>(key: string, load: () => Promise<T>): Promise<T> {
  const who = scope()
  const hit = store.get(key)
  if (hit && hit.scope === who && Date.now() - hit.at < TTL_MS) return hit.p as Promise<T>
  const entry: Entry = { at: Date.now(), scope: who, p: load() }
  store.set(key, entry)
  entry.p.catch(() => {
    if (store.get(key) === entry) store.delete(key)
  })
  return entry.p as Promise<T>
}

// What is already in memory for this account, without starting a request.
export function peekRead<T>(key: string): Promise<T> | undefined {
  const hit = store.get(key)
  return hit && hit.scope === scope() && Date.now() - hit.at < TTL_MS ? (hit.p as Promise<T>) : undefined
}

// Pre-populates a cache entry from a consolidated bootstrap payload without starting a second request.
export function seedRead<T>(key: string, value: T): void {
  store.set(key, { at: Date.now(), scope: scope(), p: Promise.resolve(value) })
}

// Drops the entries a change made stale (connect, disconnect, a fresh=1 reload).
export function forgetReads(...keys: string[]): void {
  for (const k of keys) store.delete(k)
}

// Drops every read, in flight ones included. A session that ended (401, logout) must not leave reads that
// were started for it behind; a late reply cannot put its entry back because the entry is already gone.
export function clearReads(): void {
  store.clear()
}

// Starts a slow read while the pointer or keyboard focus is still on the menu link, so the click
// lands on data instead of an empty page. Attached once per selector *and purpose* (the data attribute
// survives HMR): two purposes on the same link (warming the code chunk, warming the data) each need
// their own key, or the second registration is dropped and never fires.
const intentRegistry = new Map<string, { selector: string; run: () => void }>()
let intentAttached = false

function attachIntentListeners(): void {
  if (intentAttached || typeof document === 'undefined') return
  intentAttached = true
  const fire = (e: Event) => {
    const t = e.target
    if (!(t instanceof Element)) return
    for (const entry of intentRegistry.values()) {
      if (t.closest(entry.selector)) entry.run()
    }
  }
  document.addEventListener('pointerover', fire, { passive: true })
  document.addEventListener('focusin', fire)
  document.addEventListener('touchstart', fire, { passive: true })
}

export function onLinkIntent(selector: string, run: () => void, key = selector): void {
  if (typeof document === 'undefined') return
  const root = document.documentElement
  const flag = `intent${key.replace(/\W/g, '')}`
  if (flag in root.dataset) return
  root.dataset[flag] = '1'
  intentRegistry.set(flag, { selector, run })
  attachIntentListeners()
}
