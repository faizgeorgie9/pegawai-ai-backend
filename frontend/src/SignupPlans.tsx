import type { Plan } from './bff'

// The plan cards on the signup screen. Kept in its own chunk: the login screen (first paint) does not need
// them, and a plan only exists on Daftar. The numbers come from the BFF catalog, never from this file.
const NOTES: Record<string, string> = {
  starter: 'Untuk usaha kecil yang baru mulai.',
  pro: 'Untuk usaha yang makin ramai.',
  bisnis: 'Untuk tim besar dan banyak pelanggan.',
}

export default function SignupPlans({ plans, plan, onPick }: { plans: Plan[]; plan: string; onPick: (id: string) => void }) {
  return (
    <div className="plan-choices" role="radiogroup" aria-label="Pilih paket">
      {plans.map((p) => (
        <label key={p.id} className="plan-option" data-on={plan === p.id || undefined}>
          <input type="radio" name="signup-plan" value={p.id} checked={plan === p.id} onChange={() => onPick(p.id)} />
          <span className="plan-option-body">
            <b>{p.name}</b>
            <small>{NOTES[p.id] ?? 'Paket untuk usaha Anda.'}</small>
            <span className="plan-option-limits">
              <span>
                <span className="num">{p.max_bots}</span> pegawai AI
              </span>
              <span>
                <span className="num">{p.max_groups}</span> grup
              </span>
              <span>
                <span className="num">{p.max_members}</span> kursi
              </span>
            </span>
          </span>
        </label>
      ))}
    </div>
  )
}
