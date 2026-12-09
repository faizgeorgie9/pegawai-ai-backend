// Onboarding (#/mulai) reads the sectors from the BFF, pre-ticks each sector's core roles, and
// sends the owner's names and model with every hire. These tests drive that screen with the network stubbed.
import { fireEvent, render, screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { Bot, Group, Me, ModelChoices, Sector, Template } from './bff'
import type * as UiExtra from './ui-extra'
import Mulai from './Mulai'
import { flush } from './test/helpers'

const h = vi.hoisted(() => ({
  start: vi.fn(),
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
      start: h.start,
      businessProfile: h.businessProfile,
      createBot: h.createBot,
      createGroup: h.createGroup,
    },
  }
})

// The picker itself belongs to the model work (one fetch per screen); onboarding is tested through a plain
// select that offers the same choices, including a locked one the owner cannot choose.
const CHOICES: ModelChoices = {
  default_model: 'opencode-go|cepat-1',
  models: [
    { id: 'cepat-1', provider: 'opencode-go', provider_name: 'DeepSeek', brand: 'DeepSeek', model: 'cepat-1', key: 'opencode-go|cepat-1', label: 'Cepat Satu', tier: 'fast', plain: 'Cepat & hemat', allowed: true, locked_reason: '' },
    { id: 'seimbang-1', provider: 'opencode-go', provider_name: 'DeepSeek', brand: 'DeepSeek', model: 'seimbang-1', key: 'opencode-go|seimbang-1', label: 'Seimbang Satu', tier: 'balanced', plain: 'Seimbang', allowed: true, locked_reason: '' },
    { id: 'opus-1', provider: 'anthropic', provider_name: 'Claude', brand: 'Claude', model: 'opus-1', key: 'anthropic|opus-1', label: 'Paling Pintar', tier: 'advanced', plain: 'Paling pintar', allowed: false, locked_reason: 'Tersedia di paket Pro' },
  ],
}
let choices: ModelChoices | null = CHOICES

