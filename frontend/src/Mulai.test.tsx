// Regression test for MULAI-01 (code review bd17731): a failed final refresh must not strand onboarding on
// the progress step. The employees exist, so the screen must still reach "Tim Anda siap" with its next steps.
import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { Bot, Group, Me, Template } from './bff'
import Mulai from './Mulai'
import { flush } from './test/helpers'

const h = vi.hoisted(() => ({
  templates: vi.fn(),
  businessProfile: vi.fn(),
  createBot: vi.fn(),
  createGroup: vi.fn(),
  refreshBots: vi.fn(),
  refreshGroups: vi.fn(),
  refreshMe: vi.fn(),
  flash: vi.fn(),
  setDialog: vi.fn(),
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
      createGroup: h.createGroup,
    },
  }
})

vi.mock('./data', () => ({
  useData: () => ({
    bots: [] as Bot[],
    me: { limits: { max_bots: 10 } } as unknown as Me,
    settings: { company_name: 'Colorbox', language: 'id', timezone: 'Asia/Jakarta', notify: { done: true, failed: true, input: true } },
    setDialog: h.setDialog,
    flash: h.flash,
    refreshBots: h.refreshBots,
    refreshGroups: h.refreshGroups,
    refreshMe: h.refreshMe,
  }),
}))

const template = (id: string, name: string, role: string, team: string): Template => ({
  id,
  kind: 'builtin',
  name,
  role,
  team,
  color: 'amber',
  description: '',
  code: id,
  division: null,
  title: role,
  summary: '',
  skills: [],
  fields: [],
  channels: [],
  schedules: [],
  approvals: [],
  human_only: [],
  knowledge: { allowed: [], denied: [] },
  model_tier: '',
  tools_unavailable: [],
})

const packageTemplate: Template = {
  ...template('CS-01', 'Layanan pelanggan', 'Layanan pelanggan', 'Layanan Pelanggan'),
  kind: 'package',
  code: 'CS-01',
  division: { id: 'layanan-pelanggan', name: 'Layanan pelanggan' },
  title: 'Layanan pelanggan',
  fields: [{ key: 'kanal_pelanggan', label: 'Kanal pelanggan', help: '', default: 'WhatsApp' }],
}

const bot = (id: string, name: string, role: string, team: string): Bot => ({
  id,
  name,
  role,
  team,
  color: 'amber',
  builtin: false,
  status: 'idle',
  activity: '',
  about: '',
  createdAt: 1_700_000_000,
  deleteError: '',
  model: '',
  provider: '',
  effort: '',
  template_code: '',
})

// Node 26's global shadows jsdom's storage; the components read the bare global, so give it a real one.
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

// The auto-start flag is keyed by the session token's subject; a throwaway JWT is enough for a UI preference.
const tokenFor = (sub: string) => `h.${btoa(JSON.stringify({ sub })).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')}.s`

beforeEach(() => {
  vi.clearAllMocks()
  vi.stubGlobal('localStorage', memoryStorage())
  history.replaceState(null, '', '/')
  h.businessProfile.mockResolvedValue({ values: {}, fields: [], complete: true })
  h.templates.mockResolvedValue([
    template('rian', 'Rian', 'Copywriting Specialist', 'marketing'),
    template('budi', 'Budi', 'Visual Designer', 'marketing'),
    template('diana', 'Diana', 'Creative Director & QC Auditor', 'marketing'),
    template('siti', 'Siti', 'Frontline Support Specialist', 'customer_support'),
    template('hendra', 'Hendra', 'CS Team Lead & Quality Auditor', 'customer_support'),
    packageTemplate,
  ])
  h.createBot.mockImplementation((b: { name: string; role: string; team: string }) => Promise.resolve(bot(`bot-${b.name}`, b.name, b.role, b.team)))
  h.createGroup.mockImplementation((name: string) => Promise.resolve({ name } as Group))
  h.refreshMe.mockResolvedValue(undefined)
  // The last read fails: GET /bots 502. The employees were already created, so the screen must not hide that.
  h.refreshBots.mockRejectedValue(new Error('GET /bots 502'))
  h.refreshGroups.mockResolvedValue([])
})

async function choosePackageEmployee() {
  render(<Mulai />)
  await flush()

  fireEvent.click(screen.getByRole('button', { name: /Fashion dan pakaian/ }))
  fireEvent.click(screen.getByRole('button', { name: 'Lanjut' }))

  const cs = await screen.findByRole('checkbox', { name: /^Layanan pelanggan/ })
  for (const name of [/^Penulis naskah dan caption/, /^Perancang visual/, /^Penjawab pelanggan/]) {
    const box = screen.getByRole('checkbox', { name }) as HTMLInputElement
    if (box.checked) fireEvent.click(box)
  }
  fireEvent.click(cs)
  fireEvent.change(screen.getByLabelText('Nama untuk Layanan pelanggan'), { target: { value: 'Rina' } })
}

