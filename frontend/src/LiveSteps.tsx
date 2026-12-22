import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import type { ToolChip } from './bff'
import { AiGlyph, AiTyping } from './ai-alive'
import { toolIcon, toolLabel } from './steps'
import { useSmoothText } from './useSmoothText'
import { I, Icon } from './ui'
import './steps.css'

// Live step list while a run works: one step per tool event, "Sedang berpikir" while nothing else is running, "Menulis jawaban" once
// text arrives. When the run ends it folds into one line of icons ("Selesai dalam 3 langkah · 14 detik") that expands again;
// `children` (the employee's reasoning) then sits inside it, so an answer has one work line instead of two.
// `since`: run start (ms); without it the clock starts when this mounts.
// `finished`: the run ended well. Not running also covers stopped, failed and waiting for the user, where the line must not say "Selesai".
type LiveStepsProps = { tools: ToolChip[]; running: boolean; writing: boolean; finished?: boolean; since?: number; seconds?: number; defaultOpen?: boolean; children?: ReactNode }
export function LiveSteps({ tools, running, writing, finished, since, seconds, defaultOpen = false, children }: LiveStepsProps) {
  const [t0] = useState(() => since ?? Date.now())
  const [end, setEnd] = useState<number | null>(null)
  const [open, setOpen] = useState(defaultOpen)
  useEffect(() => setOpen(defaultOpen), [defaultOpen])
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
  const good = tools.filter((t) => t.status !== 'bad').length
  const head = good < tools.length ? `${good} dari ${tools.length} langkah berhasil` : finished ? `Selesai dalam ${good} langkah` : `${good} langkah dikerjakan`
  const time = sec === undefined ? '' : sec < 60 ? `${sec} detik` : [`${Math.floor(sec / 60)} menit`, sec % 60 ? `${sec % 60} detik` : ''].filter(Boolean).join(' ')
  // One mark per kind of work, four at most; a kind with a failed step shows the warning mark instead.
  const marks = new Map<string, boolean>()
  for (const t of tools) marks.set(toolIcon(t.tool), marks.get(toolIcon(t.tool)) || t.status === 'bad')
  return (
    <div className="steps-done">
      <button type="button" className="steps-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="steps-marks" aria-hidden="true">
          {[...marks].slice(0, 4).map(([d, bad]) => (
            <span key={d} data-bad={bad || undefined}>
              <Icon d={bad ? 'M12 8v5M12 16.5v.01M12 3 2.5 20h19z' : d} size={14} />
            </span>
          ))}
        </span>
        <span>
          {head}
          {time && <span className="num steps-time"> · {time}</span>}
        </span>
        <span className="thinking-chev" aria-hidden="true">
          <Icon d={I.down} size={14} />
        </span>
      </button>
      {open && (
        <>
          <ul className="steps" aria-label="Langkah pegawai AI">
            {rows.map((r) => (
              <Step key={r.id} {...r} />
            ))}
          </ul>
          {children}
        </>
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
