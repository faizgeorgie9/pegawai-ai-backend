import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { api } from './bff'
import { Spinner } from './ui-basic'
import type { Clarify, ModelCatalog, ModelChoices, ModelOption } from './bff'
import claudeMark from './assets/brands/claude.svg?raw'
import deepseekMark from './assets/brands/deepseek.svg?raw'
import geminiMark from './assets/brands/gemini.svg?raw'
import gptMark from './assets/brands/gpt.svg?raw'
import './action-card.css'
import './model-picker.css'

// Page-specific pieces: model and thinking-level pickers, toolset names, run progress and the clarify card.
// The small shared pieces (PageHead, Empty, CostMeter, useLoad, ...) live in ui-basic.tsx,
// which the first chunk imports.

// Model and thinking-level dropdowns, used by the agent edit page. A model value is "provider|model"; '' = Default.
export const modelKey = (provider: string | null | undefined, model: string | null | undefined) => (provider && model ? `${provider}|${model}` : '')
export const splitModel = (v: string): { provider: string | null; model: string | null } => {
  const i = v.indexOf('|')
  return i < 0 ? { provider: null, model: null } : { provider: v.slice(0, i), model: v.slice(i + 1) }
}

// ---------- the brand-first model picker ----------
// Everything a screen needs to offer a model choice, from the one catalog call the screen already made.
// (`api.models()` also carries the plan and the brands, their three recommendations and every chat model.)
export function toModelChoices(cat: ModelCatalog | null | undefined): ModelChoices | null {
  if (!cat) return null
  return { models: cat.models ?? [], brands: cat.brands ?? [], default_model: cat.default_model ?? '' }
}

// One fetch per screen; screens that also need the error/retry state use useLoad(api.models) and toModelChoices.
export function useModelChoices(): ModelChoices | null {
  const [choices, setChoices] = useState<ModelChoices | null>(null)
  useEffect(() => {
    let live = true
    api.models().then(
      (c) => live && setChoices(toModelChoices(c)),
      () => {},
    )
    return () => {
      live = false
    }
  }, [])
  return choices
}

export const modelChoiceOf = (choices: ModelChoices | null, key: string): ModelOption | undefined =>
  key ? choices?.models.find((m) => m.key === key) : undefined

// A readable name for any raw model id, the same format the BFF uses. A model outside the list still shows its
// real name ("Model khusus · DeepSeek V4.1 Flash") instead of a raw technical id or an empty row.
const WORDS: Record<string, string> = {
  ai: 'AI', api: 'API', gpt: 'GPT', glm: 'GLM', llm: 'LLM', hy: 'HY',
  claude: 'Claude', deepseek: 'DeepSeek', gemini: 'Gemini', llama: 'Llama',
  mistral: 'Mistral', minimax: 'MiniMax', mimo: 'MiMo', qwen: 'Qwen', kimi: 'Kimi', grok: 'Grok',
}
const TOKEN = /[A-Za-z]+|\d+(?:\.\d+)*[kbm]?/g
export function formatModelName(id: string | null | undefined): string {
  const raw = ((id ?? '').split('/').pop() ?? '').replace(/-(?:\d{4}|\d{8}|\d{2}-\d{2})$/, '')
  const words: string[] = []
  for (const part of raw.match(TOKEN) ?? []) {
    const low = part.toLowerCase()
    if (/^\d/.test(part)) {
      const prev = words[words.length - 1]
      if (prev && prev.length === 1 && /^[A-Za-z]$/.test(prev)) words[words.length - 1] = prev.toUpperCase() + part
      else words.push(/[kbm]$/.test(low) ? part.toUpperCase() : part)
    } else if (WORDS[low]) words.push(WORDS[low])
    else words.push(part[0].toUpperCase() + part.slice(1))
  }
  return (words.join(' ') || raw).replace(/(?<=\d) (?=\d)/g, '.')
}

// The name to show for a stored model: its real name, "Model khusus · <name>" for one outside the list, else "Bawaan".
// While the catalog is still loading the raw id is the only thing known; it is replaced as soon as the list lands.
export function modelChoiceLabel(choices: ModelChoices | null, key: string): string {
  if (!key) return 'Bawaan'
  const known = modelChoiceOf(choices, key)
  if (known) return known.name
  const name = formatModelName(splitModel(key).model)
  if (!choices) return name || key
  return name ? `Model khusus · ${name}` : 'Model khusus'
}