describe('Mulai onboarding', () => {
  it('still reaches "Tim Anda siap" when the final refresh fails', async () => {
    render(<Mulai />)
    await flush()

    fireEvent.click(screen.getByRole('button', { name: /Fashion dan pakaian/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Lanjut' }))

    // Three suggested employees are ticked for this industry (Rian, Budi, Siti).
    const create = await screen.findByRole('button', { name: 'Buat 3 pegawai' })
    fireEvent.click(create)

    expect(await screen.findByRole('heading', { name: 'Tim Anda siap' })).toBeTruthy()
    expect(screen.getByText('3 pegawai sudah bekerja untuk Fashion dan pakaian.')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Isi pengetahuan bisnis' })).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Ke Beranda' })).toBeTruthy()
    expect(h.flash).toHaveBeenCalledWith('3 pegawai siap bekerja')
    expect(h.createBot).toHaveBeenCalledTimes(3)
    expect(h.refreshBots).toHaveBeenCalledTimes(1)
  })

  it('leaves an untouched package role field out of the request so the BFF applies its own default', async () => {
    await choosePackageEmployee()
    const field = (await screen.findByPlaceholderText('WhatsApp')) as HTMLInputElement
    expect(field.value).toBe('')

    fireEvent.click(screen.getByRole('button', { name: 'Buat 1 pegawai' }))
    expect(await screen.findByRole('heading', { name: 'Tim Anda siap' })).toBeTruthy()
    expect((h.createBot.mock.calls[0][0] as { values?: Record<string, string> }).values).toBeUndefined()
  })

  it('sends only the package role field the owner edited', async () => {
    await choosePackageEmployee()
    fireEvent.change(await screen.findByPlaceholderText('WhatsApp'), { target: { value: 'Instagram' } })

    fireEvent.click(screen.getByRole('button', { name: 'Buat 1 pegawai' }))
    expect(await screen.findByRole('heading', { name: 'Tim Anda siap' })).toBeTruthy()
    expect((h.createBot.mock.calls[0][0] as { values?: Record<string, string> }).values).toEqual({ kanal_pelanggan: 'Instagram' })
  })

  it('creates only the ticked employees, with the renamed one', async () => {
    render(<Mulai />)
    await flush()

    fireEvent.click(screen.getByRole('button', { name: /Fashion dan pakaian/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Lanjut' }))

    fireEvent.click(await screen.findByRole('checkbox', { name: /^Penulis naskah dan caption/ }))
    fireEvent.change(screen.getByLabelText('Nama untuk Perancang visual'), { target: { value: 'Rina Visual' } })
    fireEvent.click(screen.getByRole('button', { name: 'Buat 2 pegawai' }))

    expect(await screen.findByRole('heading', { name: 'Tim Anda siap' })).toBeTruthy()
    expect(h.createBot.mock.calls.map((call) => (call[0] as { name: string }).name)).toEqual(['Rina Visual', 'Siti'])
  })

  it('refuses a name without letters or longer than 40 and sends nothing', async () => {
    render(<Mulai />)
    await flush()

    fireEvent.click(screen.getByRole('button', { name: /Fashion dan pakaian/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Lanjut' }))
    const name = await screen.findByLabelText('Nama untuk Penulis naskah dan caption')

    fireEvent.change(name, { target: { value: '123' } })
    fireEvent.click(screen.getByRole('button', { name: 'Buat 3 pegawai' }))
    expect(await screen.findByText('Nama harus memuat huruf.')).toBeTruthy()

    fireEvent.change(name, { target: { value: 'A'.repeat(41) } })
    fireEvent.click(screen.getByRole('button', { name: 'Buat 3 pegawai' }))
    expect(await screen.findByText('Nama maksimal 40 karakter.')).toBeTruthy()
    expect(h.createBot).not.toHaveBeenCalled()
  })

  it('remembers "Lewati, saya tambah sendiri" for this account', async () => {
    localStorage.setItem('pegawai_ai_token', tokenFor('u7'))
    render(<Mulai />)
    await flush()

    const skip = screen.getByRole('link', { name: 'Lewati, saya tambah sendiri' })
    expect(skip.getAttribute('href')).toBe('#/')
    fireEvent.click(skip)
    expect(localStorage.getItem('pegawai.mulai.selesai.u7')).toBe('1')
  })
})
