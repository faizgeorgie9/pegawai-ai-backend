// Regression test for the PDF preview fix (code review bd17731): "Buka" may only open bytes that really are a
// PDF. HTML served under a .pdf name must be refused and offered as a download, so no page runs on our origin.
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import { AttachmentCard } from './attachments'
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

beforeEach(() => {
  h.artifactBlob.mockReset()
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
