// K8 Profil Bisnis: required fields first, a clear message in Indonesian, and the 500-character limit the
// BFF also enforces. Pure validation is tested directly; the form proves it saves what the owner typed.
import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { BusinessProfile, BusinessProfileField } from './bff'
import { BusinessProfileForm, validateProfile } from './business-profile'
import { flush } from './test/helpers'

const h = vi.hoisted(() => ({
  businessProfile: vi.fn(),
  saveBusinessProfile: vi.fn(),
}))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return {
    ...actual,
    api: { ...actual.api, businessProfile: h.businessProfile, saveBusinessProfile: h.saveBusinessProfile },
  }
})

const fields: BusinessProfileField[] = [
  { key: 'brand_name', label: 'Nama usaha', help: '', required: true, default: '' },
  { key: 'industry', label: 'Jenis usaha', help: '', required: true, default: '' },
  { key: 'tone_preference', label: 'Gaya bicara', help: '', required: false, default: 'Sopan' },
]

const profile = (values: Record<string, string>, complete: boolean): BusinessProfile => ({ values, fields, complete })

describe('validateProfile', () => {
  it('asks for every required field that is empty and leaves the optional ones alone', () => {
    const errs = validateProfile({ brand_name: '  ', industry: 'Kafe', tone_preference: '' }, fields)
    expect(errs).toEqual({ brand_name: 'Nama usaha wajib diisi.' })
  })

  it('rejects a value longer than 500 characters', () => {
    const errs = validateProfile({ brand_name: 'Toko', industry: 'Fashion', tone_preference: 'a'.repeat(501) }, fields)
    expect(errs).toEqual({ tone_preference: 'Gaya bicara maksimal 500 karakter.' })
  })

  it('accepts a complete profile', () => {
    expect(validateProfile({ brand_name: 'Toko', industry: 'Fashion', tone_preference: 'Sopan' }, fields)).toEqual({})
  })
})

describe('BusinessProfileForm', () => {
  beforeEach(() => {
    h.businessProfile.mockResolvedValue(profile({ brand_name: '', industry: '', tone_preference: 'Sopan' }, false))
    h.saveBusinessProfile.mockResolvedValue(profile({ brand_name: 'Colorbox', industry: 'Fashion', tone_preference: 'Sopan' }, true))
  })

  it('shows the missing required fields after a save attempt and then sends the filled values', async () => {
    render(<BusinessProfileForm />)
    const save = await screen.findByRole('button', { name: 'Simpan Profil Bisnis' })
    expect((screen.getByLabelText(/Nama usaha/) as HTMLInputElement).value).toBe('')

    fireEvent.submit(save.closest('form')!)
    expect(await screen.findByText('Nama usaha wajib diisi.')).toBeTruthy()
    expect(h.saveBusinessProfile).not.toHaveBeenCalled()

    fireEvent.change(screen.getByLabelText(/Nama usaha/), { target: { value: 'Colorbox' } })
    fireEvent.change(screen.getByLabelText(/Jenis usaha/), { target: { value: 'Fashion' } })
    fireEvent.submit(save.closest('form')!)
    await flush()

    expect(h.saveBusinessProfile).toHaveBeenCalledWith({ brand_name: 'Colorbox', industry: 'Fashion', tone_preference: 'Sopan' })
    expect(screen.getByText('Tersimpan')).toBeTruthy()
  })
})
