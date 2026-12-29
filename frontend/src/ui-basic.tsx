import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { errText } from './bff'
import { AiGlyph } from './ai-alive'
import { ErrorLine, I, Icon } from './ui'
import type { Bot, EstimateReason, LimitInfo } from './bff'
import { useRp, useSeesCost } from './rupiah'

// Small shared page pieces. This module is imported by the first chunk (the page loader), so it stays
// free of page-specific forms and model pickers; those live in ui-extra.tsx and load with their screen.

// Status in words, from /api/bots. "Sedang berpikir" and "Menunggu izin" exist only in the run stream (open chat), not in the list.
export function statusText(b: Pick<Bot, 'status' | 'activity' | 'deleteError'>): string {
  if (b.deleteError) return 'Gagal dihapus. Coba hapus lagi.'
  if (b.status === 'working') return b.activity ? `Sedang bekerja: ${b.activity}` : 'Sedang bekerja'
  if (b.status === 'discussing') return b.activity ? `Berdiskusi di grup: ${b.activity}` : 'Berdiskusi di grup'
  return 'Siap'
}

// Marks an optional field label. Forms where most fields are required mark only the optional ones.
export const Opt = () => <em className="req">(opsional)</em>

export type Cap = 'ok' | 'mock' | 'none' | 'blocked' | 'unknown'
// Status words: Berfungsi / Simulasi / Nonaktif (the rest only when the state is truly not known).
const CAP_LABEL: Record<Cap, string> = { ok: 'Berfungsi', mock: 'Simulasi', none: 'Belum didukung', blocked: 'Nonaktif', unknown: 'Tidak diketahui' }
export function CapChip({ cap, label }: { cap: Cap; label?: string }) {
  return <span className={`pill cap-${cap}`}>{label ?? CAP_LABEL[cap]}</span>
}

// Every fixture carries this badge.
export const SampleBadge = () => <span className="pill sample" title="Isi buatan frontend untuk menunjukkan bentuk hasil. Bukan hasil pegawai.">Contoh data</span>

export function PageHead({ title, sub, actions, inline }: { title: string; sub?: string; actions?: ReactNode; inline?: boolean }) {
  return (
    <header className={'page-head' + (inline ? ' head-inline' : '')}>
      <div>
        <h1>{title}</h1>
        {sub && <p className="quiet">{sub}</p>}
      </div>
      {actions && <div className="head-actions">{actions}</div>}
    </header>
  )
}

// Thin indeterminate line in the accent (a static line under reduced motion).
export const ProgressLine = ({ label }: { label: string }) => (
  <span className="pline" role="status">
    <span className="sr">{label}</span>
  </span>
)

// Waiting mark: the product's living glyph at work (shape and loop from the approved prototype).
export const Spinner = () => <AiGlyph state="working" size={14} />

const COPY = 'M9 9h10a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H9a1 1 0 0 1-1-1V10a1 1 0 0 1 1-1zM5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1'
// Copy to clipboard; the icon turns into a check and the label into "Disalin" for 1.5 s. No clipboard (or refused): "Gagal menyalin".
export function CopyButton({ text, what }: { text: string; what: string }) {
  const [st, setSt] = useState<'idle' | 'ok' | 'fail'>('idle')
  const timer = useRef(0)
  useEffect(() => () => window.clearTimeout(timer.current), [])
  async function copy() {
    let ok = false
    try {
      await navigator.clipboard.writeText(text)
      ok = true
    } catch {
      /* no clipboard permission or insecure context */
    }
    setSt(ok ? 'ok' : 'fail')
    window.clearTimeout(timer.current)
    timer.current = window.setTimeout(() => setSt('idle'), 1500)
  }
  return (
    <span className="copy">
      <button type="button" className="copy-btn" data-s={st} aria-label={`Salin ${what}`} onClick={() => void copy()}>
        <Icon d={st === 'ok' ? I.check : COPY} size={14} />
        <span aria-hidden="true">{st === 'ok' ? 'Disalin' : st === 'fail' ? 'Gagal menyalin' : 'Salin'}</span>
      </button>
      <span className="sr" role="status">{st === 'ok' ? 'Disalin' : st === 'fail' ? 'Gagal menyalin' : ''}</span>
    </span>
  )
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="state empty-box">
      <h2>{title}</h2>
      {children && <div className="quiet">{children}</div>}
    </div>
  )
}

// One sentence, used wherever "Nonaktif" needs explaining.
export const OFF_WHY = 'Belum dibuka di ruang kerja Anda.'

