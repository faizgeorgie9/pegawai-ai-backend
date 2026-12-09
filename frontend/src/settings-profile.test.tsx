// F1 (final review): the BFF refuses a staff save of Profil Bisnis, so staff must not get a form that can only
// fail. The section and its nav entry are owner/admin-only; a direct link falls back to Umum.
import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type * as AdminModule from './adminMode'
import Settings from './Settings'

const h = vi.hoisted(() => ({
  isAdmin: false,
  aiAccounts: true,
  businessProfile: vi.fn(),
  aiAccountList: vi.fn(),
  saveSettings: vi.fn(),
  flash: vi.fn(),
}))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return { ...actual, api: { ...actual.api, businessProfile: h.businessProfile, aiAccounts: h.aiAccountList } }
})

vi.mock('./adminMode', async (importOriginal) => {
  const actual = await importOriginal<typeof AdminModule>()
  return { ...actual, useIsAdmin: () => h.isAdmin, useAdminMode: () => h.isAdmin }
})

vi.mock('./data', () => ({
  useData: () => ({
    settings: { company_name: 'Colorbox', timezone: 'Asia/Jakarta', notify: { done: true, input: true, failed: true } },
    saveSettings: h.saveSettings,
    flash: h.flash,
  }),
}))

vi.mock('./features', () => ({
  useFeatures: () => ({ ready: true, output: false, pelanggan: false, aiAccounts: h.aiAccounts, telegram: false, skillFiles: false, social: false }),
}))

beforeEach(() => {
  vi.clearAllMocks()
  h.aiAccounts = true
  h.aiAccountList.mockResolvedValue({ providers: [], unavailable: [] })
  h.businessProfile.mockResolvedValue({
    values: {},
    fields: [{ key: 'brand_name', label: 'Nama usaha', help: '', required: true, default: '' }],
    complete: false,
  })
})

describe('Pengaturan > Bisnis', () => {
  it('is not offered to staff: no nav entry, no form, and no read it cannot save', async () => {
    h.isAdmin = false
    render(<Settings section="profil-bisnis" />)

    expect(screen.getByRole('heading', { name: 'Akun' })).toBeTruthy()
    expect(screen.queryByRole('link', { name: 'Bisnis' })).toBeNull()
    expect(screen.queryByRole('heading', { name: 'Profil Bisnis' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Simpan Profil Bisnis' })).toBeNull()
    expect(h.businessProfile).not.toHaveBeenCalled()
  })

  it('stays available to the owner/admin with its save button', async () => {
    h.isAdmin = true
    render(<Settings section="profil-bisnis" />)

    expect(await screen.findByRole('heading', { name: 'Profil Bisnis' })).toBeTruthy()
    expect(await screen.findByRole('button', { name: 'Simpan Profil Bisnis' })).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Bisnis' })).toBeTruthy()
  })
})

describe('Pengaturan > Kunci layanan AI', () => {
  it('is the owner’s section, with the plain intro, and reads the keys it can save', async () => {
    h.isAdmin = true
    h.aiAccounts = true
    render(<Settings section="akun-ai" />)

    expect(screen.getByRole('link', { name: 'Kunci layanan AI' })).toBeTruthy()
    expect(await screen.findByRole('heading', { name: 'Kunci layanan AI' })).toBeTruthy()
    expect(screen.getByText(/Opsional\. Pakai akun AI milik usaha Anda sendiri\./)).toBeTruthy()
    expect(h.aiAccountList).toHaveBeenCalled()
  })

  it('is not offered to staff, and reads nothing for them', async () => {
    h.isAdmin = false
    render(<Settings section="akun-ai" />)

    expect(screen.getByRole('heading', { name: 'Akun' })).toBeTruthy()
    expect(screen.queryByRole('link', { name: 'Kunci layanan AI' })).toBeNull()
    expect(screen.queryByText(/Opsional\. Pakai akun AI milik usaha Anda sendiri\./)).toBeNull()
    expect(h.aiAccountList).not.toHaveBeenCalled()
  })

  it('is hidden when the BFF does not serve keys', () => {
    h.isAdmin = true
    h.aiAccounts = false
    render(<Settings section="akun-ai" />)

    expect(screen.getByRole('heading', { name: 'Bisnis' })).toBeTruthy()
    expect(screen.queryByRole('link', { name: 'Kunci layanan AI' })).toBeNull()
    expect(h.aiAccountList).not.toHaveBeenCalled()
  })
})
