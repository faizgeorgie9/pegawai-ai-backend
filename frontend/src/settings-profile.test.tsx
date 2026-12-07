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

describe('Pengaturan > Profil Bisnis', () => {
  it('is not offered to staff: no nav entry, no form, and no read it cannot save', async () => {
    h.isAdmin = false
    render(<Settings section="profil-bisnis" />)

    expect(screen.getByRole('heading', { name: 'Umum' })).toBeTruthy()
    expect(screen.queryByRole('link', { name: 'Profil Bisnis' })).toBeNull()
    expect(screen.queryByRole('heading', { name: 'Profil Bisnis' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Simpan Profil Bisnis' })).toBeNull()
    expect(h.businessProfile).not.toHaveBeenCalled()
  })

  it('stays available to the owner/admin with its save button', async () => {
    h.isAdmin = true
    render(<Settings section="profil-bisnis" />)

    expect(await screen.findByRole('heading', { name: 'Profil Bisnis' })).toBeTruthy()
    expect(await screen.findByRole('button', { name: 'Simpan Profil Bisnis' })).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Profil Bisnis' })).toBeTruthy()
  })
})

describe('Pengaturan > Akun AI', () => {
  it('is not offered to staff: a direct link falls back to Umum and never reads the accounts', async () => {
    h.isAdmin = false
    h.aiAccounts = true
    render(<Settings section="akun-ai" />)

    expect(screen.getByRole('heading', { name: 'Umum' })).toBeTruthy()
    expect(screen.queryByRole('heading', { name: 'Akun AI' })).toBeNull()
    expect(screen.queryByRole('link', { name: 'Akun AI' })).toBeNull()
    expect(h.aiAccountList).not.toHaveBeenCalled()
  })

  it('opens for the owner/admin when the backend serves it', async () => {
    h.isAdmin = true
    h.aiAccounts = true
    render(<Settings section="akun-ai" />)

    expect(await screen.findByRole('heading', { name: 'Akun AI' })).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Akun AI' })).toBeTruthy()
    expect(h.aiAccountList).toHaveBeenCalled()
  })
})