const MARKS: Record<string, string> = { deepseek: deepseekMark, gemini: geminiMark, claude: claudeMark, gpt: gptMark }
// A self-hosted brand mark, one ink (currentColor) so it reads in light and dark. The wrapper carries the alt text.
export function BrandLogo({ logo, name }: { logo: string | null | undefined; name?: string }) {
  const mark = logo ? MARKS[logo] : ''
  if (!mark) return null
  const html = mark.replace(/<title>.*?<\/title>/gs, '').replace('<svg', '<svg aria-hidden="true" focusable="false"')
  return (
    <span
      className="brand-logo"
      role={name ? 'img' : undefined}
      aria-label={name}
      aria-hidden={name ? undefined : true}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  )
}

const CHECK = 'M9 12.2 11.3 14.5 15.5 9.4'
const CHECK_ICON = (
  <svg viewBox="0 0 24 24" fill="none" aria-hidden="true" className="check">
    <path d={CHECK} stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)
const CHEVRON_ICON = (
  <svg viewBox="0 0 24 24" fill="none" aria-hidden="true" className="chev">
    <path d="M7 10l5 5 5-5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
)
const LOCK_ICON = (
  <svg viewBox="0 0 12 12" fill="none" aria-hidden="true">
    <rect x="2.6" y="5.2" width="6.8" height="5" rx="1.1" stroke="currentColor" strokeWidth="1.1" />
    <path d="M4.2 5.2V4a1.8 1.8 0 0 1 3.6 0v1.2" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" />
  </svg>
)
const SEARCH_ICON = (
  <svg viewBox="0 0 12 12" fill="none" aria-hidden="true">
    <circle cx="5.2" cy="5.2" r="3.2" stroke="currentColor" strokeWidth="1.2" />
    <path d="m7.7 7.7 2 2" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
  </svg>
)

