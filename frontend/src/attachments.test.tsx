// Regression test for the PDF preview fix (code review bd17731): "Buka" may only open bytes that really are a
// PDF. HTML served under a .pdf name must be refused and offered as a download, so no page runs on our origin.
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import { AttachmentCard, blobCacheStats } from './attachments'
import type { Attachment } from './bff'
import { flush } from './test/helpers'

const h = vi.hoisted(() => ({ artifactBlob: vi.fn() }))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return { ...actual, api: { ...actual.api, artifactBlob: h.artifactBlob } }
})

const item = (id: string): Attachment => ({
  id,
  name: 'katalog.pdf',
  mime: 'application/pdf',
  bytes: 100,
  url: '',
})

// jsdom in this runner has no storage (Node's global shadows it), so the session token needs a real in-memory
// one; attachments.tsx reads the bare global, exactly as it does in the browser.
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

beforeEach(() => {
  h.artifactBlob.mockReset()
  vi.stubGlobal('localStorage', memoryStorage())
})

describe('PDF preview', () => {
  it('refuses HTML bytes under a .pdf name and never creates a blob tab for them', async () => {
    const tab = { close: vi.fn(), location: { href: '' } }
    vi.spyOn(window, 'open').mockReturnValue(tab as unknown as Window)
    const create = vi.spyOn(URL, 'createObjectURL')
    const html = new Blob(['<script>alert(1)</script>'], { type: 'text/html' })
    h.artifactBlob.mockResolvedValue(html)

    render(<AttachmentCard item={item('doc-html-1')} />)
    await flush()
    const createAfterProbe = create.mock.calls.length
    expect(createAfterProbe).toBe(1) // the card's own preview read, not a tab

    fireEvent.click(screen.getByRole('button', { name: 'Buka' }))
    await waitFor(() => expect(screen.getByText('Berkas ini tidak bisa dibuka sebagai PDF. Unduh untuk melihat isinya.')).toBeTruthy())

    expect(tab.close).toHaveBeenCalledTimes(1)
    expect(tab.location.href).toBe('')
    expect(create).toHaveBeenCalledTimes(createAfterProbe) // no second (tab) URL for non-PDF bytes
    expect(screen.queryByRole('button', { name: 'Buka' })).toBeNull()
    expect(screen.getByRole('button', { name: /Unduh/ })).toBeTruthy()
  })

  it('still opens a real PDF blob in the new tab', async () => {
    const tab = { close: vi.fn(), location: { href: '' } }
    vi.spyOn(window, 'open').mockReturnValue(tab as unknown as Window)
    const create = vi.spyOn(URL, 'createObjectURL')
    h.artifactBlob.mockResolvedValue(new Blob(['%PDF-1.7'], { type: 'application/pdf' }))

    render(<AttachmentCard item={item('doc-pdf-1')} />)
    await flush()
    const createAfterProbe = create.mock.calls.length

    fireEvent.click(screen.getByRole('button', { name: 'Buka' }))
    await waitFor(() => expect(tab.location.href).toMatch(/^blob:/))

    expect(tab.close).not.toHaveBeenCalled()
    expect(create).toHaveBeenCalledTimes(createAfterProbe + 1)
    expect(screen.queryByText('Berkas ini tidak bisa dibuka sebagai PDF. Unduh untuk melihat isinya.')).toBeNull()
  })
})

// ---- file cache budget (review risk: every successful full-size file was kept forever) ----
const MB = 1024 * 1024

const photo = (id: string): Attachment => ({ id, name: `${id}.png`, mime: 'image/png', bytes: MB, url: '' })

// A real Blob (the card hands it to URL.createObjectURL) that only *reports* the size the budget reads, so a
// test can pass the 50 MB limit without allocating 50 MB.
const sizedBlob = (bytes: number): Blob => {
  const blob = new Blob(['x'], { type: 'image/png' })
  Object.defineProperty(blob, 'size', { value: bytes })
  return blob
}

const show = async (id: string) => {
  const view = render(<AttachmentCard item={photo(id)} />)
  await waitFor(() => expect(view.container.querySelector('img')).toBeTruthy())
  return view
}

describe('attachment file cache budget', () => {
  it('keeps cached bytes under 50 MB by dropping the least recently used files', async () => {
    localStorage.setItem('pegawai_ai_token', 'budget-a')
    h.artifactBlob.mockImplementation(() => Promise.resolve(sizedBlob(12 * MB)))

    for (let i = 1; i <= 6; i++) (await show(`big-${i}`)).unmount()

    const stats = blobCacheStats()
    expect(stats.bytes).toBeLessThanOrEqual(50 * MB)
    // 4 × 12 MB still fit; the 5th and 6th pushed the two oldest files out.
    expect(stats.files).toBe(4)
    expect(stats.mounted).toBe(0)
  })

  it('never drops a file whose picture is still on screen', async () => {
    localStorage.setItem('pegawai_ai_token', 'budget-b')
    h.artifactBlob.mockImplementation(() => Promise.resolve(sizedBlob(12 * MB)))

    // The oldest file stays mounted while five newer ones each load and go away.
    const kept = await show('kept')
    for (let i = 2; i <= 6; i++) (await show(`filler-${i}`)).unmount()
    expect(blobCacheStats().mounted).toBe(1)

    // Still cached: a second card for the same file never asks the server again.
    const again = await show('kept')
    expect(h.artifactBlob.mock.calls.filter(([id]) => id === 'kept')).toHaveLength(1)

    again.unmount()
    kept.unmount()
    expect(blobCacheStats().mounted).toBe(0)
  })

  it('drops files fetched for the previous session', async () => {
    localStorage.setItem('pegawai_ai_token', 'session-a')
    h.artifactBlob.mockImplementation(() => Promise.resolve(sizedBlob(4 * MB)))
    ;(await show('acct-file')).unmount()
    expect(blobCacheStats().files).toBe(1)

    localStorage.setItem('pegawai_ai_token', 'session-b')
    expect(blobCacheStats()).toEqual({ bytes: 0, files: 0, mounted: 0 })

    // The next account fetches the file itself instead of reading the old account's copy.
    ;(await show('acct-file')).unmount()
    expect(h.artifactBlob.mock.calls.filter(([id]) => id === 'acct-file')).toHaveLength(2)
  })
})
