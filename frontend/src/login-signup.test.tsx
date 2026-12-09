// Daftar (signup): name, business, email, password of at least 8 characters, and a plan chosen from the
// cards the BFF serves. The screen may not send a signup without a plan, and a refused signup shows the
// BFF's plain sentence.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { Plan } from './bff'
import { ApiError } from './bff'
import { LoginModal } from './LoginModal'

const h = vi.hoisted(() => ({
  plans: vi.fn(),
  register: vi.fn(),
  login: vi.fn(),
  onSuccess: vi.fn(),
}))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return {
    ...actual,
    api: {
      ...actual.api,
      plans: h.plans,
      auth: { ...actual.api.auth, register: h.register, login: h.login },
    },
  }
})

const plan = (id: string, name: string, bots: number, groups: number): Plan => ({
  id,
  name,
  price: '',
  max_bots: bots,
  max_groups: groups,
  max_concurrent_runs: 1,
  group_send_token_budget: null,
  monthly_usd: null,
  max_seats: bots,
})

const PLANS = [plan('starter', 'Starter', 3, 1), plan('pro', 'Pro', 10, 5), plan('bisnis', 'Bisnis', 30, 20)]

async function openSignup() {
  render(<LoginModal onSuccess={h.onSuccess} />)
  fireEvent.click(screen.getByRole('button', { name: 'Daftar' }))
  await screen.findByText('Starter')
}

beforeEach(() => {
  h.plans.mockResolvedValue(PLANS)
  h.register.mockResolvedValue({
    token: 'jwt-baru',
    user: { id: 'user_1', name: 'Rina', email: 'rina@contoh.id', role: 'owner', company: 'Toko Rina', plan_id: 'pro' },
  })
  h.onSuccess.mockReset()
})

describe('Daftar (signup)', () => {
  it('asks for the business name, a password of 8 characters, and a plan before sending anything', async () => {
    await openSignup()
    const submit = screen.getByRole('button', { name: 'Daftar dan masuk' })

    fireEvent.click(submit)
    expect((await screen.findByRole('alert')).textContent).toContain('Isi nama lengkap Anda.')

    fireEvent.change(screen.getByPlaceholderText('Nama Anda'), { target: { value: 'Rina' } })
    fireEvent.click(submit)
    expect(screen.getByRole('alert').textContent).toContain('Isi nama usaha Anda.')

    fireEvent.change(screen.getByPlaceholderText('Nama usaha Anda'), { target: { value: 'Toko Rina' } })
    fireEvent.change(screen.getByPlaceholderText('nama@perusahaan.com'), { target: { value: 'rina@contoh.id' } })
    fireEvent.change(screen.getByPlaceholderText('Minimal 8 karakter'), { target: { value: 'pendek7' } })
    fireEvent.click(submit)
    expect(screen.getByRole('alert').textContent).toContain('Kata sandi minimal 8 karakter.')
    expect(h.register).not.toHaveBeenCalled()
  })

  it('sends the chosen plan and the business name, and signs the new owner in', async () => {
    await openSignup()
    fireEvent.change(screen.getByPlaceholderText('Nama Anda'), { target: { value: 'Rina' } })
    fireEvent.change(screen.getByPlaceholderText('Nama usaha Anda'), { target: { value: 'Toko Rina' } })
    fireEvent.change(screen.getByPlaceholderText('nama@perusahaan.com'), { target: { value: 'rina@contoh.id' } })
    fireEvent.change(screen.getByPlaceholderText('Minimal 8 karakter'), { target: { value: 'Rahasia123' } })
    fireEvent.click(screen.getByRole('radio', { name: /Pro/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Daftar dan masuk' }))

    await waitFor(() =>
      expect(h.register).toHaveBeenCalledWith('Rina', 'rina@contoh.id', 'Rahasia123', 'Toko Rina', 'pro'),
    )
    await waitFor(() => expect(h.onSuccess).toHaveBeenCalledWith(expect.objectContaining({ role: 'owner' }), 'jwt-baru'))
  })

  it('shows the plan limits as cards and tells employees they need an invite, not an account', async () => {
    await openSignup()
    const plans = screen.getByRole('radiogroup', { name: 'Pilih paket' })
    expect(within(plans).getAllByRole('radio')).toHaveLength(3)
    expect(within(plans).getAllByText(/pegawai AI/)).toHaveLength(3)
    expect(within(plans).getAllByText(/kursi/)).toHaveLength(3)
    expect(
      screen.getByText('Karyawan? Tidak perlu daftar. Minta pemilik usaha mengirim tautan undangan.'),
    ).toBeTruthy()
  })

  it('shows a duplicate-email refusal from the BFF as it is', async () => {
    h.register.mockRejectedValue(new ApiError('Email ini sudah punya akun. Silakan masuk, atau pakai email lain.', 400))
    await openSignup()
    fireEvent.change(screen.getByPlaceholderText('Nama Anda'), { target: { value: 'Rina' } })
    fireEvent.change(screen.getByPlaceholderText('Nama usaha Anda'), { target: { value: 'Toko Rina' } })
    fireEvent.change(screen.getByPlaceholderText('nama@perusahaan.com'), { target: { value: 'rina@contoh.id' } })
    fireEvent.change(screen.getByPlaceholderText('Minimal 8 karakter'), { target: { value: 'Rahasia123' } })
    fireEvent.click(screen.getByRole('button', { name: 'Daftar dan masuk' }))

    expect((await screen.findByRole('alert')).textContent).toContain('Email ini sudah punya akun.')
    expect(h.onSuccess).not.toHaveBeenCalled()
  })
})
