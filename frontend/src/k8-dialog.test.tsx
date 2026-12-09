// K8: hiring a package employee without a complete Profil Bisnis is refused with 409. The dialog must not
// dead-end there: the owner gets a link that opens the Profil Bisnis form.
import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from './bff'
import type * as BffModule from './bff'
import type { Bot, Template } from './bff'
import { Dialogs } from './Dialogs'
import type * as RouterModule from './router'
import { flush } from './test/helpers'

const h = vi.hoisted(() => ({
  templates: vi.fn(),
  businessProfile: vi.fn(),
  createBot: vi.fn(),
  bot: vi.fn(),
  models: vi.fn(),
  updateBot: vi.fn(),
  refreshBots: vi.fn(),
  refreshMe: vi.fn(),
  flash: vi.fn(),
  setDialog: vi.fn(),
  go: vi.fn(),
  dialog: { kind: 'bot' } as { kind: string; bot?: unknown },
  setBot: vi.fn(),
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
      bot: h.bot,
      models: h.models,
      updateBot: h.updateBot,
    },
  }
})

vi.mock('./data', () => ({
  useData: () => ({
    dialog: h.dialog,
    setDialog: h.setDialog,
    bots: [],
    setBot: h.setBot,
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
  default_name: 'Siti',
  name_alternates: ['Putri', 'Rina'],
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
  h.dialog = { kind: 'bot' }
  h.templates.mockResolvedValue([tpl])
  h.models.mockRejectedValue(new Error('offline'))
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


// A package employee's persona belongs to its package: the edit dialog must not offer it, and the save must not
// send it (the BFF refuses that field with 400). A hand-made employee keeps the field.
describe('EditBotDialog persona by employee kind', () => {
  const bot = (template_code: string): Bot =>
    ({ id: 'r1', name: 'Rina', role: 'Layanan pelanggan', team: 'Layanan pelanggan', color: 'sky', builtin: false, template_code, status: 'idle', about: '' }) as unknown as Bot

  function open(b: Bot) {
    h.dialog = { kind: 'edit', bot: b }
    h.bot.mockResolvedValue({
      ...b,
      persona: 'Teks bawaan paket.',
      provider: null,
      model: null,
      effort: null,
      template: b.template_code ? { code: b.template_code } : null,
    })
    h.updateBot.mockImplementation(async (_id: string, patch: Record<string, string>) => ({ ...b, ...patch }))
    render(<Dialogs />)
  }

  it('hides the task field for a package employee and saves only the name', async () => {
    open(bot('CS-01'))
    const name = await screen.findByDisplayValue('Rina')
    expect(screen.queryByText('Tugas dan gaya bicara')).toBeNull()
    expect(screen.getByText('Pegawai dari paket memakai tugas bawaan paketnya. Nama dan warna bisa diubah.')).toBeTruthy()
    fireEvent.change(name, { target: { value: 'Rina Dua' } })
    fireEvent.submit(name.closest('form')!)
    await flush()
    expect(h.updateBot).toHaveBeenCalledWith('r1', { name: 'Rina Dua' })
  })

  it('keeps the task field for an employee made by hand', async () => {
    open(bot(''))
    expect(await screen.findByDisplayValue('Rina')).toBeTruthy()
    expect(screen.getByText('Tugas dan gaya bicara')).toBeTruthy()
  })
})
