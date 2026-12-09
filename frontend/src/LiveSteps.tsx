import { useEffect, useState } from 'react'
import type { ToolChip } from './bff'
import { AiGlyph, AiTyping } from './ai-alive'
import { toolLabel } from './steps'
import { useSmoothText } from './useSmoothText'
import { I, Icon } from './ui'
import './steps.css'

// Live step list while a run works: one step per tool event, "Sedang berpikir" while nothing else is running, "Menulis jawaban" once
// text arrives. When the run ends it folds into one quiet line ("3 langkah · 14 dtk") that expands again.
// `since`: run start (ms); without it the clock starts when this mounts.
export function LiveSteps({ tools, running, writing, since, seconds }: { tools: ToolChip[]; running: boolean; writing: boolean; since?: number; seconds?: number }) {
  const [t0] = useState(() => since ?? Date.now())
  const [end, setEnd] = useState<number | null>(null)
  const [open, setOpen] = useState(false)
  const [ran] = useState(running)
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!running) setEnd((e) => e ?? Date.now())
    else setEnd(null)
  }, [running])
  // The elapsed seconds are part of the live line: one interval while the run works, none after.
  useEffect(() => {
    if (!running) return
    const t = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(t)
  }, [running])

  const toolBusy = tools.some((t) => t.status === 'run')
  const rows: { id: string; label: string; s: 'run' | 'done' | 'bad'; title?: string }[] = tools.map((t) => ({ id: t.id, label: toolLabel(t.tool), s: t.status, title: t.preview }))
  if (running && writing) rows.push({ id: 'write', label: 'Menulis jawaban', s: 'run' })

  if (running) {
    // A caller that passes `since` draws its own run line (RunBar's RunProgress); there this list carries only the steps.
    const showStatus = since === undefined
    if (!rows.length && !showStatus) return null
    const sec = Math.max(0, Math.floor((now - t0) / 1000))
    // A tool is running, or the answer is being written: the glyph turns, the line reads "Bekerja · 4 dtk".
    // Nothing yet: the living "Sedang berpikir" mark instead of a fake step.
    const working = writing || toolBusy
    return (
      <div className="steps-live">
        {rows.length > 0 && (
          <ul className="steps" aria-label="Langkah pegawai AI">
            {rows.map((r) => (
              <Step key={r.id} {...r} />
            ))}
          </ul>
        )}
        {showStatus &&
          (working ? (
            <p className="steps-status">
              <span className="sr" role="status">
                Pegawai AI sedang bekerja
              </span>
              <span className="steps-status-line" aria-hidden="true">
                <AiGlyph state="working" size={15} />
                <span>Bekerja</span>
                <span className="num">· {sec} dtk</span>
              </span>
            </p>
          ) : (
            <p className="steps-status steps-thinking">
              <AiTyping label="Sedang berpikir" size={17} />
            </p>
          ))}
      </div>
    )
  }
  if (!tools.length) return null
  const sec = seconds ?? (ran && end !== null ? Math.round((end - t0) / 1000) : undefined) // only a run watched live has a duration
  const head = `${tools.length} langkah${sec !== undefined ? ` · ${sec} dtk` : ''}`
  return (
    <div className="steps-done">
      <button type="button" className="steps-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="num">{head}</span>
        <span className="thinking-chev" aria-hidden="true">
          <Icon d="M6 9l6 6 6-6" size={14} />
        </span>
      </button>
      {open && (
        <ul className="steps" aria-label="Langkah pegawai AI">
          {rows.map((r) => (
            <Step key={r.id} {...r} />
          ))}
        </ul>
      )}
    </div>
  )
}

function Step({ label, s, title }: { label: string; s: 'run' | 'done' | 'bad'; title?: string }) {
  return (
    <li className="step" data-s={s} title={title}>
      <span className="step-mark" aria-hidden="true">
        {s === 'done' ? <Icon d={I.check} size={12} /> : s === 'run' ? <AiGlyph state="working" size={13} /> : <span className="dot" />}
      </span>
      <span className="step-label">{label}</span>
      {s === 'bad' && <span className="step-note">gagal</span>}
      <span className="sr">{s === 'run' ? ', berjalan' : s === 'bad' ? ', gagal' : ', selesai'}</span>
    </li>
  )
}

// A draft that is still being written: revealed smoothly, with a caret. `label` is the small line above it.
export function LiveDraft({ text, label }: { text: string; label?: string }) {
  const { text: shown, caret } = useSmoothText(text, true)
  return (
    <div className="cs-msg">
      {label && <p className="quiet small">{label}</p>}
      <p className="draft-text" data-caret={caret || undefined}>{shown}</p>
    </div>
  )
}
