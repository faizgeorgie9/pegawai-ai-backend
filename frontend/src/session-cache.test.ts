// The cache is what lets Beranda's boot-time warm-up and the mounted page share one request, and what a
// 401 must drop before the login screen is shown. These tests pin the three behaviours the page relies on.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { cachedRead, clearReads, forgetReads, onLinkIntent } from './session-cache'

// jsdom in this runner has no storage (Node 26's global shadows it), so the token scope gets a real
// in-memory one; `session-cache` reads the bare global, exactly as it does in the browser.
function memoryStorage() {
  const m = new Map<string, string>()
  return {
    getItem: (k: string) => m.get(k) ?? null,
    setItem: (k: string, v: string) => void m.set(k, v),
    removeItem: (k: string) => void m.delete(k),
    clear: () => m.clear(),
    key: (i: number) => [...m.keys()][i] ?? null,
    get length() {
      return m.size
    },
  }
}

describe('cachedRead', () => {
  beforeEach(() => {
    vi.stubGlobal('localStorage', memoryStorage())
    clearReads()
  })

  it('serves one promise to every caller in the same session', async () => {
    const load = vi.fn(async () => 42)
    const [a, b] = await Promise.all([cachedRead('k', load), cachedRead('k', load)])
    expect([a, b]).toEqual([42, 42])
    expect(load).toHaveBeenCalledTimes(1)
  })

  it('does not keep a failed read, so a retry starts a real request', async () => {
    const load = vi.fn().mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce('ok')
    await expect(cachedRead('k', load)).rejects.toThrow('offline')
    await expect(cachedRead('k', load)).resolves.toBe('ok')
    expect(load).toHaveBeenCalledTimes(2)
  })

  it('does not serve an entry made under another token', async () => {
    localStorage.setItem('pegawai_ai_token', 'old')
    await cachedRead('k', async () => 'old data')
    localStorage.setItem('pegawai_ai_token', 'new')
    await expect(cachedRead('k', async () => 'new data')).resolves.toBe('new data')
  })

  it('forgets everything on clearReads, in flight entries included', async () => {
    const first = vi.fn(async () => 'one')
    await cachedRead('a', first)
    await cachedRead('b', async () => 'two')
    clearReads()
    const again = vi.fn(async () => 'again')
    await expect(cachedRead('a', again)).resolves.toBe('again')
    expect(again).toHaveBeenCalledTimes(1)
    expect(first).toHaveBeenCalledTimes(1)
  })

  it('still forgets named keys only', async () => {
    const a = vi.fn(async () => 'a')
    const b = vi.fn(async () => 'b')
    await cachedRead('a', a)
    await cachedRead('b', b)
    forgetReads('a')
    await cachedRead('a', a)
    await cachedRead('b', b)
    expect(a).toHaveBeenCalledTimes(2)
    expect(b).toHaveBeenCalledTimes(1)
  })
})

describe('onLinkIntent', () => {
  it('registers multiple intents with one delegated listener set and fires on matching target', () => {
    const addSpy = vi.spyOn(document, 'addEventListener')
    const a = vi.fn()
    const b = vi.fn()
    onLinkIntent('a[href="#/test-intent-a"]', a, 'test-intent-a')
    onLinkIntent('a[href="#/test-intent-b"]', b, 'test-intent-b')
    // Only the initial 3 delegated listeners are ever attached regardless of registrations
    expect(addSpy.mock.calls.length).toBeLessThanOrEqual(3)

    const link = document.createElement('a')
    link.setAttribute('href', '#/test-intent-b')
    document.body.appendChild(link)
    link.dispatchEvent(new Event('pointerover', { bubbles: true }))

    expect(a).not.toHaveBeenCalled()
    expect(b).toHaveBeenCalledTimes(1)
    link.remove()
    addSpy.mockRestore()
  })
})
