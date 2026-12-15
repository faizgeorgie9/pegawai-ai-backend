// Beranda nudge: while optional Profil Bisnis values are empty, one calm card offers to complete them.
// Dismissible per account; it never blocks a task and never returns once the owner closes it.
import { useCallback, useState } from 'react'
import { api } from './bff'
import { hideReminder, reminderHidden } from './onboarding-start'
import { useLoad } from './ui-basic'
import './start.css'

export function ProfileReminder() {
  const [hidden, setHidden] = useState(reminderHidden)
  const fn = useCallback(() => (hidden ? Promise.resolve(null) : api.businessProfile()), [hidden])
  const read = useLoad(fn)
  if (read.state !== 'ok' || !read.data || hidden) return null
  const { fields, values } = read.data
  const missing = fields.some((f) => !f.required && !(values[f.key] ?? '').trim())
  if (!missing) return null
  return (
    <section className="panel-card dash-remind" aria-labelledby="profil-bisnis-h">
      <div className="dash-remind-text">
        <h2 id="profil-bisnis-h">Lengkapi Profil Bisnis agar pegawai lebih paham usaha Anda</h2>
        <p className="quiet">Bidang usaha, jam buka, dan hal lain membuat jawaban pegawai lebih tepat. Boleh diisi kapan saja.</p>
      </div>
      <div className="dash-remind-actions">
        <a className="btn soft" href="#/pengaturan/profil-bisnis">
          Lengkapi Profil Bisnis
        </a>
        <button
          type="button"
          className="btn link"
          onClick={() => {
            hideReminder()
            setHidden(true)
          }}
        >
          Tutup
        </button>
      </div>
    </section>
  )
}
