import { useCallback } from 'react'
import type { Money } from './bff'
import { useData } from './data'
import { useUsdToIdr } from './features'

// Money here is what the AI work costs us, not what the customer pays, so only the Pegawai AI team sees it (useSeesCost).
// Everyone else sees usage as a percentage. It is stored in USD (the BFF's exact decimal) and shown in rupiah with the
// dollar amount as a small note beside it. One rate for the whole app comes from /features (config.USD_TO_IDR), not from a local constant.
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

/** Only the platform team sees rupiah, dollars and tokens. */
export const useSeesCost = () => useData().me?.user?.platform_admin === true

export function share(part: string | number, total: string | number): string {
  const p = Number(total) > 0 ? (Number(part) / Number(total)) * 100 : 0
  return p > 0 && p < 1 ? '< 1%' : `${Math.round(p)}%`
}

/** One amount out of `total`: rupiah for the platform team, a share of the total for everyone else. */
export function useAmount(total: string | number) {
  const rp = useRp()
  const seesCost = useSeesCost()
  return (usd: string | number) => (seesCost ? rp(usd) : share(usd, total))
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