export function BlockedBanner({ title, reason }: { title: string; reason: string }) {
  return (
    <div className="blocked" role="note">
      <CapChip cap="blocked" />
      <h2>{title}</h2>
      <p>{reason}</p>
    </div>
  )
}

// Whole-page state for a route whose object is loading, failed or gone.
export function PageState({ what, loadState, error, reload }: { what: string; loadState: string; error: string; reload: () => void }) {
  return (
    <section className="page center-page">
      <h1 className="sr">{what}</h1>
      {loadState === 'loading' ? <p className="quiet">Memuat...</p> : loadState === 'error' ? <ErrorLine text={error} onRetry={reload} /> : <p className="quiet">{what} tidak ditemukan. Mungkin sudah dihapus.</p>}
    </section>
  )
}

// One fetch with loading / error / retry. `fn` must be stable (wrap in useCallback) or the fetch repeats.
export function useLoad<T>(fn: () => Promise<T>) {
  const [s, setS] = useState<{ state: 'loading' | 'ok' | 'error'; data?: T; error: string }>({ state: 'loading', error: '' })
  const [n, setN] = useState(0)
  useEffect(() => {
    let live = true
    setS((x) => (x.state === 'ok' ? x : { state: 'loading', error: '' }))
    fn().then(
      (data) => live && setS({ state: 'ok', data, error: '' }),
      (e) => live && setS({ state: 'error', error: errText(e) }),
    )
    return () => {
      live = false
    }
  }, [fn, n])
  return { ...s, retry: () => setN((x) => x + 1) }
}

// Usage. The platform team sees rupiah with the dollar amount as a small note, everyone else a percentage. A cost with unverified or missing prices is an estimate and is always labeled "perkiraan"; the
// reasons are the hover text.
const REASON: Record<EstimateReason['code'], (m: string) => string> = {
  unverified_price: (m) => `Harga ${m} belum diverifikasi dari halaman resmi penyedia.`,
  model_not_recorded: () => 'Sebagian tugas tidak mencatat modelnya, jadi dihitung dengan model bawaan pegawai.',
  no_price: (m) => `Belum ada harga untuk ${m}, jadi belum dihitung.`,
}
export const reasonText = (r: EstimateReason[] = []) => r.map((x) => REASON[x.code](x.models.join(', '))).join(' ')

export function Perkiraan({ reasons, why }: { reasons?: EstimateReason[]; why?: string }) {
  return (
    <span className="pill warn est" title={why ?? (reasonText(reasons) || 'Biaya ini perkiraan.')}>
      perkiraan
    </span>
  )
}

const STATE_TEXT = { normal: 'Aman', warning: 'Hampir habis', exceeded: 'Batas tercapai' } as const

// Used / remaining with the three states: normal, warning (>= 80%), exceeded (new tasks are refused).
export function CostMeter({ u, reasons }: { u: LimitInfo; reasons?: EstimateReason[] }) {
  const rp = useRp()
  const seesCost = useSeesCost()
  const pct = u.percent ?? 0
  const note =
    u.limit && u.state === 'exceeded'
      ? 'Tugas baru ditolak sampai bulan depan atau paket dinaikkan.'
      : [seesCost && u.remaining && `Sisa ${rp(u.remaining.usd)}.`, u.limit && u.state === 'warning' && 'Naikkan paket sebelum tugas mulai ditolak.'].filter(Boolean).join(' ')
  return (
    <div className="cost-meter" data-state={u.limit ? u.state : 'none'}>
      <div className="cost-head">
        {seesCost ? (
          <>
            <span className="cost-spent num">{rp(u.cost.usd)}</span>
            <small className="usd-note">{u.cost.label}</small>
            <span className="quiet">{u.limit ? `dari ${rp(u.limit.usd)} bulan ini` : 'Tanpa batas biaya bulan ini.'}</span>
            {u.basis === 'estimated' && <Perkiraan reasons={reasons} />}
          </>
        ) : u.limit ? (
          <>
            <span className="cost-spent num">{pct}%</span>
            <span className="quiet">terpakai bulan ini</span>
          </>
        ) : (
          <span>Tanpa batas</span>
        )}
        {u.limit && <span className={`pill ${u.state === 'normal' ? 'ok' : u.state === 'warning' ? 'warn' : 'bad'}`}>{STATE_TEXT[u.state]}</span>}
      </div>
      {u.limit && (
        <span className="set-meter" role="img" aria-label={`${pct} persen dari paket bulan ini`}>
          <span style={{ width: `${Math.min(100, pct)}%` }} />
        </span>
      )}
      {note && <small className="quiet">{note}</small>}
    </div>
  )
}
