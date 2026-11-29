// Regression tests for the Instagram preview fallback (code review bd17731):
//  - a card that unmounts while files load must not create object URLs nobody can revoke;
//  - a carousel preview built from attachment ids must still show its videos.
import { act, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { PendingAction } from './bff'
import { PostApprovalCard } from './social-ui'
import { deferred, flush } from './test/helpers'

const h = vi.hoisted(() => ({ artifactBlob: vi.fn() }))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return { ...actual, api: { ...actual.api, artifactBlob: h.artifactBlob } }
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
