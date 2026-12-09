import type { Plan } from './bff'
import { useStagger } from './motion'

// The plan cards on the signup screen. Kept in its own chunk: the login screen (first paint) does not need
// them, and a plan only exists on Daftar. The numbers come from the BFF catalog, never from this file.
const NOTES: Record<string, string> = {
  starter: 'Untuk usaha kecil yang baru mulai.',
  pro: 'Untuk usaha yang makin ramai.',
  bisnis: 'Untuk tim besar dan banyak pelanggan.',
}

export default function SignupPlans({ plans, plan, onPick }: { plans: Plan[]; plan: string; onPick: (id: string) => void }) {
  const cards = useStagger<HTMLDivElement>()

  return (
    <div className="plan-choices" role="radiogroup" aria-label="Pilih paket" data-stagger ref={cards}>
      <style>{`
        .plan-choices { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 8px; }
        .plan-item { display: flex; min-width: 0; }
        .plan-option { display: flex; align-items: flex-start; gap: 8px; width: 100%; padding: 10px 12px; border: 1px solid var(--border); border-radius: var(--radius-control); background: var(--surface); cursor: pointer; }
        .plan-option[data-on] { border-color: var(--accent); background: var(--accent-soft); }
        .plan-option input { flex: none; width: 18px; height: 18px; margin: 1px 0 0; }
        .plan-option-body { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
        .plan-option-body b { font-size: 15px; font-weight: 600; }
        .plan-option-body small { font-size: 12px; line-height: 1.4; color: var(--muted); }
        .plan-option-limits { display: flex; flex-direction: column; gap: 1px; margin-top: 2px; font-size: 12px; color: var(--text); }
        @media (max-width: 560px) {
          .plan-choices { grid-template-columns: minmax(0, 1fr); }
        }
      `}</style>
      {plans.map((p) => (
        <div className="plan-item" key={p.id}>
          <label className="plan-option lift" data-on={plan === p.id || undefined}>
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
                  <span className="num">{p.max_seats}</span> kursi
                </span>
              </span>
            </span>
          </label>
        </div>
      ))}
    </div>
  )
}
