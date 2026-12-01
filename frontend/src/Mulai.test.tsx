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

beforeEach(() => {
  h.businessProfile.mockResolvedValue({ values: {}, fields: [], complete: true })
  h.templates.mockResolvedValue([
    template('rian', 'Rian', 'Copywriting Specialist', 'marketing'),
    template('budi', 'Budi', 'Visual Designer', 'marketing'),
    template('diana', 'Diana', 'Creative Director & QC Auditor', 'marketing'),
    template('siti', 'Siti', 'Frontline Support Specialist', 'customer_support'),
    template('hendra', 'Hendra', 'CS Team Lead & Quality Auditor', 'customer_support'),
  ])
  h.createBot.mockImplementation((b: { name: string; role: string; team: string }) => Promise.resolve(bot(`bot-${b.name}`, b.name, b.role, b.team)))
  h.createGroup.mockImplementation((name: string) => Promise.resolve({ name } as Group))
  h.refreshMe.mockResolvedValue(undefined)
  // The last read fails: GET /bots 502. The employees were already created, so the screen must not hide that.
  h.refreshBots.mockRejectedValue(new Error('GET /bots 502'))
  h.refreshGroups.mockResolvedValue([])
})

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
})