vi.mock('./ui-extra', async (importOriginal) => {
  const actual = await importOriginal<typeof UiExtra>()
  return {
    ...actual,
    useModelChoices: () => choices,
    ModelPicker: ({ value, onChange, label }: { value: string; onChange: (v: string) => void; label?: string }) => (
      <label>
        <span>{label}</span>
        <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>
          <option value="">Bawaan</option>
          {CHOICES.models.map((m) => (
            <option key={m.key} value={m.key} disabled={!m.allowed}>
              {m.label}
            </option>
          ))}
        </select>
      </label>
    ),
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

const tpl = (code: string, title: string, division: string, defaultName: string, fields: Template['fields'] = []): Template => ({
  id: code,
  kind: 'package',
  name: title,
  role: title,
  team: division,
  color: 'sky',
  description: '',
  code,
  division: { id: division.toLowerCase().replace(/\s+/g, '-'), name: division },
  title,
  summary: `${title} membantu pekerjaan harian.`,
  default_name: defaultName,
  name_alternates: ['Putri', 'Rina'],
  skills: [],
  fields,
  channels: [],
  schedules: [],
  approvals: [],
  human_only: [],
  knowledge: { allowed: [], denied: [] },
  model_tier: 'balanced',
  tools_unavailable: [],
})

const TEMPLATES = [
  tpl('CS-01', 'Layanan pelanggan', 'Layanan Pelanggan', 'Siti', [{ key: 'kanal_pelanggan', label: 'Kanal pelanggan', help: '', default: 'WhatsApp' }]),
  tpl('OPS-01', 'Admin penjualan', 'Operasional Bisnis', 'Fajar'),
  tpl('MKT-01', 'Strategi pemasaran', 'Pemasaran & Penjualan', 'Hendra'),
  tpl('MKT-05', 'Pencari pelanggan', 'Pemasaran & Penjualan', 'Vino'),
]

const FNBS: Sector = {
  id: '02',
  name_id: 'Food & Beverage',
  example_needs_id: 'Rekap penjualan harian multi-outlet; checklist pembukaan outlet; rekrutmen crew.',
  special_boundary_id: 'Klaim gizi hanya dari Knowledge Base resmi; stok fisik dihitung manusia.',
  onboarding_auto_select_roles: ['OPS-01', 'MKT-01', 'CS-01'],
  template_relevance: { sangat_relevan: ['CS-01', 'OPS-01', 'MKT-01'], relevan: [], opsional: ['MKT-05'] },
}
const RETAIL: Sector = {
  id: '01',
  name_id: 'Retail & E-commerce',
  example_needs_id: 'Rekap penjualan per produk.',
  special_boundary_id: '',
  onboarding_auto_select_roles: ['CS-01'],
  template_relevance: { sangat_relevan: ['CS-01'], relevan: ['OPS-01'], opsional: ['MKT-01', 'MKT-05'] },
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
  choices = CHOICES
  vi.stubGlobal('localStorage', memoryStorage())
  history.replaceState(null, '', '/')
  h.businessProfile.mockResolvedValue({ values: {}, fields: [], complete: true })
  h.start.mockResolvedValue({ templates: TEMPLATES, sectors: [RETAIL, FNBS] })
  h.createBot.mockImplementation((b: { name: string; role: string; team: string }) => Promise.resolve(bot(`bot-${b.name}`, b.name, b.role, b.team)))
  h.createGroup.mockImplementation((name: string) => Promise.resolve({ name } as Group))
  h.refreshMe.mockResolvedValue(undefined)
  h.refreshBots.mockResolvedValue([])
  h.refreshGroups.mockResolvedValue([])
})

async function openSector(name: RegExp) {
  render(<Mulai />)
  await flush()
  fireEvent.click(await screen.findByRole('button', { name }))
  fireEvent.click(screen.getByRole('button', { name: 'Lanjut' }))
  await screen.findByRole('heading', { name: /Pegawai yang kami sarankan/ })
}

const sent = () => h.createBot.mock.calls.map((call) => call[0] as { name: string; template: string; model?: string; provider?: string })

describe('Mulai onboarding', () => {
  it('pre-ticks the sector core roles and leaves the optional group unticked', async () => {
    await openSector(/Food & Beverage/)
    for (const title of ['Layanan pelanggan', 'Admin penjualan', 'Strategi pemasaran']) {
      expect((screen.getByRole('checkbox', { name: title }) as HTMLInputElement).checked).toBe(true)
    }
    expect((screen.getByRole('checkbox', { name: 'Pencari pelanggan' }) as HTMLInputElement).checked).toBe(false)
    expect(screen.getByRole('button', { name: 'Buat 3 pegawai' })).toBeTruthy()
  })

  it('lists only roles that can be hired, with their suggested names prefilled', async () => {
    await openSector(/Food & Beverage/)
    expect(screen.queryByText(/Belum tersedia|Segera hadir/)).toBeNull()
    expect((screen.getByLabelText('Nama untuk Layanan pelanggan') as HTMLInputElement).value).toBe('Siti')
    expect((screen.getByLabelText('Nama untuk Admin penjualan') as HTMLInputElement).value).toBe('Fajar')
    // The role stays visible as its own line under the editable name.
    expect(screen.getByText('Admin penjualan')).toBeTruthy()
  })

  it('keeps the sector note and example needs on screen, quietly', async () => {
    await openSector(/Food & Beverage/)
    expect(screen.getByText(/Rekap penjualan harian multi-outlet/)).toBeTruthy()
    expect(screen.getByText(/Klaim gizi hanya dari Knowledge Base resmi/)).toBeTruthy()
  })

  it('folds the optional roles away until asked', async () => {
    await openSector(/Food & Beverage/)
    const more = screen.getByText(/Lihat 1 pilihan lain/)
    fireEvent.click(more)
    expect(screen.getByRole('checkbox', { name: 'Pencari pelanggan' })).toBeTruthy()
  })

  it('sends the plan default model for every hire, and its own model for a row the owner changes', async () => {
    await openSector(/Food & Beverage/)
    fireEvent.change(screen.getByLabelText('Nama untuk Strategi pemasaran'), { target: { value: 'Hendra Pemasaran' } })

    // The one row the owner changes: open its model line, choose another model.
    fireEvent.click(within(screen.getByRole('checkbox', { name: 'Layanan pelanggan' }).closest('li') as HTMLElement).getByRole('button', { name: 'Ubah' }))
    fireEvent.change(screen.getByLabelText('Model untuk Siti'), { target: { value: 'opencode-go|seimbang-1' } })

    fireEvent.click(screen.getByRole('button', { name: 'Buat 3 pegawai' }))
    expect(await screen.findByRole('heading', { name: 'Tim Anda siap' })).toBeTruthy()
    const calls = sent()
    expect(calls.map((c) => c.name)).toEqual(['Siti', 'Fajar', 'Hendra Pemasaran'])
    expect(calls[0]).toMatchObject({ model: 'seimbang-1', provider: 'opencode-go' })
    expect(calls[1]).toMatchObject({ model: 'cepat-1', provider: 'opencode-go' })
    expect(calls[2]).toMatchObject({ model: 'cepat-1', provider: 'opencode-go' })
  })

  it('sends the team model the owner chose once, without touching every row', async () => {
    await openSector(/Food & Beverage/)
    fireEvent.change(screen.getByLabelText('Model AI untuk tim ini'), { target: { value: 'opencode-go|seimbang-1' } })
    fireEvent.click(screen.getByRole('button', { name: 'Buat 3 pegawai' }))
    expect(await screen.findByRole('heading', { name: 'Tim Anda siap' })).toBeTruthy()
    expect(sent().every((c) => c.model === 'seimbang-1' && c.provider === 'opencode-go')).toBe(true)
  })

  it('still creates employees with no model when the model list is unavailable', async () => {
    choices = null
    await openSector(/Food & Beverage/)
    expect(screen.queryByLabelText('Model AI untuk tim ini')).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Buat 3 pegawai' }))
    expect(await screen.findByRole('heading', { name: 'Tim Anda siap' })).toBeTruthy()
    expect(sent().every((c) => c.model === undefined && c.provider === undefined)).toBe(true)
  })

  it('creates only the ticked employees, with the renamed one', async () => {
    await openSector(/Retail & E-commerce/)
    fireEvent.click(screen.getByRole('checkbox', { name: 'Strategi pemasaran' }))
    fireEvent.change(screen.getByLabelText('Nama untuk Layanan pelanggan'), { target: { value: 'Rina Layanan' } })
    fireEvent.click(screen.getByRole('button', { name: 'Buat 2 pegawai' }))

    expect(await screen.findByRole('heading', { name: 'Tim Anda siap' })).toBeTruthy()
    expect(sent().map((c) => c.name)).toEqual(['Rina Layanan', 'Hendra'])
  })

  it('still reaches "Tim Anda siap" when the final refresh fails', async () => {
    h.refreshBots.mockRejectedValue(new Error('GET /bots 502'))
    await openSector(/Food & Beverage/)
    fireEvent.click(screen.getByRole('button', { name: 'Buat 3 pegawai' }))
    expect(await screen.findByRole('heading', { name: 'Tim Anda siap' })).toBeTruthy()
    expect(screen.getByText(/pegawai sudah bekerja untuk Food & Beverage\./)).toBeTruthy()
    expect(h.flash).toHaveBeenCalledWith('3 pegawai siap bekerja')
    expect(h.refreshBots).toHaveBeenCalledTimes(1)
  })

  it('refuses a name without letters or longer than 40 and sends nothing', async () => {
    await openSector(/Food & Beverage/)
    const name = screen.getByLabelText('Nama untuk Admin penjualan')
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

  it('filters the sector cards by name and by their example needs, keeping "Usaha lain" as the way out', async () => {
    render(<Mulai />)
    await flush()
    const search = await screen.findByLabelText('Cari jenis usaha')

    fireEvent.change(search, { target: { value: 'penjualan per produk' } })
    expect(screen.getByRole('button', { name: /Retail & E-commerce/ })).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Food & Beverage/ })).toBeNull()

    fireEvent.change(search, { target: { value: 'laundry' } })
    expect(screen.queryByRole('button', { name: /Retail & E-commerce/ })).toBeNull()
    expect(screen.getByRole('button', { name: /Usaha lain/ })).toBeTruthy()
  })

  it('lets "Usaha lain" pick every role by hand, with nothing ticked', async () => {
    render(<Mulai />)
    await flush()
    fireEvent.click(await screen.findByRole('button', { name: /Usaha lain/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Lanjut' }))
    expect(await screen.findByRole('heading', { name: 'Pilih pegawai sendiri' })).toBeTruthy()

    const boxes = screen.getAllByRole('checkbox') as HTMLInputElement[]
    expect(boxes).toHaveLength(TEMPLATES.length)
    expect(boxes.every((box) => !box.checked)).toBe(true)
    expect(screen.queryByRole('button', { name: /^Buat \d+ pegawai$/ })).toBeNull()

    fireEvent.click(screen.getByRole('checkbox', { name: 'Layanan pelanggan' }))
    fireEvent.click(screen.getByRole('button', { name: 'Buat 1 pegawai' }))
    expect(await screen.findByRole('heading', { name: 'Tim Anda siap' })).toBeTruthy()
    expect(sent().map((c) => c.template)).toEqual(['CS-01'])
    expect(screen.getByText(/pegawai sudah bekerja untuk usaha Anda\./)).toBeTruthy()
  })
})
