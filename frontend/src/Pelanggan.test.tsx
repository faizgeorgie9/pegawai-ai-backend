// Regression tests for PEL-01 (code review bd17731): Ambil alih / Kembalikan results must not overwrite the
// conversation the reader opened meanwhile. The action keeps running; its reply lands after navigation.
import { act, fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { Conversation, ConversationPage, WhatsAppStatus } from './bff'
import Pelanggan from './Pelanggan'
import { deferred, flush } from './test/helpers'

const h = vi.hoisted(() => ({
  conversations: vi.fn(),
  conversation: vi.fn(),
  conversationMessages: vi.fn(),
  takeOver: vi.fn(),
  handBack: vi.fn(),
  on: vi.fn(() => () => undefined),
  flash: vi.fn(),
}))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return {
    ...actual,
    api: {
      ...actual.api,
      conversations: h.conversations,
      conversation: h.conversation,
      conversationMessages: h.conversationMessages,
      takeOver: h.takeOver,
      handBack: h.handBack,
      whatsappStatus: () => Promise.resolve({ channel: 'whatsapp', status: 'connected' } as WhatsAppStatus),
    },
  }
})

vi.mock('./data', () => ({
  useData: () => ({ bots: [], on: h.on, flash: h.flash }),
}))

vi.mock('./adminMode', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./adminMode')>()
  return { ...actual, useIsAdmin: () => false }
})

vi.mock('./handover', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./handover')>()
  return {
    ...actual,
    useHandoverQueue: () => ({
      ready: true,
      needs: [],
      counts: { needs_human: 0, human: 0, bot: 0 },
      refresh: () => undefined,
    }),
  }
})

const conversation = (id: string, customer: string, state: Conversation['state']): Conversation => ({
  id,
  channel: 'whatsapp',
  customer,
  phone_tail: '1234',
  bot_id: 'bot-1',
  state,
  reason: state === 'needs_human' ? 'asked_human' : '',
  taken_by: state === 'human' ? 'Anda' : '',
  resume_at: 0,
  last_message: `Pesan ${customer}`,
  last_at: 1_700_000_100,
  message_count: 1,
  since: 1_700_000_000,
})

const ani = () => conversation('conv-a', 'Ani', 'needs_human')
const budi = () => conversation('conv-b', 'Budi', 'needs_human')

const page: ConversationPage = {
  items: [ani(), budi()],
  next: null,
  counts: { needs_human: 2, human: 0, bot: 0 },
}

beforeEach(() => {
  h.conversations.mockResolvedValue(page)
  h.conversation.mockImplementation((id: string) => Promise.resolve(id === 'conv-a' ? ani() : budi()))
  h.conversationMessages.mockImplementation((id: string) =>
    Promise.resolve({ items: [{ id: `msg-${id}`, from: 'customer', bot_id: '', text: `Isi ${id}`, at: 1_700_000_100 }], next: null }),
  )
})

describe('Pelanggan actions across conversations', () => {
  it('does not replace a conversation opened while Ambil alih is running', async () => {
    const take = deferred<Conversation>()
    h.takeOver.mockReturnValue(take.promise)
    const { rerender } = render(<Pelanggan id="conv-a" />)
    expect(await screen.findByRole('heading', { level: 2, name: 'Ani' })).toBeTruthy()
    expect(await screen.findByText('Isi conv-a')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Ambil alih' }))

    // The reader opens another conversation while takeover is still on its way.
    rerender(<Pelanggan id="conv-b" />)
    expect(await screen.findByRole('heading', { level: 2, name: 'Budi' })).toBeTruthy()
    expect(await screen.findByText('Isi conv-b')).toBeTruthy()

    await act(async () => {
      take.resolve(conversation('conv-a', 'Ani', 'human'))
      await Promise.resolve()
    })
    await flush()

    // The reply belongs to conv-a; it must not blank out conv-b.
    expect(screen.getByRole('heading', { level: 2, name: 'Budi' })).toBeTruthy()
    expect(screen.getByText('Isi conv-b')).toBeTruthy()
    expect(screen.queryByText('Sedang menyiapkan percakapan pelanggan…')).toBeNull()
  })

  it('does not replace a conversation opened while Kembalikan is running', async () => {
    h.conversation.mockImplementation((id: string) => Promise.resolve(id === 'conv-a' ? conversation('conv-a', 'Ani', 'human') : budi()))
    const back = deferred<Conversation>()
    h.handBack.mockReturnValue(back.promise)
    const { rerender } = render(<Pelanggan id="conv-a" />)
    expect(await screen.findByRole('heading', { level: 2, name: 'Ani' })).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Kembalikan ke pegawai' }))
    fireEvent.click(screen.getByRole('button', { name: 'Kembalikan' }))

    rerender(<Pelanggan id="conv-b" />)
    expect(await screen.findByRole('heading', { level: 2, name: 'Budi' })).toBeTruthy()
    expect(await screen.findByText('Isi conv-b')).toBeTruthy()

    await act(async () => {
      back.resolve(conversation('conv-a', 'Ani', 'bot'))
      await Promise.resolve()
    })
    await flush()

    expect(screen.getByRole('heading', { level: 2, name: 'Budi' })).toBeTruthy()
    expect(screen.getByText('Isi conv-b')).toBeTruthy()
    expect(screen.queryByText('Sedang menyiapkan percakapan pelanggan…')).toBeNull()
  })
})
