// Pengaturan > Anggota tim: invites are the only way to add somebody, with their four states. The owner copies the
// link or sends it over WhatsApp.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { WorkspaceInfo, WorkspaceInvite } from './bff'
import MembersSection from './members'

const h = vi.hoisted(() => ({
  workspace: vi.fn(),
  invites: vi.fn(),
  createInvite: vi.fn(),
  cancelInvite: vi.fn(),
  setMemberActive: vi.fn(),
  flash: vi.fn(),
}))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return {
    ...actual,
    api: {
      ...actual.api,
      workspace: h.workspace,
      invites: h.invites,
      createInvite: h.createInvite,
      cancelInvite: h.cancelInvite,
      setMemberActive: h.setMemberActive,
    },
  }
})

vi.mock('./data', () => ({ useData: () => ({ flash: h.flash }) }))

const info: WorkspaceInfo = {
  workspace: { id: 'ws_1', name: 'Colorbox' },
  members: [
    {
      id: 'owner_1', name: 'Hendrawan', email: 'owner@colorbox.co.id', role: 'owner', role_label: 'Pemilik',
      is_owner: true, is_active: true, must_change_password: false, created_at: '2026-01-01T00:00:00+00:00',
    },
    {
      id: 'emp_a', name: 'Siti', email: 'cs@colorbox.co.id', role: 'cs', role_label: 'Karyawan',
      is_owner: false, is_active: true, must_change_password: false, created_at: '2026-01-02T00:00:00+00:00',
    },
  ],
  seats: { used: 2, max: 10, plan: 'Pro', contact: 'admin@pegawai.ai', full: false },
}

const invite = (over: Partial<WorkspaceInvite>): WorkspaceInvite => ({
  id: 'inv_x', email: 'x@colorbox.co.id', role: 'member', role_label: 'Karyawan',
  status: 'waiting', status_label: 'Menunggu', created_at: '2026-12-01T00:00:00+00:00',
  expires_at: '2026-12-15T00:00:00+00:00', joined_name: '', joined_email: '', joined_at: null, ...over,
})

const INVITES = [
  invite({ id: 'inv_1', email: 'menunggu@colorbox.co.id' }),
  invite({
    id: 'inv_2', email: 'cs@colorbox.co.id', status: 'joined', status_label: 'Sudah bergabung',
    joined_name: 'Siti', joined_email: 'cs@colorbox.co.id', joined_at: '2026-12-03T00:00:00+00:00',
  }),
  invite({ id: 'inv_3', email: 'lewat@colorbox.co.id', status: 'expired', status_label: 'Kedaluwarsa' }),
  invite({ id: 'inv_4', email: 'batal@colorbox.co.id', status: 'cancelled', status_label: 'Dibatalkan' }),
]

beforeEach(() => {
  h.workspace.mockResolvedValue(info)
  h.invites.mockResolvedValue(INVITES)
  h.cancelInvite.mockResolvedValue(invite({ id: 'inv_1', status: 'cancelled', status_label: 'Dibatalkan' }))
  h.createInvite.mockResolvedValue({
    invite: invite({ id: 'inv_5', email: 'rina@colorbox.co.id' }),
    token: 'tok-abc',
    seats: { ...info.seats, used: 3, full: true },
  })
})

async function open() {
  render(<MembersSection me="owner_1" />)
  await screen.findByText('Daftar anggota')
}

describe('Pengaturan > Anggota tim: undangan', () => {
  it('lists invites with Menunggu (with expiry), Sudah bergabung, Kedaluwarsa and Dibatalkan', async () => {
    await open()
    expect(screen.getByText('Menunggu')).toBeTruthy()
    expect(screen.getByText('Sudah bergabung')).toBeTruthy()
    expect(screen.getByText('Kedaluwarsa')).toBeTruthy()
    expect(screen.getByText('Dibatalkan')).toBeTruthy()
    expect(screen.getAllByText(/berlaku sampai/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/bergabung/).length).toBeGreaterThan(0)
    expect(screen.getAllByText('Siti').length).toBeGreaterThan(0)
  })

  it('creates a link and offers Salin tautan and Kirim lewat WhatsApp with a written Indonesian message', async () => {
    await open()
    const form = screen.getByRole('form', { name: 'Undang anggota' })
    fireEvent.change(within(form).getByPlaceholderText('nama@perusahaan.com'), { target: { value: 'Rina@Colorbox.co.id' } })
    fireEvent.click(within(form).getByRole('button', { name: 'Buat tautan undangan' }))

    await waitFor(() => expect(h.createInvite).toHaveBeenCalledWith({ email: 'Rina@Colorbox.co.id', role: 'member' }))
    expect(await screen.findByText('Tautan undangan untuk rina@colorbox.co.id')).toBeTruthy()
    const link = screen.getByLabelText('Tautan undangan') as HTMLInputElement
    expect(link.value).toContain('#/undangan/tok-abc')
    expect(screen.getByRole('button', { name: 'Salin tautan' })).toBeTruthy()

    const wa = screen.getByRole('link', { name: 'Kirim lewat WhatsApp' }) as HTMLAnchorElement
    expect(wa.href).toContain('https://wa.me/?text=')
    const text = decodeURIComponent(wa.href.split('text=')[1])
    expect(text).toContain('Anda diundang bergabung ke Colorbox di Pegawai AI')
    expect(text).toContain('#/undangan/tok-abc')
  })

  it('cancels a waiting invite', async () => {
    await open()
    fireEvent.click(screen.getByRole('button', { name: 'Batalkan' }))
    await waitFor(() => expect(h.cancelInvite).toHaveBeenCalledWith('inv_1'))
  })

  it('no longer offers creating an account with a temporary password', async () => {
    await open()
    expect(screen.queryByRole('button', { name: 'Tambah anggota' })).toBeNull()
    expect(screen.queryByText('Kata sandi sementara')).toBeNull()
    expect(screen.queryByRole('form', { name: 'Anggota baru' })).toBeNull()
  })

  it('deactivates a member from the list', async () => {
    await open()
    fireEvent.click(screen.getByRole('button', { name: 'Nonaktifkan' }))
    fireEvent.click(screen.getByRole('button', { name: 'Nonaktifkan' }))
    await waitFor(() => expect(h.setMemberActive).toHaveBeenCalledWith('emp_a', false))
  })
})
