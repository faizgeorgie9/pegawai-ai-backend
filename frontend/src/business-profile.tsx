// K8 · Profil Bisnis: what every package employee reads about the business. Light by design: only
// "Nama usaha" is required, and the onboarding step asks just that plus an optional contact. Used in
// #/mulai before the first employee and later in Pengaturan. Plain Indonesian only; the labels and help
// text come from the BFF so one list stays authoritative.
import { useCallback, useEffect, useRef, useState } from 'react'
import { api, errText } from './bff'
import type { BusinessProfile, BusinessProfileField } from './bff'
import { useData } from './data'
import { markNamed } from './Onboarding'
import { ErrorLine } from './ui'
import { Preparing } from './ai-alive'
import { Opt, useLoad } from './ui-basic'

const MAX = 500

// Exported for the tests and for the onboarding screen, which checks before it sends anything.
export function validateProfile(values: Record<string, string>, fields: BusinessProfileField[]): Record<string, string> {
  const errs: Record<string, string> = {}
  for (const f of fields) {
    const v = (values[f.key] ?? '').trim()
    if (f.required && !v) errs[f.key] = `${f.label || 'Isian ini'} wajib diisi.`
    else if (v.length > MAX) errs[f.key] = `${f.label || 'Isian ini'} maksimal ${MAX} karakter.`
  }
  return errs
}

const requiredFirst = (fields: BusinessProfileField[]) => [...fields].sort((a, b) => Number(b.required) - Number(a.required))
// What the short onboarding step asks: the one required field and the optional escalation contact.
const LIGHT_KEYS = ['brand_name', 'kontak_eskalasi']

interface Props {
  submitLabel?: string
  intro?: string
  /** Onboarding's short form: "Nama usaha" and the optional contact only, no fold of extra fields. */
  light?: boolean
  /** Suggested brand name (the account's company name) while the field is still empty. */
  brandPrefill?: string
  onSaved?: (p: BusinessProfile) => void
}

export function BusinessProfileForm({ submitLabel = 'Simpan Profil Bisnis', intro, light, brandPrefill, onSaved }: Props) {
  const fn = useCallback(() => api.businessProfile(), [])
  const read = useLoad(fn)
  const [values, setValues] = useState<Record<string, string>>({})
  const [tried, setTried] = useState(false)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const [saved, setSaved] = useState(false)
  const prefilled = useRef(false)
  // Fresh data from the server resets the form in the same render (not in an effect, which could run after a fast
  // first submit and wipe its validation messages).
  const [seen, setSeen] = useState<BusinessProfile | undefined>()
  if (read.state === 'ok' && read.data && read.data !== seen) {
    setSeen(read.data)
    setValues(read.data.values)
    setTried(false)
    setSaved(false)
  }

  // The account already has a company name; offer it as the brand name until the owner types their own.
  useEffect(() => {
    const prefill = (brandPrefill ?? '').trim()
    if (prefilled.current || !prefill || read.state !== 'ok') return
    prefilled.current = true
    setValues((v) => ((v.brand_name ?? '').trim() ? v : { ...v, brand_name: prefill }))
  }, [brandPrefill, read.state])

  if (read.state === 'loading') return <Preparing what="profil bisnis" min={200} />
  if (read.state === 'error' || !read.data) {
    return <ErrorLine text={read.error || 'Profil Bisnis belum bisa dimuat.'} onRetry={read.retry} />
  }

  const ordered = requiredFirst(read.data.fields)
  const fields = light ? ordered.filter((f) => LIGHT_KEYS.includes(f.key)) : ordered
  const errs = tried ? validateProfile(values, read.data.fields) : {}
  const set = (key: string, value: string) => {
    setValues((v) => ({ ...v, [key]: value }))
    setSaved(false)
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setTried(true)
    if (Object.keys(validateProfile(values, read.data!.fields)).length) return
    setBusy(true)
    setProblem('')
    try {
      const p = await api.saveBusinessProfile(values)
      setValues(p.values)
      setSaved(true)
      onSaved?.(p)
    } catch (err) {
      setProblem(errText(err))
    } finally {
      setBusy(false)
    }
  }

  const field = (f: BusinessProfileField) => (
    <label className="field bp-field" key={f.key}>
      <span>
        {f.label}
        {f.required ? <em className="req">wajib</em> : <Opt />}
      </span>
      {f.key === 'business_description' ? (
        <textarea
          value={values[f.key] ?? ''}
          rows={4}
          maxLength={MAX}
          placeholder={f.default || undefined}
          aria-invalid={!!errs[f.key]}
          onChange={(e) => set(f.key, e.target.value)}
        />
      ) : (
        <input
          value={values[f.key] ?? ''}
          maxLength={MAX}
          autoComplete="off"
          placeholder={f.default || undefined}
          aria-invalid={!!errs[f.key]}
          onChange={(e) => set(f.key, e.target.value)}
        />
      )}
      {f.help && <small className="quiet">{f.help}</small>}
      {errs[f.key] && (
        <small className="err" role="alert">
          {errs[f.key]}
        </small>
      )}
    </label>
  )

  const required = fields.filter((f) => f.required)
  const optional = fields.filter((f) => !f.required)

  return (
    <form className="bp-form" onSubmit={(e) => void submit(e)} noValidate>
      {intro && <p className="quiet">{intro}</p>}
      {light && <div className="fields bp-fields">{fields.map(field)}</div>}
      {!light && <div className="fields bp-fields">{required.map(field)}</div>}
      {!light && optional.length > 0 && (
        <details className="bp-optional">
          <summary>Isian tambahan (opsional)</summary>
          <p className="quiet small">Boleh dikosongkan. Pegawai memakai nilai bawaan yang wajar.</p>
          <div className="fields bp-fields">{optional.map(field)}</div>
        </details>
      )}
      {problem && (
        <p className="problem-bar" role="alert">
          {problem}
        </p>
      )}
      <div className="form-actions">
        <button type="submit" className="btn primary" disabled={busy}>
          {busy ? 'Menyimpan...' : submitLabel}
        </button>
        {saved && (
          <span className="pill ok" role="status">
            Tersimpan
          </span>
        )}
      </div>
    </form>
  )
}

// Pengaturan > Profil Bisnis. Same form, with one sentence on who reads it.
// "Nama usaha" is the only business name in the app: the name above the menu follows it, and the onboarding
// "Isi nama bisnis" step is satisfied by the same save.
export function BusinessProfileSection() {
  const { settings, saveSettings } = useData()
  return (
    <div className="set-sec">
      <h2>Profil Bisnis</h2>
      <p className="quiet">Dibaca semua pegawai siap pakai. Isi sekali; ubah di sini kapan saja.</p>
      <BusinessProfileForm
        brandPrefill={settings.company_name}
        intro="Hanya Nama usaha yang wajib. Isian lain boleh dikosongkan; pegawai memakai nilai bawaan yang wajar."
        onSaved={(p) => {
          const brand = (p.values.brand_name ?? '').trim()
          if (!brand || brand === settings.company_name) return
          markNamed()
          void saveSettings({ company_name: brand }).catch(() => {
            /* the profile is saved; the menu name catches up on the next save */
          })
        }}
      />
    </div>
  )
}
