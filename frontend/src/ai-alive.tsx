import { Fragment, useEffect, useRef, useState } from 'react'
import { motionReduced } from './motion'
import './ai-alive.css'

export type AiState = 'idle' | 'thinking' | 'working' | 'done'

// The product's living mark: one ring, two orbits and a core. Shape is fixed; the state only decides how alive it is.
export function AiGlyph({ state = 'idle', size = 24, title, className }: { state?: AiState; size?: number; title?: string; className?: string }) {
  return (
    <svg
      className={className ? `ai-glyph ${className}` : 'ai-glyph'}
      data-state={state}
      viewBox="0 0 48 48"
      width={size}
      height={size}
      role={title ? 'img' : undefined}
      aria-label={title}
      aria-hidden={title ? undefined : true}
      focusable="false"
    >
      <circle className="ai-glyph-ring" cx="24" cy="24" r="19" />
      <g className="ai-glyph-orbits">
        <ellipse className="ai-glyph-lobe l1" cx="24" cy="15" rx="10" ry="6" />
        <ellipse className="ai-glyph-lobe l2" cx="24" cy="33" rx="10" ry="6" />
      </g>
      <circle className="ai-glyph-core" cx="24" cy="24" r="4" />
    </svg>
  )
}

// Livens each new word from blur to sharp. The full text is in the DOM from the start, so a screen reader never waits.
export function StreamText({ text, streaming = true, className }: { text: string; streaming?: boolean; className?: string }) {
  const words = text.match(/\S+/g) ?? []
  const [revealed, setRevealed] = useState(() => (motionReduced() ? words.length : 0))
  const shown = useRef(revealed)

  useEffect(() => {
    if (words.length < shown.current) {
      shown.current = 0
      setRevealed(0)
    }
    if (!streaming || motionReduced()) {
      shown.current = words.length
      setRevealed(words.length)
      return
    }
    if (shown.current >= words.length) return
    let timer = 0
    const step = () => {
      shown.current = Math.min(words.length, shown.current + 1)
      setRevealed(shown.current)
      if (shown.current < words.length) timer = window.setTimeout(step, 34)
    }
    timer = window.setTimeout(step, 110)
    return () => window.clearTimeout(timer)
  }, [words.length, streaming])

  return (
    <span className={className ? `ai-stream ${className}` : 'ai-stream'}>
      {words.map((word, i) => (
        <Fragment key={i}>
          {i > 0 ? ' ' : null}
          <span className={i < revealed ? 'ai-word on' : 'ai-word'}>{word}</span>
        </Fragment>
      ))}
    </span>
  )
}

// "Pegawai menyiapkan …": choice C from contoh-gaya/memuat.html. The living glyph on a soft disc and one plain
// sentence, then the real content enters with the existing stagger. The sentence and aria-busy are in the DOM
// from the first frame for a screen reader; the mark only becomes visible after 250 ms, so a load that answers
// sooner never flashes, and minHeight keeps the page still while it waits.
export function Preparing({ what, min = 200, size = 'md' }: { what: string; min?: number; size?: 'md' | 'sm' }) {
  const [shown, setShown] = useState(false)
  useEffect(() => {
    const timer = window.setTimeout(() => setShown(true), 250)
    return () => window.clearTimeout(timer)
  }, [])
  return (
    <div className="prep" data-size={size} data-on={shown || undefined} style={{ minHeight: min }} aria-busy="true">
      <span className="prep-disc" aria-hidden="true">
        <AiGlyph state="working" size={size === 'sm' ? 36 : 60} />
      </span>
      <p className="prep-say" role="status">
        Sedang menyiapkan {what}…
      </p>
    </div>
  )
}

// "Pegawai sedang berpikir": the live glyph plus three dots. role=status says it once, the dots are decoration.
export function AiTyping({ label = 'Sedang berpikir', size = 20 }: { label?: string; size?: number }) {
  return (
    <span className="ai-typing" role="status">
      <AiGlyph state="thinking" size={size} />
      <span>{label}</span>
      <span className="ai-dots" aria-hidden="true">
        <i />
        <i />
        <i />
      </span>
    </span>
  )
}
