// Regression tests for the handover queue session guard (code review bd17731).
// The store is module state: every test imports a fresh handover module (vi.resetModules) while React stays the
// one instance the test renderer set up, so a failure in one test cannot leak flags into the next.
import { act, fireEvent, render, screen } from '@testing-library/react'
import * as ReactModule from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { Conversation, ConversationPage } from './bff'
import type { useHandoverQueue as QueueHook } from './handover'
import { deferred, flush } from './test/helpers'

const h = vi.hoisted(() => {
  const conversations = vi.fn()
  const on = vi.fn((type: string, fn: (d: unknown) => void) => {
    void type
    void fn
    return () => undefined
  })
  return { conversations, on }
})

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return { ...actual, api: { ...actual.api, conversations: h.conversations } }
})

vi.mock('./data', () => ({ useData: () => ({ on: h.on }) }))

// The screen-level feature probe is not under test: the queue itself is read (features.ts unknown/off means no read).
vi.mock('./features', () => ({ useFeatureState: () => 'on' }))

const page = (customer: string, id: string): ConversationPage => {
  const item: Conversation = {
    id,
    channel: 'whatsapp',
    customer,
    phone_tail: '1234',
    bot_id: 'bot-1',
    state: 'needs_human',
    reason: 'asked_human',
    taken_by: '',
    resume_at: 0,
    last_message: 'Halo',
    last_at: 1_700_000_000,
    message_count: 1,
    since: 1_700_000_000,
  }
  return { items: [item], next: null, counts: { needs_human: 1, human: 0, bot: 0 } }
}

// Fresh module graph for this test; React is pinned to the instance the renderer uses, otherwise hooks would run
// against a second copy of the dispatcher.
async function freshQueue() {
  vi.resetModules()
  vi.doMock('react', () => ReactModule)
  const bff = await import('./bff')
  const handover = await import('./handover')
  return { ApiError: bff.ApiError, useHandoverQueue: handover.useHandoverQueue }
}

let activeHook: typeof QueueHook
let activePoll = true

// What the account sees: the customers in the queue, or BELUM before the first successful read.
function QueueProbe() {
  const q = activeHook(activePoll)
  return (
    <div>
      <span data-testid="customers">{q.ready ? q.needs.map((n) => n.customer).join('|') : 'BELUM'}</span>
      <button type="button" onClick={q.refresh}>
        muat ulang
      </button>
    </div>
  )
}

const customers = () => screen.getByTestId('customers').textContent

beforeEach(() => {
  activePoll = true
})

describe('handover queue across accounts', () => {
  it('does not publish a reply that started before logout (stale 200)', async () => {
    const { useHandoverQueue } = await freshQueue()
    activeHook = useHandoverQueue
    const oldAccount = deferred<ConversationPage>()
    h.conversations.mockReturnValueOnce(oldAccount.promise)
    const first = render(<QueueProbe />)
    expect(h.conversations).toHaveBeenCalledTimes(1)

    first.unmount() // logout: the shell unmounts and the session ends

    const nextAccount = deferred<ConversationPage>()
    h.conversations.mockReturnValueOnce(nextAccount.promise)
    render(<QueueProbe />)
    await flush()

    // The old account's data lands after the new account is on screen: it must not be shown.
    await act(async () => {
      oldAccount.resolve(page('Pelanggan A', 'conv-a'))
      await Promise.resolve()
    })
    expect(customers()).not.toContain('Pelanggan A')
    expect(customers()).toBe('BELUM')

    await act(async () => {
      nextAccount.resolve(page('Pelanggan B', 'conv-b'))
      await nextAccount.promise
    })
    expect(customers()).toBe('Pelanggan B')
  })

  it('does not let a stale 401 cancel the next account read', async () => {
    const { ApiError, useHandoverQueue } = await freshQueue()
    activeHook = useHandoverQueue
    const oldAccount = deferred<ConversationPage>()
    h.conversations.mockReturnValueOnce(oldAccount.promise)
    const first = render(<QueueProbe />)
    expect(h.conversations).toHaveBeenCalledTimes(1)

    first.unmount() // logout

    const nextAccount = deferred<ConversationPage>()
    h.conversations.mockReturnValueOnce(nextAccount.promise)
    render(<QueueProbe />)
    await flush()

    // The previous account's request fails with 401 after logout. It must not set `denied` for this account.
    await act(async () => {
      oldAccount.reject(new ApiError('Sesi Anda berakhir, silakan masuk lagi.', 401))
      await Promise.resolve()
    })
    expect(h.conversations).toHaveBeenCalledTimes(2)

    await act(async () => {
      nextAccount.resolve(page('Pelanggan B', 'conv-b'))
      await nextAccount.promise
    })
    expect(customers()).toBe('Pelanggan B')

    // And a later refresh still reaches the endpoint: the session is not stuck on `denied`.
    fireEvent.click(screen.getByRole('button', { name: 'muat ulang' }))
    await flush()
    expect(h.conversations).toHaveBeenCalledTimes(3)
  })

  it('treats a 404 as terminal and never starts a timer for a one-off probe', async () => {
    const { ApiError, useHandoverQueue } = await freshQueue()
    activeHook = useHandoverQueue
    activePoll = false
    h.conversations.mockRejectedValue(new ApiError('Tidak ditemukan', 404))
    const interval = vi.spyOn(window, 'setInterval')
    render(<QueueProbe />)
    await flush()

    expect(h.conversations).toHaveBeenCalledTimes(1) // one probe for an entry-only caller
    expect(h.on).not.toHaveBeenCalled() // no live subscription: no timer
    expect(interval).not.toHaveBeenCalled()

    // A later manual refresh must not hit the endpoint again this session.
    fireEvent.click(screen.getByRole('button', { name: 'muat ulang' }))
    await flush()
    expect(h.conversations).toHaveBeenCalledTimes(1)
    expect(customers()).toBe('BELUM')
  })
})