// The model of one employee: pick a brand, then one of its three recommendations, or open the quiet full list.
// A model the plan does not cover stays visible but disabled with the package that unlocks it. A model stored before
// it was listed (or chosen from another installation) stays the current value as "Model khusus". `compact` drops the
// visible label and sits inside a table cell; the caller still passes its own label for screen readers.
export function ModelPicker({
  value,
  onChange,
  choices,
  label = 'Model AI',
  compact,
  disabled,
  summaryName,
  inline,
}: {
  value: string
  onChange: (v: string) => void
  choices: ModelChoices | null
  label?: string
  compact?: boolean
  disabled?: boolean
  summaryName?: string
  inline?: boolean
}) {
  const [open, setOpen] = useState(false)
  const [brandName, setBrandName] = useState('')
  const [expanded, setExpanded] = useState(false)
  const [query, setQuery] = useState('')
  const [pos, setPos] = useState<{ left: number; top: number; maxHeight: number } | null>(null)
  const rootRef = useRef<HTMLDivElement>(null)
  const popRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const dialogId = useId()
  const known = modelChoiceOf(choices, value)
  const brands = choices?.brands ?? []
  const active = brands.find((b) => b.brand === brandName) ?? brands.find((b) => b.brand === known?.brand) ?? brands[0]
  const chosen = known?.name ?? (value ? modelChoiceLabel(choices, value) : 'Bawaan')

  const place = useCallback(() => {
    const el = triggerRef.current
    if (!el || typeof window === 'undefined') return
    const r = el.getBoundingClientRect()
    const width = Math.min(480, window.innerWidth - 24)
    const left = Math.max(12, Math.min(r.left, window.innerWidth - width - 12))
    const height = popRef.current?.offsetHeight ?? 0
    const below = r.bottom + 6
    const belowRoom = Math.max(0, window.innerHeight - below - 12)
    const aboveRoom = Math.max(0, r.top - 18)
    // Stay on the side with room, and cap the panel to that room so it never leaves the screen or covers its trigger.
    if (belowRoom >= 220 || belowRoom >= aboveRoom) {
      setPos({ left, top: below, maxHeight: Math.max(180, belowRoom) })
    } else {
      const fit = Math.min(height || aboveRoom, aboveRoom)
      setPos({ left, top: Math.max(12, r.top - fit - 6), maxHeight: Math.max(180, aboveRoom) })
    }
  }, [])

  useLayoutEffect(() => {
    if (open && !inline) place()
  }, [open, place, brandName, expanded, active?.brand, choices])

  useEffect(() => {
    if (!open) return
    place()
    const pop = popRef.current
    const ro = pop && typeof ResizeObserver !== 'undefined' ? new ResizeObserver(place) : null
    if (pop && ro) ro.observe(pop)
    const onDown = (e: MouseEvent) => {
      const target = e.target as Node
      if (rootRef.current?.contains(target) || popRef.current?.contains(target)) return
      setOpen(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      setOpen(false)
      triggerRef.current?.focus()
    }
    const onMove = () => place()
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    window.addEventListener('resize', onMove)
    window.addEventListener('scroll', onMove, true)
    return () => {
      ro?.disconnect()
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
      window.removeEventListener('resize', onMove)
      window.removeEventListener('scroll', onMove, true)
    }
  }, [open, place])

  const pick = (key: string) => onChange(key)
  const chooseBrand = (name: string) => {
    setBrandName(name)
    setExpanded(false)
    setQuery('')
  }
  const canOpen = !!choices && brands.length > 0 && !disabled
  const q = query.trim().toLowerCase()
  const list = active ? active.models : []
  const shown = q ? list.filter((m) => `${m.name} ${m.model}`.toLowerCase().includes(q)) : list

  return (
    <div className={`model-picker${compact ? ' is-compact' : ''}`} ref={rootRef}>
      {!compact && <span className="field-label">{label}</span>}
      <button
        ref={triggerRef}
        type="button"
        className="model-trigger"
        aria-label={compact ? `${label}: ${chosen}` : undefined}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? dialogId : undefined}
        disabled={!canOpen}
        onClick={() => {
          setOpen((v) => {
            if (!v) {
              setBrandName(known?.brand ?? '')
              setExpanded(false)
              setQuery('')
            }
            return !v
          })
        }}
      >
        {known && <BrandLogo logo={known.logo} />}
        <span className="model-trigger-name">{choices ? chosen : 'Memuat pilihan model…'}</span>
        {CHEVRON_ICON}
      </button>

      {open && canOpen && active && (() => {
        const panel = (
        <div className={`model-pop${inline ? ' is-inline' : ''}`} ref={popRef} id={dialogId} role="dialog" aria-label={`Pilih ${label.toLowerCase()}`} style={inline ? undefined : pos ?? undefined}>
          <div className="model-brands" role="group" aria-label="Merek model AI">
            {brands.map((b) => (
              <button
                key={b.brand}
                type="button"
                className="model-chip"
                aria-label={b.brand}
                aria-pressed={active.brand === b.brand}
                onClick={() => chooseBrand(b.brand)}
              >
                <BrandLogo logo={b.logo} name={b.brand} />
                {b.brand}
              </button>
            ))}
          </div>

          <div className="model-step2">
            <div className="model-step2-head">
              <h3>
                Rekomendasi <span>{active.brand}</span>
              </h3>
              <span className="model-step2-count">{active.models.length} model tersedia</span>
            </div>
            <div className="model-recs">
              {active.recommended.map((m, i) => {
                const lockId = `${dialogId}-rec-${i}`
                return (
                  <button
                    key={m.key}
                    type="button"
                    className="model-rec"
                    aria-pressed={m.key === value}
                    aria-describedby={!m.allowed ? lockId : undefined}
                    disabled={!m.allowed}
                    onClick={() => pick(m.key)}
                  >
                    <span className="model-rec-top">
                      {CHECK_ICON}
                    </span>
                    <span className="model-rec-name">{m.name}</span>
                    {!m.allowed && (
                      <span className="model-lock" id={lockId}>
                        {LOCK_ICON}
                        {m.locked_reason}
                      </span>
                    )}
                  </button>
                )
              })}
            </div>

            <button
              type="button"
              className="model-more"
              aria-expanded={expanded}
              aria-controls={expanded ? `${dialogId}-all` : undefined}
              onClick={() => {
                setExpanded((v) => !v)
                setQuery('')
              }}
            >
              Lihat semua model {active.brand} ({active.models.length})
              {CHEVRON_ICON}
            </button>

            {expanded && (
              <div className="model-all" id={`${dialogId}-all`}>
                <div className="model-search">
                  {SEARCH_ICON}
                  <label className="sr" htmlFor={`${dialogId}-q`}>
                    Cari model {active.brand}
                  </label>
                  <input
                    id={`${dialogId}-q`}
                    type="search"
                    value={query}
                    placeholder={`Cari model ${active.brand}…`}
                    autoComplete="off"
                    spellCheck={false}
                    onChange={(e) => setQuery(e.target.value)}
                  />
                  <span className="match">{q ? `${shown.length} dari ${list.length}` : `${list.length} model`}</span>
                </div>
                <div className="model-list">
                  {shown.map((m, i) => {
                    const lockId = `${dialogId}-row-${i}`
                    return (
                      <button
                        key={m.key}
                        type="button"
                        className="model-row"
                        aria-pressed={m.key === value}
                        aria-describedby={!m.allowed ? lockId : undefined}
                        disabled={!m.allowed}
                        onClick={() => pick(m.key)}
                      >
                        <span className="model-row-id">
                          <span className="model-row-name">{m.name}</span>
                          {!m.allowed && (
                            <span className="model-lock" id={lockId}>
                              {LOCK_ICON}
                              {m.locked_reason}
                            </span>
                          )}
                        </span>
                        {CHECK_ICON}
                      </button>
                    )
                  })}
                </div>
                {shown.length === 0 && <p className="model-empty">Tidak ada model yang cocok. Coba kata lain.</p>}
              </div>
            )}
          </div>

          {value && !known && (
            <p className="model-custom">
              <span>Model khusus saat ini</span>
              <b>{formatModelName(splitModel(value).model) || splitModel(value).model}</b>
            </p>
          )}
          {summaryName && known && (
            <p className="model-summary" role="status" aria-live="polite">
              <span className="tick" aria-hidden="true">
                <svg viewBox="0 0 12 12" fill="none">
                  <path d="M2.5 6.2 4.8 8.5 9.5 3.6" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </span>
              <span>
                {summaryName} memakai <b>{known.name}</b>
              </span>
            </p>
          )}
          {value && value !== choices?.default_model && (
            <button type="button" className="model-default" onClick={() => pick('')}>
              Pakai model bawaan
            </button>
          )}
        </div>
        )
        return inline ? panel : createPortal(panel, document.body)
      })()}
    </div>
  )
}

