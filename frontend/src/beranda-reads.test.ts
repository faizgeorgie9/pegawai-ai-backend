// Beranda's boot-time warm-up must be one request per read: the mounted page asks the same cached keys.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import { readBoard, readConnections, readKb, warmBerandaReads } from './data'
import { clearReads } from './session-cache'

const h = vi.hoisted(() => ({
  board: vi.fn(async () => ({ columns: [] })),
  kb: vi.fn(async () => []),
  connections: vi.fn(async () => []),
}))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return { ...actual, api: { ...actual.api, tasksBoard: h.board, kbItems: h.kb, connections: h.connections } }
})

describe('Beranda reads', () => {
  beforeEach(() => {
    clearReads()
    h.board.mockClear()
    h.kb.mockClear()
    h.connections.mockClear()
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
})
