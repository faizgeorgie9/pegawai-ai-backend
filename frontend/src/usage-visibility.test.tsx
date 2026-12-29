import { render, screen } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'
import type { LimitInfo } from './bff'
import { QuotaWarning } from './plan'
import { share } from './rupiah'
import { CostMeter } from './ui-basic'

const h = vi.hoisted(() => ({ team: false }))
vi.mock('./data', () => ({ useData: () => ({ me: { user: { platform_admin: h.team } } }) }))

const usd = (n: number) => ({ usd: String(n), label: `$${n.toFixed(2)}` })
const usage = (percent: number): LimitInfo => ({
  cost: usd(percent / 10), limit: usd(10), remaining: usd(10 - percent / 10), percent, basis: 'measured',
  state: percent >= 100 ? 'exceeded' : percent >= 80 ? 'warning' : 'normal',
})
const MONEY = /Rp|\$/

beforeEach(() => {
  h.team = false
})

it('warns on Beranda only from 80%, without money, and sends only the owner to the details', () => {
  const { container, rerender } = render(<QuotaWarning u={usage(79)} on="beranda" />)
  expect(container.textContent).toBe('')
  rerender(<QuotaWarning u={{ ...usage(50), limit: null, remaining: null, percent: null }} on="beranda" />)
  expect(container.textContent).toBe('')
  rerender(<QuotaWarning u={usage(85)} on="beranda" />)
  expect(container.textContent).toContain('Pemakaian paket sudah 85%')
  expect(container.textContent).not.toMatch(MONEY)
  expect(screen.getByRole('link', { name: 'Lihat rincian' })).toBeTruthy()
  rerender(<QuotaWarning u={usage(100)} on="staff" />)
  expect(container.textContent).toContain('sudah habis')
  expect(screen.queryByRole('link')).toBeNull()
})

it('shows a percentage to the business and money to the platform team', () => {
  const { container, rerender } = render(<CostMeter u={usage(40)} />)
  expect(container.textContent).toContain('40%')
  expect(container.textContent).not.toMatch(MONEY)
  h.team = true
  rerender(<CostMeter u={usage(40)} />)
  expect(container.textContent).toMatch(MONEY)
})

it('shares never hide small work or divide by zero', () => {
  expect([share(1, 4), share(0.001, 4), share(0, 4), share(0, 0)]).toEqual(['25%', '< 1%', '0%', '0%'])
})
