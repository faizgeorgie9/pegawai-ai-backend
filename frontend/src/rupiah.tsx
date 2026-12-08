import { useCallback } from 'react'
import type { Money } from './bff'
import { useUsdToIdr } from './features'

// Money is stored in USD (the BFF's exact decimal). Every screen shows rupiah; the dollar amount stays as a small
// note beside it. One rate for the whole app comes from /features (config.USD_TO_IDR), not from a local constant.
const idr = new Intl.NumberFormat('id-ID', { maximumFractionDigits: 0 })

export function formatRp(usd: string | number, rate: number): string {
  const value = Number(usd)
  if (!Number.isFinite(value) || value <= 0) return 'Rp0'
  const amount = value * rate
  return amount < 1 ? '< Rp1' : 'Rp' + idr.format(amount)
}

/** A formatter bound to the rate the app currently reads. */
export function useRp() {
  const rate = useUsdToIdr()
  return useCallback((usd: string | number) => formatRp(usd, rate), [rate])
}

/** A money figure in rupiah, optionally with the dollar amount as the small note. */
export function Rp({ m, note, className }: { m: Money; note?: boolean; className?: string }) {
  const rp = useRp()
  return (
    <>
      <b className={'num' + (className ? ' ' + className : '')}>{rp(m.usd)}</b>
      {note && <small className="usd-note">{m.label}</small>}
    </>
  )
}
