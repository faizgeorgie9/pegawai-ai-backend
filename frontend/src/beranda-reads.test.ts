// Beranda's boot-time warm-up must be one request per read: the mounted page asks the same cached keys.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import { readActiveRuns, readBoard, readBots, readConnections, readGroups, readKb, readMe, readSettings, seedWorkspaceReads, warmBerandaReads, warmSessionReads } from './data'
import { clearReads } from './session-cache'

const h = vi.hoisted(() => ({
  board: vi.fn(async () => ({ columns: [] })),
  kb: vi.fn(async () => []),
  connections: vi.fn(async () => []),
  me: vi.fn(async () => ({ user: { id: 'u1' } })),
  bots: vi.fn(async () => []),
  groups: vi.fn(async () => []),
  runs: vi.fn(async () => []),
}))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return {
    ...actual,
    api: {
      ...actual.api,
      tasksBoard: h.board,
      kbItems: h.kb,
      connections: h.connections,
      me: h.me as unknown as typeof actual.api.me,
      bots: h.bots,
      groups: h.groups,
      runs: h.runs,
    },
  }
})

describe('Beranda reads', () => {
  beforeEach(() => {
    clearReads()
    h.board.mockClear()
    h.kb.mockClear()
    h.connections.mockClear()
    h.me.mockClear()
    h.bots.mockClear()
    h.groups.mockClear()
    h.runs.mockClear()
  })

  it('warms the three reads once and the page consumes the same promises', async () => {
    warmBerandaReads()
    warmBerandaReads() // a second call (a remount, a retry) must not start another request
    const [board, kb, connections] = await Promise.all([readBoard(), readKb(), readConnections()])
    expect(board).toEqual({ columns: [] })
    expect(kb).toEqual([])
    expect(connections).toEqual([])
    expect(h.board).toHaveBeenCalledTimes(1)
    expect(h.kb).toHaveBeenCalledTimes(1)
    expect(h.connections).toHaveBeenCalledTimes(1)
  })

  it('starts over after the session that read them ended', async () => {
    warmBerandaReads()
    await readBoard()
    clearReads()
    await readBoard()
    expect(h.board).toHaveBeenCalledTimes(2)
  })

  it('warms core session reads once and shares in-flight promises with DataProvider', async () => {
    warmSessionReads()
    warmSessionReads()
    await Promise.all([readMe(), readBots(), readGroups(), readActiveRuns()])
    expect(h.me).toHaveBeenCalledTimes(1)
    expect(h.bots).toHaveBeenCalledTimes(1)
    expect(h.groups).toHaveBeenCalledTimes(1)
    expect(h.runs).toHaveBeenCalledTimes(1)

    clearReads()
    await readMe()
    expect(h.me).toHaveBeenCalledTimes(2)
  })

  it('seeds workspace reads from bootstrap without firing extra HTTP calls', async () => {
    seedWorkspaceReads({
      ok: true,
      user: { id: 'u1', name: 'Owner', email: 'o@x.id', role: 'owner', company: 'X' },
      me: {
        user: { id: 'u1', name: 'Owner', email: 'o@x.id', role: 'owner', can_manage: true, workspace_id: 'ws1', workspace_name: 'X', colorbox: false, platform_admin: false },
        plan: { id: 'pro', name: 'Pro' },
        limits: { max_bots: 5, max_groups: 3, max_seats: 10, max_concurrent_runs: 2, group_send_token_budget: 0, monthly_usd: null, allowed_model_tiers: ['fast'] },
        seats: { used: 1, max: 10, plan: 'Pro', contact: '', full: false },
        usage: { tokens_month: 0, bots: 0, groups: 0, active_runs: 0, members: 1, period_end: '', cost: { usd: '0', label: '$0' }, limit: null, remaining: null, percent: null, state: 'normal', basis: 'measured', storage: null },
      },
      bots: [],
      groups: [],
      runs: [],
      settings: { company_name: 'X', language: 'id', timezone: 'Asia/Jakarta', notify: { done: true, failed: true, input: true } },
    })
    await Promise.all([readMe(), readBots(), readGroups(), readActiveRuns(), readSettings()])
    expect(h.me).not.toHaveBeenCalled()
    expect(h.bots).not.toHaveBeenCalled()
    expect(h.groups).not.toHaveBeenCalled()
    expect(h.runs).not.toHaveBeenCalled()

    clearReads()
    await readMe()
    expect(h.me).toHaveBeenCalledTimes(1)
  })
})
