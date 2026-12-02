// K8: hiring a package employee without a complete Profil Bisnis is refused with 409. The dialog must not
// dead-end there: the owner gets a link that opens the Profil Bisnis form.
import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from './bff'
import type * as BffModule from './bff'
import type { Template } from './bff'
import { Dialogs } from './Dialogs'
import type * as RouterModule from './router'
import { flush } from './test/helpers'

const h = vi.hoisted(() => ({
  templates: vi.fn(),
  businessProfile: vi.fn(),
  createBot: vi.fn(),
  refreshBots: vi.fn(),
  refreshMe: vi.fn(),
  flash: vi.fn(),
  setDialog: vi.fn(),
  go: vi.fn(),
}))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return {
    ...actual,
    api: {
      ...actual.api,
      templates: h.templates,
      businessProfile: h.businessProfile,
      createBot: h.createBot,
    },
  }
})

vi.mock('./data', () => ({
  useData: () => ({
    dialog: { kind: 'bot' },
    setDialog: h.setDialog,
    bots: [],
    refreshBots: h.refreshBots,
    refreshMe: h.refreshMe,
    flash: h.flash,
  }),
}))

vi.mock('./router', async (importOriginal) => {
  const actual = await importOriginal<typeof RouterModule>()
  return { ...actual, go: h.go }
})

const tpl: Template = {
  id: 'CS-01',
  kind: 'package',
  name: 'Layanan pelanggan',
  role: 'Layanan pelanggan',
  team: 'Layanan pelanggan',
  color: 'sky',
  description: '',
  code: 'CS-01',
  division: { id: 'layanan-pelanggan', name: 'Layanan pelanggan' },
  title: 'Layanan pelanggan',
  summary: 'Menjawab pertanyaan pelanggan lewat WhatsApp.',
  skills: [{ name: 'customer-inquiry-answer', title: 'Jawab pertanyaan pelanggan', description: '' }],
  fields: [{ key: 'kanal_pelanggan', label: 'Kanal pelanggan', help: '', default: 'WhatsApp' }],
  channels: ['whatsapp'],
  schedules: [],
  approvals: [],
  human_only: [],
  knowledge: { allowed: [], denied: [] },
  model_tier: 'balanced',
  tools_unavailable: [],
}

beforeEach(() => {
  vi.clearAllMocks()
  h.templates.mockResolvedValue([tpl])
  h.businessProfile.mockResolvedValue({ values: {}, fields: [], complete: false })
  h.createBot.mockRejectedValue(new ApiError('Lengkapi Profil Bisnis dulu.', 409))
  h.refreshBots.mockResolvedValue([])
  h.refreshMe.mockResolvedValue(undefined)
})

const sent = () => h.createBot.mock.calls[0][0] as { values?: Record<string, string> }

describe('BotDialog package employee', () => {
  it('shows the Profil Bisnis link after the BFF answers 409', async () => {
    render(<Dialogs />)
    const card = await screen.findByRole('button', { name: /Layanan pelanggan/ })
    fireEvent.click(card)

    const name = await screen.findByPlaceholderText('Nama pegawai baru')
    fireEvent.change(name, { target: { value: 'Rina' } })
    const submit = screen.getByRole('button', { name: 'Buat pegawai' })
    fireEvent.submit(submit.closest('form')!)
    await flush()

    expect(h.createBot).toHaveBeenCalledWith(expect.objectContaining({ name: 'Rina', template: 'CS-01' }))
    // The untouched role field stays out of the request; the BFF applies its own raw default.
    expect(sent().values).toBeUndefined()
    const links = await screen.findAllByRole('link', { name: 'Isi Profil Bisnis dulu' })
    expect(links.length).toBeGreaterThan(0)
    expect(links[0].getAttribute('href')).toBe('#/pengaturan/profil-bisnis')
  })

  it('shows a role-field default as placeholder text and sends only the value the owner edited', async () => {
    render(<Dialogs />)
    fireEvent.click(await screen.findByRole('button', { name: /Layanan pelanggan/ }))

    const field = (await screen.findByPlaceholderText('WhatsApp')) as HTMLInputElement
    expect(field.value).toBe('')

    fireEvent.change(await screen.findByPlaceholderText('Nama pegawai baru'), { target: { value: 'Rina' } })
    fireEvent.change(field, { target: { value: 'Instagram' } })
    fireEvent.submit(screen.getByRole('button', { name: 'Buat pegawai' }).closest('form')!)
    await flush()

    expect(sent().values).toEqual({ kanal_pelanggan: 'Instagram' })
  })
})
