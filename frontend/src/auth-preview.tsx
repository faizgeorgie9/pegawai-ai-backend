import { useEffect, useRef, useState } from 'react'
import { AiGlyph, AiTyping, StreamText } from './ai-alive'
import { motionReduced } from './motion'

// The calm sample conversation on the right of every auth screen. Static fixture only: no BFF call, no
// model, nothing saved. Rian thinks, then answers word by word; "Tanya Rian lagi" replays the moment.

const GREETING = 'Selamat pagi, Bu Sari. Mau saya siapkan apa hari ini?'
const QUESTION = 'Promo akhir pekan apa yang cocok?'
const ANSWER =
  'Paket kopi susu dan roti bakar, diskon 15% — paling ramai Sabtu pagi. Saya siapkan caption dan teks papan tulisnya?'
const WORDS = ANSWER.match(/\S+/g)?.length ?? 0

type Phase = 'thinking' | 'reply' | 'done'

export default function AuthPreview() {
  const [run, setRun] = useState(0)
  const [phase, setPhase] = useState<Phase>('thinking')
  const thread = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const reduce = motionReduced()
    setPhase('thinking')
    const think = window.setTimeout(() => setPhase('reply'), reduce ? 250 : 1000)
    const finish = window.setTimeout(() => setPhase('done'), reduce ? 500 : 1000 + 110 + WORDS * 34 + 520)
    return () => {
      window.clearTimeout(think)
      window.clearTimeout(finish)
    }
  }, [run])

  // A long answer on a short window keeps its last line in view.
  useEffect(() => {
    const el = thread.current
    if (el) el.scrollTop = el.scrollHeight
  }, [phase])

  const glyph = phase === 'thinking' ? 'thinking' : phase === 'reply' ? 'working' : 'done'

  return (
    <>
      <style>{`
        .ap-head { display: flex; align-items: center; gap: 10px; padding: 16px 18px; border-bottom: 1px solid var(--rule); }
        .ap-avatar { display: grid; place-items: center; width: 34px; height: 34px; flex: none; border-radius: 50%; background: var(--accent-wash); color: var(--accent-ink); font-size: 14px; font-weight: 700; }
        .ap-who { display: flex; flex-direction: column; min-width: 0; line-height: 1.25; }
        .ap-who b { font-size: 14px; font-weight: 600; }
        .ap-who small { overflow: hidden; color: var(--muted); font-size: 12px; text-overflow: ellipsis; white-space: nowrap; }
        .ap-glyph { margin-left: auto; color: var(--text); }
        .ap-thread { flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; padding: 18px; scrollbar-width: thin; }
        /* Daftar's form is taller than three sample bubbles: centre them in the panel instead of leaving a
           third of the column empty under them (P2-14). Auto margins collapse when the thread must scroll. */
        .ap-thread > :first-child { margin-top: auto; }
        .ap-thread > :last-child { margin-bottom: auto; }
        .ap-msg { max-width: 90%; padding: 10px 12px; border-radius: 14px; font-size: 14px; line-height: 1.5; overflow-wrap: anywhere; animation: ap-in 420ms var(--spring) both; }
        .ap-msg.ai { align-self: flex-start; background: var(--surface); color: var(--text); border-bottom-left-radius: 4px; }
        .ap-msg.owner { align-self: flex-end; background: var(--accent-wash); color: var(--accent-ink); border-bottom-right-radius: 4px; }
        .ap-thinking { align-self: flex-start; padding: 4px 2px; animation: ap-in 300ms var(--ease) both; }
        .ap-actions { flex: none; padding: 0 18px 12px; }
        .ap-replay { width: 100%; height: 40px; background: var(--surface); border-color: var(--border); }
        .ap-foot { flex: none; padding: 0 18px 16px; color: var(--muted); font-size: 12px; line-height: 1.4; text-align: center; }
        @keyframes ap-in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
        @media (prefers-reduced-motion: reduce) {
          .ap-msg, .ap-thinking { animation: none !important; }
        }
      `}</style>

      <div className="ap-head">
        <span className="ap-avatar" aria-hidden="true">
          R
        </span>
        <span className="ap-who">
          <b>Rian</b>
          <small>Penulis menu &amp; caption</small>
        </span>
        <AiGlyph className="ap-glyph" state={glyph} size={24} />
      </div>

      <div className="ap-thread" ref={thread} role="log" aria-label="Contoh percakapan">
        <p className="ap-msg ai">{GREETING}</p>
        <p className="ap-msg owner">{QUESTION}</p>
        {phase === 'thinking' ? (
          <div className="ap-thinking">
            <AiTyping label="Rian sedang menulis" size={18} />
          </div>
        ) : (
          <p className="ap-msg ai" key={run}>
            <StreamText text={ANSWER} />
          </p>
        )}
      </div>

      <div className="ap-actions">
        <button type="button" className="btn soft ap-replay" onClick={() => setRun((n) => n + 1)}>
          Tanya Rian lagi
        </button>
      </div>
      <p className="ap-foot">Contoh percakapan · bukan data asli</p>
    </>
  )
}