const EFFORT_WORD: Record<string, string> = { none: 'Tidak berpikir', minimal: 'Minimal', low: 'Rendah', medium: 'Sedang', high: 'Tinggi', xhigh: 'Sangat tinggi', max: 'Maksimal', ultra: 'Ultra' }
export const effortWord = (v: string | null | undefined) => (v ? EFFORT_WORD[v] ?? v : '')

// Plain Indonesian names for the agent tools (Hermes toolsets). Unknown ones fall back to the engine's own label.
// shortcut: fixed list of known toolsets, add a line here when Hermes ships a new one.
const TOOLSET_TEXT: Record<string, [string, string]> = {
  web: ['Cari di internet', 'Mencari informasi dan membaca halaman web.'],
  browser: ['Mengendalikan browser sendiri', 'Membuka halaman web, mengklik, dan mengetik.'],
  terminal: ['Menjalankan perintah di komputer', 'Menjalankan perintah di komputer server.'],
  file: ['Mengubah berkas di komputer', 'Membaca dan menulis berkas di komputer ini, terpisah dari Google Drive.'],
  code_execution: ['Menjalankan program', 'Menjalankan program kecil, misalnya untuk menghitung.'],
  vision: ['Baca gambar', 'Memahami isi gambar atau foto.'],
  video: ['Baca video', 'Memahami isi video.'],
  image_gen: ['Buat gambar', 'Membuat gambar dari deskripsi.'],
  video_gen: ['Buat video', 'Membuat video dari deskripsi.'],
  x_search: ['Pencarian X (Twitter)', 'Mencari kiriman di X.'],
  tts: ['Ubah teks jadi suara', 'Membacakan teks dengan suara.'],
  stt: ['Ubah suara jadi teks', 'Menulis ulang pesan suara.'],
  skills: ['Kemampuan tambahan', 'Panduan kerja khusus yang bisa dipakai pegawai.'],
  todo: ['Rencana tugas', 'Menyusun langkah kerja sebelum mengerjakan.'],
  kanban: ['Papan tugas', 'Mengelola tugas di papan Kanban.'],
  memory: ['Ingatan', 'Mengizinkan pegawai mengingat hal penting antar percakapan. Saklar ini hanya menyalakan atau mematikan kemampuan itu; yang sudah diingat tidak dihapus.'],
  context_engine: ['Pengelola konteks', 'Menjaga isi percakapan panjang tetap muat.'],
  session_search: ['Cari percakapan lama', 'Mencari isi percakapan sebelumnya.'],
  connections: ['Pakai aplikasi tersambung', 'Memakai aplikasi yang sudah Anda hubungkan.'],
  clarify: ['Pertanyaan balik', 'Bertanya kepada Anda saat informasi kurang.'],
  delegation: ['Membagi tugas ke pegawai lain', 'Menyerahkan sub-tugas ke pegawai lain.'],
  cronjob: ['Tugas terjadwal', 'Membuat dan mengatur tugas berulang.'],
  discord: ['Discord', 'Membaca dan ikut percakapan di Discord.'],
  discord_admin: ['Admin Discord', 'Mengatur kanal dan peran di server Discord.'],
  computer_use: ['Kontrol komputer', 'Mengendalikan komputer secara otomatis.'],
  a2a: ['Pegawai ke pegawai', 'Berkomunikasi dengan pegawai dari sistem lain.'],
}
export const toolsetText = (name: string, label: string, description: string): [string, string] => TOOLSET_TEXT[name] ?? [label || name, description]
// What "Default" resolves to, shown next to the word everywhere: the profile's own value, else "ikut bawaan penyedia" (value unknown).
export const defaultEffortLabel = (cat?: { default: { reasoning_effort?: string | null } } | null) => `Bawaan (${effortWord(cat?.default.reasoning_effort) || 'ikut bawaan penyedia'})`
const EFFORT_MAIN: [string, string][] = [['low', 'Rendah'], ['medium', 'Sedang'], ['high', 'Tinggi']]
const EFFORT_ADV: [string, string][] = [['none', 'Tidak berpikir'], ['minimal', 'Minimal'], ['xhigh', 'Sangat tinggi']]
export function EffortSelect({ value, onChange, disabled }: { value: string; onChange: (v: string) => void; disabled?: boolean }) {
  const [cat, setCat] = useState<ModelCatalog | null>(null)
  useEffect(() => {
    let live = true
    api.models().then((c) => live && setCat(c), () => {}) // the label then says "ikut bawaan penyedia"
    return () => {
      live = false
    }
  }, [])
  return (
    <label className="field">
      <span>Tingkat berpikir</span>
      <select value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)}>
        <option value="">{defaultEffortLabel(cat)}</option>
        {EFFORT_MAIN.map(([v, l]) => (
          <option key={v} value={v}>
            {l}
          </option>
        ))}
        {EFFORT_ADV.some(([v]) => v === value) && (
          <optgroup label="Lanjutan">
            {EFFORT_ADV.map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </optgroup>
        )}
      </select>
    </label>
  )
}

