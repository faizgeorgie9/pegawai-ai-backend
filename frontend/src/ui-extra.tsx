import { useEffect, useState } from 'react'
import { api, errText } from './bff'
import { Spinner } from './ui-basic'
import type { Clarify, ModelCatalog, ModelChoices, ModelOption } from './bff'
import './action-card.css'

// Page-specific pieces: model and thinking-level pickers, toolset names, run progress and the clarify card.
// The small shared pieces (PageHead, Empty, CostMeter, useLoad, ...) live in ui-basic.tsx,
// which the first chunk imports.

// Model and thinking-level dropdowns, used by the agent edit page. A model value is "provider|model"; '' = Default.
export const modelKey = (provider: string | null | undefined, model: string | null | undefined) => (provider && model ? `${provider}|${model}` : '')
export const splitModel = (v: string): { provider: string | null; model: string | null } => {
  const i = v.indexOf('|')
  return i < 0 ? { provider: null, model: null } : { provider: v.slice(0, i), model: v.slice(i + 1) }
}

export function ModelSelect({ value, onChange, disabled, label = 'Model' }: { value: string; onChange: (v: string) => void; disabled?: boolean; label?: string }) {
  const [cat, setCat] = useState<Awaited<ReturnType<typeof api.models>> | null>(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    let live = true
    api.models().then(
      (c) => live && setCat(c),
      (e) => live && setErr(errText(e)),
    )
    return () => {
      live = false
    }
  }, [])
  const known = !value || !!cat?.providers.some((p) => p.models.some((m) => modelKey(p.slug, m) === value))
  return (
    <label className="field">
      <span>{label}</span>
      <select value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)}>
        <option value="">{defaultModelLabel(cat)}</option>
        {!known && <option value={value}>{splitModel(value).model}</option>}
        {cat?.providers.map((p) => (
          <optgroup key={p.slug} label={p.name}>
            {p.models.map((m) => (
              <option key={m} value={modelKey(p.slug, m)}>
                {m}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
      {err && <small className="err" role="alert">{err}</small>}
    </label>
  )
}

// ---------- the plan-aware model picker ----------
// Everything a screen needs to offer a model choice, from the one catalog call the screen already made.
// (`api.models()` also carries the plan: each model's tier, whether this plan allows it, and the plan's default.)
export function toModelChoices(cat: ModelCatalog | null | undefined): ModelChoices | null {
  if (!cat) return null
  return { models: cat.models ?? [], default_model: cat.default_model ?? '' }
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

// The name to show for a stored model: its label when the catalog knows it, else the id, else "Bawaan".
export function modelChoiceLabel(choices: ModelChoices | null, key: string): string {
  if (!key) return 'Bawaan'
  return modelChoiceOf(choices, key)?.label ?? splitModel(key).model ?? key
}

// Models grouped by the brand that serves them, in catalog order: Claude, GPT, Gemini, OpenCode Go, ...
function byProvider(models: ModelOption[]): { name: string; models: ModelOption[] }[] {
  const groups: { name: string; models: ModelOption[] }[] = []
  for (const m of models) {
    const g = groups.find((x) => x.name === m.provider_name)
    if (g) g.models.push(m)
    else groups.push({ name: m.provider_name, models: [m] })
  }
  return groups
}

// The model of one employee. Grouped by provider, the tier in plain words beside the name, and a model the plan
// does not cover stays visible but disabled with the package that unlocks it. `compact` drops the label and sits
// inside a table cell; the caller still passes its own label for screen readers.
export function ModelPicker({
  value,
  onChange,
  choices,
  label = 'Model AI',
  compact,
  disabled,
}: {
  value: string
  onChange: (v: string) => void
  choices: ModelChoices | null
  label?: string
  compact?: boolean
  disabled?: boolean
}) {
  const chosen = modelChoiceOf(choices, value)
  const groups = byProvider(choices?.models ?? [])
  const select = (
    <select
      value={value}
      disabled={disabled || !choices}
      aria-label={compact ? label : undefined}
      onChange={(e) => onChange(e.target.value)}
      style={compact ? { maxWidth: 210 } : undefined}
    >
      {/* An empty value means the employee follows its own profile, which may not be the plan's default model. */}
      <option value="">{choices ? 'Bawaan' : 'Memuat pilihan model…'}</option>
      {value && !chosen && <option value={value}>{splitModel(value).model ?? value}</option>}
      {groups.map((g) => (
        <optgroup key={g.name} label={g.name}>
          {g.models.map((m) => (
            <option key={m.key} value={m.key} disabled={!m.allowed}>
              {compact ? m.label : `${m.label} · ${m.plain}`}
              {!m.allowed && m.locked_reason ? ` — ${m.locked_reason}` : ''}
            </option>
          ))}
        </optgroup>
      ))}
    </select>
  )
  if (compact) return select
  return (
    <label className="field">
      <span>{label}</span>
      {select}
    </label>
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
export const defaultModelLabel = (cat?: { default: { model: string | null } } | null) => `Bawaan${cat?.default.model ? ` (${cat.default.model})` : ''}`
const EFFORT_MAIN: [string, string][] = [['low', 'Rendah'], ['medium', 'Sedang'], ['high', 'Tinggi']]
const EFFORT_ADV: [string, string][] = [['none', 'Tidak berpikir'], ['minimal', 'Minimal'], ['xhigh', 'Sangat tinggi']]
export function EffortSelect({ value, onChange, disabled }: { value: string; onChange: (v: string) => void; disabled?: boolean }) {
  const [cat, setCat] = useState<Awaited<ReturnType<typeof api.models>> | null>(null)
  useEffect(() => {
    let live = true
    api.models().then((c) => live && setCat(c), () => {}) // the label then says "ikut provider"; ModelSelect shows the error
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
