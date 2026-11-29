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
  return { ...actual, useAdminMode: () => false }
})

// The Instagram/Canva cards are gated on the backend feature probe (features.ts); this test covers the OAuth return.
vi.mock('./features', () => ({ useFeatureState: () => 'on', probeFeature: () => undefined }))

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
  forgetReads('connections', 'apps-catalog')
  h.connections.mockResolvedValue([
    connection('gdrive', 'Google Drive'),
    connection('gmail', 'Gmail'),
    connection('instagram', 'Instagram'),
    connection('canva', 'Canva'),
  ])
  h.appsCatalog.mockResolvedValue(catalog)
  h.connectStart.mockResolvedValue({ url: '#/aplikasi?connect=ok&app=instagram' })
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