// "Bekerja · 12 dtk": the line plus elapsed seconds. Mount it when a run starts, unmount when it ends.
export function RunProgress({ detail }: { detail?: string }) {
  const [t0] = useState(Date.now)
  const [now, setNow] = useState(t0)
  useEffect(() => {
    const t = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(t)
  }, [])
  const s = Math.floor((now - t0) / 1000)
  return (
    <span className="runprog">
      <span className="sr" role="status">Bekerja{detail ? `, ${detail}` : ''}</span>
      <span className="runprog-row" aria-hidden="true">
        <Spinner />
        <span className="num">Bekerja · {detail ? `${detail} · ` : ''}{s} dtk</span>
      </span>
    </span>
  )
}

// The model asked the user a question (tool clarify): the question, a button per choice, a free answer and Kirim. Same card as the approval.
export function ClarifyCard({ c, onAnswer }: { c: Clarify; onAnswer: (text: string) => Promise<void> }) {
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const send = async (a: string) => {
    if (!a.trim() || busy) return
    setBusy(true)
    try {
      await onAnswer(a.trim())
    } finally {
      setBusy(false)
    }
  }
  return (
    <form className="approval clarify" role="group" aria-label="Pegawai bertanya" onSubmit={(e) => { e.preventDefault(); void send(text) }}>
      <p className="approval-title">Pegawai bertanya</p>
      <p>{c.question}</p>
      {c.choices.length > 0 && (
        <div className="approval-actions">
          {c.choices.map((ch) => (
            <button key={ch} type="button" className="btn soft" disabled={busy} onClick={() => void send(ch)}>
              {ch}
            </button>
          ))}
        </div>
      )}
      <div className="clarify-row">
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Tulis jawaban Anda" aria-label="Jawaban Anda" maxLength={4000} disabled={busy} />
        <button className="btn primary" type="submit" disabled={busy || !text.trim()}>
          Kirim
        </button>
      </div>
    </form>
  )
}
