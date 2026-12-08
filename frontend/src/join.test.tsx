// #/undangan/<token>: the public join page. A live link asks only for a name and a password (the email is
// the invited one, locked); every dead link ends with one calm sentence and the way back to login; an email
// that already has an account is explained and never merged.
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { InvitePreview } from './bff'
import Join from './Join'

const h = vi.hoisted(() => ({
  invitePreview: vi.fn(),
  acceptInvite: vi.fn(),
  onJoined: vi.fn(),
}))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return {
    ...actual,
    api: { ...actual.api, invitePreview: h.invitePreview, acceptInvite: h.acceptInvite },
  }
})

const OK: InvitePreview = {
  ok: true,
  invitation: {
    business: 'Colorbox',
    email: 'rina@colorbox.co.id',
    role: 'member',
    role_label: 'Karyawan',
    expires_at: '2026-12-15T00:00:00+00:00',
    email_taken: false,
  },
}

const renderJoin = () => render(<Join token="tok-1" onJoined={h.onJoined} />)

beforeEach(() => {
  h.invitePreview.mockResolvedValue(OK)
  h.acceptInvite.mockResolvedValue({
    token: 'jwt-baru',
    user: { id: 'user_9', name: 'Rina', email: 'rina@colorbox.co.id', role: 'member', company: 'Colorbox' },
  })
  h.onJoined.mockReset()
})

describe('#/undangan: join page', () => {
  it('names the business and the role, and locks the invited email', async () => {
    renderJoin()
    expect(await screen.findByText('Anda diundang bergabung')).toBeTruthy()
    expect(screen.getByText('Colorbox')).toBeTruthy()
    expect(screen.getByText('Karyawan')).toBeTruthy()
    expect(screen.getByDisplayValue('rina@colorbox.co.id')).toBeTruthy()
  })

  it('creates the invited account and signs it in', async () => {
    renderJoin()
    await screen.findByText('Anda diundang bergabung')
    fireEvent.change(screen.getByPlaceholderText('Nama Anda'), { target: { value: 'Rina' } })
    fireEvent.change(screen.getByPlaceholderText('Minimal 8 karakter'), { target: { value: 'Rahasia123' } })
    fireEvent.click(screen.getByRole('button', { name: 'Gabung dan masuk' }))

    await waitFor(() => expect(h.acceptInvite).toHaveBeenCalledWith('tok-1', 'Rina', 'Rahasia123'))
    await waitFor(() => expect(h.onJoined).toHaveBeenCalledWith(expect.objectContaining({ role: 'member' }), 'jwt-baru'))
  })

  it('refuses a short password before calling the BFF', async () => {
    renderJoin()
    await screen.findByText('Anda diundang bergabung')
    fireEvent.change(screen.getByPlaceholderText('Nama Anda'), { target: { value: 'Rina' } })
    fireEvent.change(screen.getByPlaceholderText('Minimal 8 karakter'), { target: { value: 'pendek7' } })
    fireEvent.click(screen.getByRole('button', { name: 'Gabung dan masuk' }))

    expect((await screen.findByRole('alert')).textContent).toContain('Kata sandi minimal 8 karakter.')
    expect(h.acceptInvite).not.toHaveBeenCalled()
  })

  it('explains a dead link and offers the way back to login', async () => {
    h.invitePreview.mockResolvedValue({
      ok: false,
      reason: 'expired',
      message: 'Tautan undangan sudah kedaluwarsa. Minta tautan baru ke pemilik usaha.',
    })
    renderJoin()
    expect(await screen.findByText('Undangan tidak bisa dipakai')).toBeTruthy()
    expect(screen.getByText('Tautan undangan sudah kedaluwarsa. Minta tautan baru ke pemilik usaha.')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Ke halaman masuk' })).toBeTruthy()
    expect(screen.queryByPlaceholderText('Minimal 8 karakter')).toBeNull()
  })

  it('explains an email that already has an account and does not ask for a new one', async () => {
    h.invitePreview.mockResolvedValue({ ...OK, invitation: { ...OK.invitation!, email_taken: true } })
    renderJoin()
    expect((await screen.findByText(/sudah punya akun/)).textContent).toContain('rina@colorbox.co.id')
    expect(screen.getByText(/Akun tidak bisa digabung otomatis/)).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Masuk dengan akun itu' })).toBeTruthy()
    expect(screen.queryByPlaceholderText('Minimal 8 karakter')).toBeNull()
  })
})
