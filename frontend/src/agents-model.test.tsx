// FE: "Model AI" on the Pegawai AI list. The owner changes an employee's model from its row (saved with the existing
// PATCH /bots/{id}); a staff account only reads the name. One catalog read serves every row.
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { ArchivedView, Bot, BotDetail, ModelOption, ModelCatalog } from './bff'
import { ApiError } from './bff'
import type * as AdminModule from './adminMode'
import { AgentList } from './Agents'

const h = vi.hoisted(() => ({
  admin: true,
  bots: [] as Bot[],
  models: vi.fn(),
  updateBot: vi.fn(),
  archive: vi.fn(),
  flash: vi.fn(),
  refreshBots: vi.fn(),
  refreshMe: vi.fn(),
  refreshGroups: vi.fn(),
  reload: vi.fn(),
}))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return { ...actual, api: { ...actual.api, models: h.models, updateBot: h.updateBot, archive: h.archive } }
})

vi.mock('./adminMode', async (importOriginal) => {
  const actual = await importOriginal<typeof AdminModule>()
  return { ...actual, useAdminMode: () => h.admin, useIsAdmin: () => h.admin }
})

vi.mock('./data', () => ({
  useData: () => ({
    bots: h.bots,
    loadState: 'ok',
    error: '',
    reload: h.reload,
    flash: h.flash,
    refreshBots: h.refreshBots,
    refreshMe: h.refreshMe,
    refreshGroups: h.refreshGroups,
  }),
}))

const bot = (id: string, name: string, model: string, provider: string): Bot => ({
  id,
  name,
  role: `Peran ${name}`,
  team: 'marketing',
  color: 'slate',
  builtin: false,
  status: 'idle',
  activity: '',
  about: '',
  createdAt: 0,
  deleteError: '',
  model,
  provider,
  effort: '',
  template_code: '',
})

const flash: ModelOption = { provider: 'opencode-zen', brand: 'DeepSeek', logo: 'deepseek', model: 'deepseek-v4.1-flash', key: 'opencode-zen|deepseek-v4.1-flash', name: 'DeepSeek V4.1 Flash', tier: 'fast', allowed: true, locked_reason: '' }
const sonnet: ModelOption = { provider: 'opencode-zen', brand: 'Claude', logo: 'claude', model: 'anthropic/claude-sonnet-5.5', key: 'opencode-zen|anthropic/claude-sonnet-5.5', name: 'Claude Sonnet 5.5', tier: 'balanced', allowed: true, locked_reason: '' }
const opus: ModelOption = { provider: 'opencode-zen', brand: 'Claude', logo: 'claude', model: 'anthropic/claude-opus-5.5', key: 'opencode-zen|anthropic/claude-opus-5.5', name: 'Claude Opus 5.5', tier: 'advanced', allowed: false, locked_reason: 'Tersedia di paket Bisnis' }

const catalog: ModelCatalog = {
  default: { model: 'deepseek-v4.1-flash', provider: 'opencode-go', reasoning_effort: 'medium' },
  plan: { id: 'pro', name: 'Pro', allowed_tiers: ['fast', 'balanced'], default_model: 'opencode-zen|deepseek-v4.1-flash' },
  default_model: 'opencode-zen|deepseek-v4.1-flash',
  models: [flash, sonnet, opus],
  brands: [
    { brand: 'DeepSeek', logo: 'deepseek', recommended: [flash], models: [flash] },
    { brand: 'Claude', logo: 'claude', recommended: [sonnet, opus], models: [sonnet, opus] },
  ],
  providers: [],
}

const emptyArchive: ArchivedView = {
  plan: { id: 'pro', name: 'Pro' },
  usage: { bots: 0, groups: 0, members: 0 },
  limits: { bots: 10, groups: 5, members: 10 },
  can: { bots: true, groups: true, members: true },
  bots: [],
  groups: [],
  members: [],
}

beforeEach(() => {
  vi.clearAllMocks()
  h.admin = true
  h.bots = [bot('rian', 'Rian', 'deepseek-v4.1-flash', 'opencode-zen'), bot('siti', 'Siti', '', '')]
  h.models.mockResolvedValue(catalog)
  h.archive.mockResolvedValue(emptyArchive)
  h.refreshBots.mockResolvedValue([])
  h.updateBot.mockResolvedValue({} as BotDetail)
})

async function chooseClaudeSonnet() {
  fireEvent.click(await screen.findByRole('button', { name: 'Model AI Rian: DeepSeek V4.1 Flash' }))
  fireEvent.click(screen.getByRole('button', { name: 'Claude' }))
  fireEvent.click(screen.getByRole('button', { name: 'Claude Sonnet 5.5' }))
}

describe('Pegawai AI list > Model AI', () => {
  it('the owner sees one picker per employee, and a model saved from the row goes to PATCH /bots/{id}', async () => {
    render(<AgentList />)

    expect(screen.getByRole('columnheader', { name: 'Model AI' })).toBeTruthy()
    await chooseClaudeSonnet()

    // Optimistic: the row reads the new model before the save lands.
    expect(screen.getByRole('button', { name: 'Model AI Rian: Claude Sonnet 5.5' })).toBeTruthy()
    await waitFor(() => expect(h.updateBot).toHaveBeenCalledWith('rian', { provider: 'opencode-zen', model: 'anthropic/claude-sonnet-5.5' }))
    expect(await screen.findByText('Tersimpan')).toBeTruthy()
    expect(h.flash).toHaveBeenCalledWith('Model Rian disimpan')
    expect(h.refreshBots).toHaveBeenCalled()
  })

  it('a refused save goes back to the saved model and says why, in one calm line', async () => {
    h.updateBot.mockRejectedValue(new ApiError('Model itu tidak tersedia di provider yang dipilih', 400))
    render(<AgentList />)

    await chooseClaudeSonnet()

    expect(await screen.findByText('Model itu tidak tersedia di provider yang dipilih')).toBeTruthy()
    await waitFor(() => expect(screen.getByRole('button', { name: 'Model AI Rian: DeepSeek V4.1 Flash' })).toBeTruthy())
    expect(h.flash).not.toHaveBeenCalled()
  })

  it('a staff account reads the model name instead of changing it', async () => {
    h.admin = false
    render(<AgentList />)

    expect(screen.getByRole('columnheader', { name: 'Model AI' })).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Model AI Rian/ })).toBeNull()
    expect(await screen.findByText('DeepSeek V4.1 Flash')).toBeTruthy()
    expect(screen.getByText('Bawaan')).toBeTruthy() // Siti follows the account's default
    expect(h.updateBot).not.toHaveBeenCalled()
  })
})
