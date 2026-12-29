// Regression test for CONN-01 (code review bd17731): a same-document OAuth return (#/aplikasi?connect=...)
// is consumed on hashchange. Before the fix the page was only read once at mount, so the banner never appeared
// and the connect button stayed busy after the round trip.
import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type * as BffModule from './bff'
import type { AppsCatalog, Connection } from './bff'
import { AppsPage } from './connections'
import { forgetReads } from './session-cache'
import { flush } from './test/helpers'

const h = vi.hoisted(() => ({
  connections: vi.fn(),
  appsCatalog: vi.fn(),
  connectStart: vi.fn(),
  feature: 'on' as 'on' | 'off',
}))

vi.mock('./bff', async (importOriginal) => {
  const actual = await importOriginal<typeof BffModule>()
  return {
    ...actual,
    api: {
      ...actual.api,
      connections: h.connections,
      appsCatalog: h.appsCatalog,
      connectStart: h.connectStart,
    },
  }
})

vi.mock('./data', () => ({
  useData: () => ({ bots: [], loadState: 'ok' }),
}))

vi.mock('./adminMode', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./adminMode')>()
  // The page is opened by the business owner here; an employee sees the same cards without connect buttons.
  return { ...actual, useAdminMode: () => true, useIsAdmin: () => true }
})

// The Instagram/Canva/YouTube/TikTok cards are gated on the backend feature probe (features.ts); this test
// covers both the OAuth return and the "Segera hadir" state the cards show while the feature is off.
vi.mock('./features', () => ({ useFeatureState: () => h.feature, probeFeature: () => undefined }))

const connection = (provider: Connection['provider'], name: string): Connection => ({
  provider,
  name,
  status: 'disconnected',
  account: null,
  connected_at: null,
  redirect_uri: '',
  setup: [],
})

const catalog: AppsCatalog = { categories: [{ id: 'social', name: 'Media sosial' }], apps: [] }

beforeEach(() => {
  h.feature = 'on'
  forgetReads('connections', 'apps-catalog')
  h.connections.mockResolvedValue([
    connection('gdrive', 'Google Drive'),
    connection('gmail', 'Gmail'),
    connection('instagram', 'Instagram'),
    connection('canva', 'Canva'),
  ])
  h.appsCatalog.mockResolvedValue(catalog)
  h.connectStart.mockReset()
  h.connectStart.mockResolvedValue({ url: '#/aplikasi?connect=ok&app=instagram' })
})

// The live Hermes catalog started listing googledrive, and both cards disappeared: Pengetahuan's "Pilih dari Google
// Drive" sent owners to a page without Google Drive.
describe('Google Drive offered by us and by the Hermes catalog', () => {
  const hermesDrive: AppsCatalog = {
    categories: [{ id: 'docs', name: 'Dokumen & catatan' }],
    apps: [{ id: 'googledrive', name: 'Google Drive', category: 'docs', category_name: 'Dokumen & catatan', description: '', status: 'not_connected', accounts: [], technical: false }],
  }
  const driveCards = async () => (await screen.findAllByRole('heading', { level: 3, name: 'Google Drive' })).map((el) => el.closest('li')?.dataset.app)

  it('offers our own connection once', async () => {
    h.appsCatalog.mockResolvedValue(hermesDrive)
    render(<AppsPage />)
    expect(await driveCards()).toEqual(['gdrive'])
  })

  it('offers the Hermes connector once while ours is not set up', async () => {
    h.connections.mockResolvedValue([{ ...connection('gdrive', 'Google Drive'), status: 'not_configured' }])
    h.appsCatalog.mockResolvedValue(hermesDrive)
    render(<AppsPage />)
    expect(await driveCards()).toEqual(['googledrive'])
  })
})

it('"Lihat semua aplikasi" shows the whole catalog at once', async () => {
  h.appsCatalog.mockResolvedValue({
    categories: [{ id: 'docs', name: 'Dokumen & catatan' }],
    apps: Array.from({ length: 40 }, (_, i) => ({ id: `app${i}`, name: `App ${i}`, category: 'docs', category_name: 'Dokumen & catatan', description: '', status: 'not_connected' as const, accounts: [], technical: false })),
  })
  render(<AppsPage />)
  fireEvent.click(await screen.findByRole('button', { name: /^Lihat semua aplikasi/ }))
  expect(screen.getAllByRole('heading', { level: 3, name: /^App \d+$/ })).toHaveLength(40)
  expect(screen.queryByRole('button', { name: /aplikasi lagi/ })).toBeNull()
})

describe('Aplikasi OAuth return', () => {
  it('shows the banner and clears the busy button when only the hash changes', async () => {
    history.replaceState(null, '', '#/aplikasi')
    render(<AppsPage />)

    const heading = await screen.findByRole('heading', { level: 3, name: 'Instagram' })
    const card = heading.closest('li')
    if (!card) throw new Error('Instagram card not found')
    fireEvent.click(within(card).getByRole('button', { name: 'Hubungkan' }))
    await flush()
    // The consent page returned without reloading the app: only the hash changed.
    act(() => {
      history.replaceState(null, '', '#/aplikasi?connect=ok&app=instagram')
      window.dispatchEvent(new HashChangeEvent('hashchange'))
    })
    await flush()

    expect(screen.getByText('Instagram tersambung.')).toBeTruthy()
    const instagram = screen.getByRole('heading', { level: 3, name: 'Instagram' }).closest('li')
    if (!instagram) throw new Error('Instagram card not found')
    const button = within(instagram).getByRole('button', { name: 'Hubungkan' })
    expect((button as HTMLButtonElement).disabled).toBe(false)
    // The flag is consumed once, so a refresh does not replay the banner.
    expect(location.hash).toBe('#/aplikasi')
  })
})

// The four platform cards stay on screen while the social feature is off (roadmap view for owners), but they
// must not offer a connection the backend cannot serve: no button, no request, no admin wording.
describe('Aplikasi dengan fitur sosial mati', () => {
  it('shows the four platform cards as "Segera hadir" without a connect button', async () => {
    h.feature = 'off'
    history.replaceState(null, '', '#/aplikasi')
    render(<AppsPage />)

    for (const name of ['Instagram', 'Canva', 'YouTube', 'TikTok']) {
      const heading = await screen.findByRole('heading', { level: 3, name })
      const card = heading.closest('li')
      if (!card) throw new Error(`${name} card not found`)
      expect(within(card).getByText('Segera hadir')).toBeTruthy()
      expect(within(card).queryByRole('button', { name: 'Hubungkan' })).toBeNull()
      expect(within(card).queryByRole('button', { name: 'Sambungkan ulang' })).toBeNull()
    }
    expect(h.connectStart).not.toHaveBeenCalled()
  })
})
