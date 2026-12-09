// Regression test for the Output page (code review bd17731): re-clicking the active filter is a refresh.
// Before the fix the list was cleared and no request followed, leaving the skeleton on screen forever.
import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { OutputItem, OutputPage } from './bff'
import Output from './Output'
import { flush } from './test/helpers'

const h = vi.hoisted(() => ({ outputs: vi.fn(), artifactBlob: vi.fn() }))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return {
    ...actual,
    api: { ...actual.api, outputs: h.outputs, artifactBlob: h.artifactBlob },
  }
})

vi.mock('./data', () => ({ useData: () => ({ bots: [] }) }))

const item: OutputItem = {
  id: 'out-1',
  name: 'foto.png',
  mime: 'image/png',
  bytes: 1_234,
  url: '',
  bot_id: 'bot-1',
  created_at: 1_700_000_000,
}

const page: OutputPage = {
  items: [item],
  next: null,
  counts: { image: 1, video: 0, audio: 0, document: 0, table: 0 },
}

beforeEach(() => {
  history.replaceState(null, '', '#/output')
  h.outputs.mockResolvedValue(page)
  h.artifactBlob.mockReturnValue(new Promise<Blob>(() => undefined))
})

describe('Output filters', () => {
  it('reloads when the active filter is picked again', async () => {
    render(<Output />)
    expect(await screen.findByText('foto.png')).toBeTruthy()
    expect(screen.getByText('1 hasil')).toBeTruthy()
    expect(h.outputs).toHaveBeenCalledTimes(1)

    // "Semua" is already active; clicking it must fetch again, not clear the grid.
    fireEvent.click(screen.getByRole('button', { pressed: true }))
    await flush()

    expect(h.outputs).toHaveBeenCalledTimes(2)
    expect(screen.getByText('foto.png')).toBeTruthy()
    expect(screen.queryByText('Sedang menyiapkan hasil kerja…')).toBeNull()
  })
})
