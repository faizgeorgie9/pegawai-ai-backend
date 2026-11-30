// Regression tests for the Instagram preview fallback (code review bd17731):
//  - a card that unmounts while files load must not create object URLs nobody can revoke;
//  - a carousel preview built from attachment ids must still show its videos.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { PendingAction } from './bff'
import { PostApprovalCard } from './social-ui'
import { deferred, flush } from './test/helpers'

const h = vi.hoisted(() => ({ artifactBlob: vi.fn(), actions: vi.fn() }))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return { ...actual, api: { ...actual.api, artifactBlob: h.artifactBlob, actions: h.actions } }
})

const action = (payload: PendingAction['payload']): PendingAction => ({
  id: 'act-1',
  short_id: 'act-1',
  kind: 'social_publish_post',
  summary: 'Posting ke Instagram',
  payload,
  status: 'pending',
  result: null,
  source: null,
  created_at: '2026-11-28T00:00:00Z',
  decided_at: null,
})

beforeEach(() => {
  h.artifactBlob.mockReset()
  h.actions.mockReset()
  h.actions.mockResolvedValue([])
})

describe('Instagram preview with attachment ids only', () => {
  it('renders carousel videos instead of dropping them', async () => {
    h.artifactBlob.mockImplementation((id: string) =>
      Promise.resolve(id === 'vid-1' ? new Blob(['video'], { type: 'video/webm' }) : new Blob(['image'], { type: 'image/png' })),
    )

    const { container } = render(<PostApprovalCard action={action({ kind: 'carousel', attachment_ids: ['vid-1', 'img-1'], caption: '' })} />)

    await waitFor(() => expect(container.querySelectorAll('video.post-video').length).toBe(1))
    expect(screen.getByText('1 gambar')).toBeTruthy()
    const video = container.querySelector<HTMLVideoElement>('video.post-video')
    expect(video?.getAttribute('src')).toMatch(/^blob:/)
  })

  it('creates no object URL when the card unmounts while files load', async () => {
    const files = deferred<Blob>()
    h.artifactBlob.mockReturnValue(files.promise)
    const create = vi.spyOn(URL, 'createObjectURL')

    const { unmount } = render(<PostApprovalCard action={action({ kind: 'image', attachment_ids: ['slow-1', 'slow-2'], caption: '' })} />)
    await flush()
    unmount()

    // The slow file arrives after navigation away: nobody is left to revoke a URL made now.
    await act(async () => {
      files.resolve(new Blob(['late'], { type: 'image/png' }))
      await files.promise
    })
    await flush()

    expect(create).not.toHaveBeenCalled()
  })
})

// Review risk: the approved card read /actions every 2 s forever. It must back off, stop, and pause hidden.
describe('approved upload watch', () => {
  const approved = (): PendingAction => ({ ...action({ kind: 'image', caption: '', attachment_ids: [] }), status: 'approved' })

  it('backs off from 2 s instead of asking every 2 s', async () => {
    vi.useFakeTimers()
    render(<PostApprovalCard action={approved()} />)
    await flush()
    expect(h.actions).not.toHaveBeenCalled()

    await act(async () => {
      await vi.advanceTimersByTimeAsync(2_000)
    })
    expect(h.actions).toHaveBeenCalledTimes(1)

    // The next read waits 4 s, not another 2 s.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(3_999)
    })
    expect(h.actions).toHaveBeenCalledTimes(1)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1)
    })
    expect(h.actions).toHaveBeenCalledTimes(2)

    // Then 8 s: doubling keeps a card open for an hour at a handful of reads, not 1 800.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(7_999)
    })
    expect(h.actions).toHaveBeenCalledTimes(2)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(1)
    })
    expect(h.actions).toHaveBeenCalledTimes(3)

    // 16 s later (t = 30 s), then the delay stops doubling: 30 s apart, never 60.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(46_000)
    })
    expect(h.actions).toHaveBeenCalledTimes(5)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(30_000)
    })
    expect(h.actions).toHaveBeenCalledTimes(6)
  })

  it('stops after ten minutes, says so, and checks again on request', async () => {
    vi.useFakeTimers()
    render(<PostApprovalCard action={approved()} />)
    await flush()

    await act(async () => {
      await vi.advanceTimersByTimeAsync(10 * 60_000)
    })
    const asked = h.actions.mock.calls.length
    expect(asked).toBeGreaterThan(5)
    expect(asked).toBeLessThan(40) // ~22 reads over ten minutes, not 300
    expect(screen.getByRole('button', { name: 'Periksa lagi' })).toBeTruthy()
    expect(screen.getByText(/Pemeriksaan otomatis sudah berhenti/)).toBeTruthy()

    // Nothing more goes out on its own.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(60_000)
    })
    expect(h.actions).toHaveBeenCalledTimes(asked)

    // The button reads once and the result replaces the waiting card.
    h.actions.mockResolvedValue([{ ...approved(), status: 'done', result: 'Terbit di Instagram' }])
    fireEvent.click(screen.getByRole('button', { name: 'Periksa lagi' }))
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0)
    })
    expect(screen.queryByRole('button', { name: 'Periksa lagi' })).toBeNull()
    expect(screen.queryByText('Terbit di Instagram')).toBeTruthy()
  })

  it('"Periksa lagi" reads once and keeps the explanation when the upload is still running', async () => {
    vi.useFakeTimers()
    render(<PostApprovalCard action={approved()} />)
    await flush()
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10 * 60_000)
    })
    const asked = h.actions.mock.calls.length

    fireEvent.click(screen.getByRole('button', { name: 'Periksa lagi' }))
    await act(async () => {
      await vi.advanceTimersByTimeAsync(0)
    })
    expect(h.actions).toHaveBeenCalledTimes(asked + 1)
    expect(screen.getByRole('button', { name: 'Periksa lagi' })).toBeTruthy()
    expect(screen.getByText(/Pemeriksaan otomatis sudah berhenti/)).toBeTruthy()

    // No new automatic watch starts behind the button.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5 * 60_000)
    })
    expect(h.actions).toHaveBeenCalledTimes(asked + 1)
  })

  it('pauses while the tab is hidden and reads once when it returns', async () => {
    vi.useFakeTimers()
    render(<PostApprovalCard action={approved()} />)
    await flush()

    const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(true)
    document.dispatchEvent(new Event('visibilitychange'))
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5 * 60_000)
    })
    expect(h.actions).not.toHaveBeenCalled()

    hidden.mockReturnValue(false)
    document.dispatchEvent(new Event('visibilitychange'))
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2_000)
    })
    expect(h.actions).toHaveBeenCalledTimes(1)
  })
})
