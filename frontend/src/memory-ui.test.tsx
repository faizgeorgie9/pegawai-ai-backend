// Ingatan tab: grouping, capacity percent, both delete confirmations, empty state and the
// employee read-only view. Samples mirror the BFF's GET /bots/{id}/memory shape.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as AdminModule from './adminMode'
import type * as BffModule from './bff'
import { ApiError } from './bff'
import type { Bot, MemoryInfo } from './bff'
import { AgentMemory } from './memory-ui'

const h = vi.hoisted(() => ({
  isAdmin: true,
  memory: vi.fn(),
  deleteMemoryItem: vi.fn(),
  clearMemory: vi.fn(),
}))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return {
    ...actual,
    api: { ...actual.api, memory: h.memory, deleteMemoryItem: h.deleteMemoryItem, clearMemory: h.clearMemory },
  }
})

vi.mock('./adminMode', async (importOriginal) => {
  const actual = await importOriginal<typeof AdminModule>()
  return { ...actual, useIsAdmin: () => h.isAdmin }
})

const bot: Bot = {
  id: 'rian',
  name: 'Rian',
  role: 'customer_support',
  team: 'customer_support',
  color: 'teal',
  builtin: true,
  status: 'idle',
  activity: '',
  about: '',
  createdAt: 0,
  deleteError: '',
  model: '',
  provider: '',
  effort: '',
  template_code: '',
}

const filled: MemoryInfo = {
  items: [{ id: 'm-1', text: 'Pelanggan suka warna pastel.' }],
  aboutYou: [{ id: 'u-1', text: 'Panggil pemilik dengan Bu Ratna.' }],
  limit: { used: 600, max: 1000 },
  aboutLimit: { used: 25, max: 100 },
}

const empty: MemoryInfo = {
  items: [],
  aboutYou: [],
  limit: { used: 0, max: 2200 },
  aboutLimit: { used: 0, max: 1375 },
}

const groupOf = (heading: string) => screen.getByRole('heading', { name: heading }).closest('.mem-group') as HTMLElement

beforeEach(() => {
  vi.clearAllMocks()
  h.isAdmin = true
  h.memory.mockResolvedValue(filled)
  h.deleteMemoryItem.mockResolvedValue(undefined)
  h.clearMemory.mockResolvedValue(undefined)
})

describe('Ingatan', () => {
  it('puts each note in its own group and shows that group capacity as a percent', async () => {
    render(<AgentMemory bot={bot} />)
    expect(await screen.findByRole('heading', { name: 'Yang diingat tentang usaha Anda' })).toBeTruthy()

    const about = groupOf('Yang diingat tentang usaha Anda')
    expect(within(about).getByText('Panggil pemilik dengan Bu Ratna.')).toBeTruthy()
    expect(within(about).getByText('Ingatan terisi 25%')).toBeTruthy()
    expect(within(about).queryByText('Pelanggan suka warna pastel.')).toBeNull()

    const work = groupOf('Catatan kerja pegawai')
    expect(within(work).getByText('Pelanggan suka warna pastel.')).toBeTruthy()
    expect(within(work).getByText('Ingatan terisi 60%')).toBeTruthy()
  })

  it('deletes one note only after the row confirmation, then reloads the list', async () => {
    render(<AgentMemory bot={bot} />)
    await screen.findByText('Pelanggan suka warna pastel.')

    fireEvent.click(screen.getByRole('button', { name: 'Hapus catatan: Pelanggan suka warna pastel.' }))
    const work = groupOf('Catatan kerja pegawai')
    expect(within(work).getByText(/Hapus catatan ini\?/)).toBeTruthy()
    expect(h.deleteMemoryItem).not.toHaveBeenCalled()

    h.memory.mockResolvedValueOnce({ ...filled, items: [], limit: { used: 0, max: 1000 } })
    fireEvent.click(screen.getByRole('button', { name: 'Ya, hapus' }))

    await waitFor(() => expect(h.deleteMemoryItem).toHaveBeenCalledWith('rian', 'm-1'))
    await waitFor(() => expect(screen.queryByText('Pelanggan suka warna pastel.')).toBeNull())
    expect(h.memory).toHaveBeenCalledTimes(2)
  })

  it('reloads the list and says the note just changed when the delete hits 409', async () => {
    h.memory.mockReset()
    h.memory.mockResolvedValueOnce(filled).mockResolvedValueOnce({
      ...filled,
      items: [{ id: 'm-2', text: 'Catatan pengganti dari obrolan lain.' }],
      limit: { used: 400, max: 1000 },
    })
    h.deleteMemoryItem.mockRejectedValueOnce(new ApiError('Catatan ini baru saja berubah.', 409))

    render(<AgentMemory bot={bot} />)
    await screen.findByText('Pelanggan suka warna pastel.')
    fireEvent.click(screen.getByRole('button', { name: 'Hapus catatan: Pelanggan suka warna pastel.' }))
    fireEvent.click(screen.getByRole('button', { name: 'Ya, hapus' }))

    expect(await screen.findByText(/Catatan ini baru saja berubah, jadi daftar sudah diperbarui/)).toBeTruthy()
    expect(await screen.findByText('Catatan pengganti dari obrolan lain.')).toBeTruthy()
    expect(h.memory).toHaveBeenCalledTimes(2)
    expect(h.deleteMemoryItem).toHaveBeenCalledWith('rian', 'm-1')
  })

  it('clears everything only after a confirmation that says what happens', async () => {
    render(<AgentMemory bot={bot} />)
    await screen.findByText('Pelanggan suka warna pastel.')

    fireEvent.click(screen.getByRole('button', { name: 'Lupakan semua' }))
    expect(screen.getByText(/Riwayat obrolan dan dokumen di Pengetahuan tidak berubah/)).toBeTruthy()
    expect(screen.getByText(/Tindakan ini tidak bisa dibatalkan/)).toBeTruthy()
    expect(h.clearMemory).not.toHaveBeenCalled()

    h.memory.mockResolvedValueOnce(empty)
    fireEvent.click(screen.getByRole('button', { name: 'Ya, lupakan semua' }))

    await waitFor(() => expect(h.clearMemory).toHaveBeenCalledWith('rian'))
    expect(await screen.findByText('Pegawai belum mengingat apa pun. Ingatan bertambah saat Anda mengobrol.')).toBeTruthy()
    expect(screen.queryByRole('heading', { name: 'Catatan kerja pegawai' })).toBeNull()
  })

  it('shows the empty state with no delete controls when nothing is remembered', async () => {
    h.memory.mockResolvedValueOnce(empty)
    render(<AgentMemory bot={bot} />)

    expect(await screen.findByText('Pegawai belum mengingat apa pun. Ingatan bertambah saat Anda mengobrol.')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Lupakan semua' })).toBeNull()
    expect(screen.queryByRole('button', { name: /Hapus catatan/ })).toBeNull()
  })

  it('is read-only for an employee: no delete button, no clear button', async () => {
    h.isAdmin = false
    render(<AgentMemory bot={bot} />)
    await screen.findByText('Pelanggan suka warna pastel.')

    expect(screen.queryByRole('button', { name: /Hapus/ })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Lupakan semua' })).toBeNull()
    expect(screen.getByText('Hanya Pemilik dan Admin yang bisa menghapus catatan.')).toBeTruthy()
  })
})
