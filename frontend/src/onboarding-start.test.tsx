// The automatic first trip to #/mulai: only an admin with no employee made here, only once, and never
// again after "Lewati" or finishing. The flag is per account, read from the session token's subject.
import { render } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { Bot } from './bff'
import { useAutoStart } from './onboarding-start'

// Node 26's global shadows jsdom's storage; the hook reads the bare global, exactly as it does in the browser.
function memoryStorage() {
  const m = new Map<string, string>()
  return {
    getItem: (k: string) => m.get(k) ?? null,
    setItem: (k: string, v: string) => void m.set(k, v),
    removeItem: (k: string) => void m.delete(k),
    clear: () => m.clear(),
    key: (i: number) => [...m.keys()][i] ?? null,
    get length() {
      return m.size
    },
  }
}

const tokenFor = (sub: string) => `h.${btoa(JSON.stringify({ sub })).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')}.s`

const bot = (builtin: boolean): Bot => ({
  id: builtin ? 'siti' : 'sari',
  name: builtin ? 'Siti' : 'Sari',
  role: 'Layanan pelanggan',
  team: 'customer_support',
  color: 'sky',
  builtin,
  status: 'idle',
  activity: '',
  about: '',
  createdAt: 1_700_000_000,
  deleteError: '',
  model: '',
  provider: '',
  effort: '',
  template_code: builtin ? '' : 'CS-01',
})

function Probe({ isAdmin, ready, bots }: { isAdmin: boolean; ready: boolean; bots: Bot[] }) {
  useAutoStart(isAdmin, ready, bots)
  return null
}

beforeEach(() => {
  vi.stubGlobal('localStorage', memoryStorage())
  history.replaceState(null, '', '/')
})

describe('useAutoStart', () => {
  it('takes an admin with no employee made here to #/mulai', () => {
    localStorage.setItem('pegawai_ai_token', tokenFor('admin-1'))
    render(<Probe isAdmin ready bots={[bot(true)]} />)
    expect(location.hash).toBe('#/mulai')
  })

  it('leaves staff alone and waits for their data', () => {
    localStorage.setItem('pegawai_ai_token', tokenFor('staff-2'))
    const { rerender } = render(<Probe isAdmin={false} ready bots={[]} />)
    expect(location.hash).toBe('')

    rerender(<Probe isAdmin ready={false} bots={[]} />)
    expect(location.hash).toBe('')
  })

  it('does not redirect once the owner has an employee of their own', () => {
    localStorage.setItem('pegawai_ai_token', tokenFor('admin-3'))
    render(<Probe isAdmin ready bots={[bot(true), bot(false)]} />)
    expect(location.hash).toBe('')
  })

  it('does not redirect after the owner skipped or finished onboarding', () => {
    localStorage.setItem('pegawai_ai_token', tokenFor('admin-4'))
    localStorage.setItem('pegawai.mulai.selesai.admin-4', '1')
    render(<Probe isAdmin ready bots={[bot(true)]} />)
    expect(location.hash).toBe('')
  })
})
