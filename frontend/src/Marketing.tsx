import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useData } from './data'
import type { Attachment, Bot } from './bff'
import { AttachmentList } from './attachments'
import ProductPicker from './ProductPicker'
import { AnswerDetails, MarketingCard, Provenance } from './ResultCards'
import { instructionsFor, parseMarketing, stripBlock } from './results'
import { LiveDraft } from './LiveSteps'
import type { ContextRef, MarketingKind, MarketingResult, Parsed } from './results'
import { useRun } from './useRun'
import { Dialog, ErrorLine, I, Icon } from './ui'
import { Preparing } from './ai-alive'
import { Empty, PageHead } from './ui-basic'
import './pages.css'
import './workspace.css'
import { ConfirmSwitch, OpenInChat, RunBar, Switch, hhmm, teamBots } from './ws-common'

const STAGES = [
  '1. Strategi & Distribusi',
  '2. Naskah & Storytelling',
  '3. Desain Grafis & Motion',
  '4. Video Vertikal & UGC',
  '5. Review & Persetujuan',
] as const

// The stepper shows short, everyday words; STAGES stays as the agent's stage id.
const STAGE_LABELS = ['Strategi', 'Naskah', 'Desain', 'Video', 'Persetujuan'] as const

const KIND: MarketingKind[] = ['brief', 'plan', 'content', 'review', 'revision']
const CHANNELS = ['Instagram', 'TikTok', 'WhatsApp', 'Website / marketplace']
const CONTENT_TYPES = [
  'Feed Carousel (4:5 Portrait)',
  'Caption Instagram',
  'Copy promosi',
  'Headline',
  'Deskripsi produk',
  'Skrip Reels',
]
const CONTENT_TYPE_LABELS: Record<string, string> = {
  'Feed Carousel (4:5 Portrait)': 'Postingan geser Instagram (4:5)',
  'Caption Instagram': 'Caption Instagram',
  'Copy promosi': 'Teks promosi',
  Headline: 'Judul',
  'Deskripsi produk': 'Deskripsi produk',
  'Skrip Reels': 'Naskah Reels',
}

interface AgentInfo {
  id: string
  name: string
  role: string
  tagline: string
  badgeColor: string
  modelInfo: string
}

const AGENTS: AgentInfo[] = [
  { id: 'cre-01', name: 'Penyusun strategi', role: 'Strategi konten', tagline: 'Menentukan tema konten, siapa yang dituju, dan rencana tayang di tiap kanal', badgeColor: 'var(--c-amber)', modelInfo: '' },
  { id: 'cre-02', name: 'Penulis naskah', role: 'Naskah & caption', tagline: 'Menulis naskah, pembuka singkat, dan caption untuk setiap kanal', badgeColor: 'var(--c-rose)', modelInfo: '' },
  { id: 'cre-03', name: 'Perancang visual', role: 'Desain', tagline: 'Menyusun tata letak dan gambar untuk postingan', badgeColor: 'var(--c-teal)', modelInfo: '' },
  { id: 'cre-04', name: 'Pembuat video', role: 'Video', tagline: 'Menyusun alur video pendek dan panduan pengambilan gambar', badgeColor: 'var(--c-indigo)', modelInfo: '' },
  { id: 'human', name: 'Anda', role: 'Pemeriksa akhir', tagline: 'Memeriksa kepatuhan katalog resmi dan memberi persetujuan', badgeColor: 'var(--c-green)', modelInfo: 'Diperiksa manusia' },
]

interface Output {
  id: string
  stage: number
  agentId: string
  agentName: string
  n: number // version within the stage
  label: string
  text: string
  parsed: Parsed<MarketingResult>
  structured: boolean
  refs: ContextRef[]
  runId: string
  at: Date
  attachments: Attachment[] // files the agent produced in this run (images, video, documents)
}

const blankForm = {
  objective: '',
  product: '',
  channel: '',
  contentType: '',
  count: '5',
  audience: '',
  tone: '',
  keyMessage: '',
  cta: '',
  period: '',
  promoFacts: '',
  forbidden: '',
  unknowns: '',
}

type Form = typeof blankForm

const COLORBOX_SAMPLE: Form = {
  objective: 'Meningkatkan ketertarikan produk melalui inspirasi styling OOTD kuliah (Campus Lookbook) di Instagram',
  product: 'Oversize Long Sleeve Checks Blazer (Rp 299.900 - DUSTY OLIVE)',
  channel: 'Instagram',
  contentType: 'Feed Carousel (4:5 Portrait)',
  count: '5',
  audience: 'Remaja/Pemuda Gen Z terutama perempuan (18-25 tahun, Colorbox Babes)',
  tone: 'Fun, effortless, confident, ramah, dan mendukung self-expression #NeverJustOneThing',
  keyMessage: 'Formula styling kampus effortless: paduan blazer checks oversize & denim chic yang standout seharian tanpa ribet',
  cta: 'Cek katalog lengkap dan ukuran di website resmi colorbox.co.id atau gerai terdekat',
  period: '18 November - 22 November 2026',
  promoFacts: 'Koleksi New Arrivals Colorbox 2026 (tanpa promo diskon fiktif)',
  forbidden: 'Jangan mengarang promo, potongan harga fiktif, stok, atau bahan kain yang tidak tercantum di katalog resmi',
  unknowns: 'Pilihan varian warna tambahan di luar katalog resmi',
}

const FIELDS: [keyof Form, string][] = [
  ['audience', 'Target audiens & demografi'],
  ['tone', 'Brand voice & nada bahasa'],
  ['keyMessage', 'Pesan utama / angle styling'],
  ['cta', 'Call to Action (CTA)'],
  ['period', 'Periode kampanye'],
  ['promoFacts', 'Fakta promo / harga katalog'],
  ['forbidden', 'Batasan & klaim terlarang'],
  ['unknowns', 'Hal yang belum diketahui'],
]

// Plain words for the form; FIELDS stays as the brief sent to the agent.
const FIELD_LABELS: Partial<Record<keyof Form, string>> = {
  tone: 'Gaya bahasa merek',
  keyMessage: 'Pesan utama',
  cta: 'Ajakan bertindak',
}

// Real files the agents produced (stage 3 in the UI). The model's markdown images are no longer scraped: only a
// file the run actually returned is shown. A rerun may repeat a file, so one entry per id; newest run first.
function attachmentsOf(outs: Output[], stage: number): Attachment[] {
  const seen = new Set<string>()
  const list: Attachment[] = []
  for (const o of [...outs].reverse()) {
    if (o.stage !== stage) continue
    for (const a of o.attachments) {
      if (seen.has(a.id)) continue
      seen.add(a.id)
      list.push(a)
    }
  }
  return list
}

function validate(f: Form): Partial<Record<keyof Form, string>> {
  const e: Partial<Record<keyof Form, string>> = {}
  if (!f.objective.trim()) e.objective = 'Tujuan kampanye wajib diisi.'
  if (!f.product.trim()) e.product = 'Produk acuan wajib diisi.'
  if (!f.channel) e.channel = 'Pilih kanal media sosial.'
  if (!f.contentType) e.contentType = 'Pilih tipe format konten.'
  const n = Number(f.count)
  if (!f.count.trim()) e.count = 'Jumlah slide wajib diisi.'
  else if (!Number.isInteger(n) || n < 1 || n > 10) e.count = 'Isi angka bulat 1 sampai 10.'
  return e
}

// The Colorbox workspace keeps its campaign brief; every other workspace is briefed with its own facts only.
function briefPrompt(f: Form, brand: string, colorbox: boolean): string {
  const row = (k: string, v: string) => (v.trim() ? `${k}: ${v.trim()}\n` : '')
  const head = colorbox ? 'Ini brief kampanye resmi dari tim marketing Colorbox Indonesia:\n\n' : `Ini brief kampanye ${brand}:\n\n`
  const tail = colorbox
    ? '\nContent Strategist (@contentstrategist / CRE-01), tolong periksa brief ini, tentukan pilar gaya (Urban/Romantic/Chic), rumuskan 3 opsi konsep konten (Opsi A/B/C) dari katalog resmi Colorbox (product-catalog.md), siapkan matriks distribusi omnichannel, lalu delegasikan langsung ke @copywriter (CRE-02).'
    : `\nSusun strategi konten dari brief ini: tentukan gaya pesan, rumuskan 3 opsi konsep, dan siapkan rencana tayang di tiap kanal. Pakai hanya fakta dari Profil Bisnis dan materi pengetahuan ${brand}; jangan mengarang produk, harga, atau promo.`
  return (
    head +
    row('Tujuan Kampanye', f.objective) +
    row(colorbox ? 'Produk Acuan (Katalog Resmi)' : 'Produk Acuan', f.product) +
    row('Kanal Media Sosial', f.channel) +
    row('Format Konten', f.contentType) +
    row('Jumlah Output/Slide', f.count) +
    FIELDS.map(([k, l]) => row(fieldLabel(k, l, colorbox), f[k])).join('') +
    tail
  )
}

// The same buyer words everywhere; only the catalog wording is the Colorbox example's.
const fieldLabel = (k: keyof Form, fallback: string, colorbox: boolean) =>
  k === 'promoFacts' && !colorbox ? 'Fakta promo / harga' : FIELD_LABELS[k] ?? fallback

function copyPrompt(brand: string, colorbox: boolean): string {
  return colorbox
    ? 'Content & Copywriter (@copywriter / CRE-02), berdasarkan strategi dari CRE-01, susun storytelling kreatif kampanye #NeverJustOneThing. Buat hook 3 detik pembuka yang memikat, on-screen microcopy minimalis (1-2 kata, tanpa harga pada kanvas), caption Instagram lengkap dengan harga resmi katalog dan hashtag resmi, serta narasi spoken script natural untuk video/UGC. Lalu delegasikan ke @motiondesigner (CRE-03) dan @videougc (CRE-04).'
    : `Penulis naskah, berdasarkan strategi di atas, susun naskah kampanye ${brand}. Buat pembuka 3 detik, teks pendek untuk gambar (1-2 kata, tanpa harga), caption lengkap, dan naskah video. Pakai hanya fakta dari Profil Bisnis dan materi pengetahuan ${brand}; jangan mengarang harga atau promo.`
}

function motionPrompt(brand: string, colorbox: boolean): string {
  return colorbox
    ? 'Graphic & Motion Designer (@motiondesigner / CRE-03), rancang arsitektur visual 5 slide Instagram Feed Carousel format 4:5 Portrait (1080x1350 px PNG) dan kinetic typography secara bespoke tanpa template baku (ZERO CANNED TEMPLATES). Jaga foto produk asli Colorbox dari folder images/ dengan rasio alami terkunci (contain mode, tidak gepeng) dan bebas noise wireframe/dots. Susun Master AI Visual Prompts fotorealistik untuk model openai/gpt-image-2 (OpenCode Zen) dan render gambar final. Lalu serahkan ke Video & UGC Creator (@videougc / CRE-04).'
    : `Perancang visual, rancang tata letak slide Instagram format 4:5 Portrait (1080x1350 px) dan arah tipografinya. Susun panduan visual dan render gambar final untuk ${brand}. Jangan memakai foto atau logo merek lain.`
}

function videoPrompt(brand: string, colorbox: boolean): string {
  return colorbox
    ? 'Video & UGC Creator (@videougc / CRE-04), kembangkan konsep video vertikal 9:16 (durasi 15-30 detik) untuk Reels/TikTok/Shorts. Susun storyboard visual dinamis, panduan talent kreator UGC (try-on shot list produk Colorbox resmi, ekspresi natural, framing vertikal), narasi percakapan santai, dan kurasi audio trending serta audio pacing/SFX. Serahkan seluruh materi lengkap ke @contentstrategist (CRE-01) dan Tim Reviewer Manusia.'
    : `Pembuat video, kembangkan konsep video vertikal 9:16 (15-30 detik) untuk Reels/TikTok/Shorts. Susun storyboard, panduan pengambilan gambar, narasi santai, dan pacing audio untuk ${brand}.`
}

export default function Marketing() {
  const { bots, loadState, error, reload } = useData()
  const team = teamBots(bots, 'marketing')
  const [agent, setAgent] = useState('cre-01')
  const [pending, setPending] = useState('')
  const dirty = useRef(false)
  const cur = team.find((b) => b.id === agent) ?? team.find((b) => b.id === 'cre-01') ?? team[0]

  return (
    <section className="page ws" data-team="marketing">
      <PageHead
        title="Buat konten"
        sub="Isi formulir singkat; pegawai AI menyusun strategi, naskah, desain, dan video." 
        actions={cur ? <span className="pill ok">Alur 4 pegawai AI aktif</span> : undefined}
      />
      {!cur ? (
        loadState === 'error' ? (
          <ErrorLine text={error} onRetry={reload} />
        ) : loadState === 'ok' ? (
          <Empty title="Belum ada pegawai untuk membuat konten">Alur ini butuh pegawai di bagian pemasaran. Buat pegawainya di halaman Pegawai AI.</Empty>
        ) : (
          <Preparing what="data pemasaran" min={240} />
        )
      ) : (
        <Workspace key={cur.id} leadBot={cur} onDirty={(v) => (dirty.current = v)} />
      )}
      {pending && (
        <ConfirmSwitch
          onYes={() => {
            dirty.current = false
            setAgent(pending)
            setPending('')
          }}
          onNo={() => setPending('')}
        />
      )}
    </section>
  )
}

function Workspace({ leadBot, onDirty }: { leadBot: Bot; onDirty: (v: boolean) => void }) {
  const { me, bots } = useData()
  const colorbox = me?.user.colorbox === true // the Colorbox example keeps its campaign brief and catalog
  const brand = me?.user.workspace_name || 'usaha Anda'
  // The Colorbox example runs its four named employees; every other workspace runs its own marketing team (the same
  // employee when it has only one).
  const team = teamBots(bots, 'marketing')
  const botFor = (stage: number) => (colorbox ? `cre-0${stage + 1}` : team[stage]?.id ?? team[0]?.id ?? leadBot.id)
  const run = useRun(leadBot.id)
  const [structured, setStructured] = useState(false)
  const [stage, setStage] = useState(0)
  const [form, setForm] = useState<Form>(blankForm)
  const [tried, setTried] = useState(false)
  const [outs, setOuts] = useState<Output[]>([])
  const [view, setView] = useState('')
  const [sid, setSid] = useState('')
  const sidRef = useRef('')
  const counts = useRef<Record<number, number>>({})
  const [last, setLast] = useState<(() => void) | null>(null)
  const stepperRef = useRef<HTMLOListElement>(null)
  const [confirmAll, setConfirmAll] = useState(false)

  // Auto-cascade execution state
  const [cascading, setCascading] = useState(false)
  const [cascadeMsg, setCascadeMsg] = useState('')

  // Human Review State (Stage 5): nothing is checked before there is a result to check.
  const [checklist, setChecklist] = useState({
    catalogFact: false,
    noFabricHallucination: false,
    ratio45: false,
    brandTone: false,
    officialCTA: false,
  })
  const [decision, setDecision] = useState<'pending' | 'approved' | 'revision' | 'rejected'>('pending')
  const [reviewNotes, setReviewNotes] = useState('')
  const [approvedAt, setApprovedAt] = useState<Date | null>(null)

  const errs = validate(form)
  const hasWork = outs.length > 0 || JSON.stringify(form) !== JSON.stringify(blankForm)
  useEffect(() => {
    onDirty(hasWork)
  }, [hasWork, onDirty])

  // On a phone the six stages are one scrolling row: keep the current one in view.
  useEffect(() => {
    if (!window.matchMedia('(max-width: 640px)').matches) return
    stepperRef.current?.querySelector<HTMLElement>('[aria-current="step"]')?.scrollIntoView({ inline: 'center', block: 'nearest' })
  }, [stage])

  const stageDone = (i: number) => {
    if (i < 4) return outs.some((o) => o.stage === i)
    return decision === 'approved'
  }

  async function executeAgent(st: number, botId: string, prompt: string, label: string): Promise<Output | null> {
    setLast(() => () => void executeAgent(st, botId, prompt, label))
    const kind = KIND[Math.min(st, KIND.length - 1)]
    const r = await run.send(prompt, {
      botId,
      sid: sidRef.current || undefined,
      instructions: structured ? instructionsFor(kind) : undefined,
      ctx: { workflow: 'marketing', stage: STAGES[st].toLowerCase() },
    })
    if (r.status === 'idle') return null
    if (r.sid) {
      sidRef.current = r.sid
      setSid(r.sid)
    }
    if (r.status !== 'done') return null
    const parsed: Parsed<MarketingResult> = structured
      ? parseMarketing(r.text, kind)
      : { text: r.text.trim(), result: null, state: 'none', raw: '' }
    const n = (counts.current[st] = (counts.current[st] ?? 0) + 1)
    const agentObj = AGENTS[st]
    const o: Output = {
      id: `${st}-${n}`,
      stage: st,
      agentId: botId,
      agentName: agentObj?.name ?? botId,
      n,
      label,
      text: r.text.trim(),
      parsed,
      structured,
      refs: r.result.refs,
      runId: r.runId,
      at: new Date(),
      attachments: r.attachments,
    }
    setOuts((cur) => [...cur, o])
    setView(o.id)
    setStage(st)
    return o
  }

  function submitBrief(e: React.FormEvent) {
    e.preventDefault()
    setTried(true)
    const invalid = validate(form)
    if (Object.keys(invalid).length) {
      const first = (['objective', 'product', 'channel', 'contentType', 'count'] as (keyof Form)[]).find((k) => invalid[k])
      if (first) window.requestAnimationFrame(() => document.getElementById(`mk-${first}`)?.focus())
      return
    }
    if (run.busy) return
    void executeAgent(0, botFor(0), briefPrompt(form, brand, colorbox), 'Strategi & Konsep')
  }

  function callCopywriter() {
    void executeAgent(1, botFor(1), copyPrompt(brand, colorbox), 'Naskah & Copywriting')
  }

  function callMotionDesigner() {
    void executeAgent(2, botFor(2), motionPrompt(brand, colorbox), 'Desain Grafis & Motion')
  }

  function callVideoUgc() {
    void executeAgent(3, botFor(3), videoPrompt(brand, colorbox), 'Video Vertikal & UGC')
  }

  // Four paid agent runs start from one click: ask first.
  function askRunAll() {
    if (!run.busy && !cascading) setConfirmAll(true)
  }

  function startRunAll() {
    setConfirmAll(false)
    void runAutoCascade()
  }

  async function runAutoCascade() {
    if (run.busy || cascading) return
    setTried(true)
    if (Object.keys(errs).length) return

    setCascading(true)
    try {
      // Step 1: Content Strategist (CRE-01)
      setCascadeMsg('Langkah 1 dari 4: menyusun strategi konten...')
      setStage(0)
      const stratOut = await executeAgent(0, botFor(0), briefPrompt(form, brand, colorbox), 'Strategi & Distribusi')
      if (!stratOut) throw new Error('Penyusun strategi belum selesai. Coba lagi.')

      // Step 2: Content & Copywriter (CRE-02)
      setCascadeMsg('Langkah 2 dari 4: menulis naskah dan caption...')
      setStage(1)
      const copyOut = await executeAgent(1, botFor(1), copyPrompt(brand, colorbox), 'Naskah & Copywriting')
      if (!copyOut) throw new Error('Penulis naskah belum selesai. Coba lagi.')

      // Step 3: Graphic & Motion Designer (CRE-03)
      setCascadeMsg('Langkah 3 dari 4: merancang desain dan gambar...')
      setStage(2)
      const motionOut = await executeAgent(2, botFor(2), motionPrompt(brand, colorbox), 'Desain Grafis & Motion')
      if (!motionOut) throw new Error('Perancang visual belum selesai. Coba lagi.')

      // Step 4: Video & UGC Creator (CRE-04)
      setCascadeMsg('Langkah 4 dari 4: menyusun alur video dan panduan gambar...')
      setStage(3)
      const videoOut = await executeAgent(3, botFor(3), videoPrompt(brand, colorbox), 'Video Vertikal & UGC')
      if (!videoOut) throw new Error('Pembuat video belum selesai. Coba lagi.')

      // Finished! Navigate to Stage 4 (Review Manusia)
      setCascadeMsg('Alur selesai. Membuka tahap persetujuan...')
      setStage(4)
    } catch (e) {
      console.error(e)
    } finally {
      setCascading(false)
      setCascadeMsg('')
    }
  }

  function handleDecision(d: 'approved' | 'revision' | 'rejected') {
    setDecision(d)
    if (d === 'approved') {
      setApprovedAt(new Date())
    }
  }

  const inStage = outs.filter((o) => o.stage === stage)
  const shown = outs.find((o) => o.id === view && o.stage === stage) ?? inStage[inStage.length - 1]
  const currentAgent = AGENTS[stage]
  const displayName = currentAgent.name.replace(/\s*\([^)]*\)\s*$/, '')
  const stageFiles = attachmentsOf(outs, 2)
  const allChecked = Object.values(checklist).every(Boolean)
  const revCount = (o: Output) => `v${o.n}`
  const meta = (o: Output) => `${o.agentName} · ${revCount(o)} · ${hhmm(o.at)}`

  return (
    <>
      {sid && (
        <div className="ws-bar">
          <OpenInChat botId={leadBot.id} sid={sid} />
          <span className="quiet small ws-sess">
            Semua pegawai AI memakai percakapan yang sama ({sid.slice(0, 8)}...).
          </span>
        </div>
      )}

      {/* Stepper with 6 Stages */}
      <ol className="mk-stepper" aria-label="Tahap kerja alur marketing" ref={stepperRef}>
        {STAGES.map((_, i) => (
          <li key={STAGE_LABELS[i]} data-link={i > 0 && stageDone(i - 1) ? 'done' : undefined}>
            <button
              type="button"
              aria-current={stage === i ? 'step' : undefined}
              onClick={() => setStage(i)}
              data-done={stageDone(i) || undefined}
            >
              <span className="step-n" aria-hidden="true">
                {stageDone(i) ? <Icon d={I.check} size={14} /> : i + 1}
              </span>
              <span>
                {STAGE_LABELS[i]}
                {stageDone(i) && <span className="sr">, selesai</span>}
              </span>
            </button>
          </li>
        ))}
      </ol>

      {/* Auto-cascade Banner if running */}
      {cascading && (
        <div className="ok-line ws-banner">
          <div className="ws-row">
            <Icon d={I.log} size={18} />
            <div>
              <b>Alur otomatis sedang berjalan</b>
              <p className="small tight">
                {cascadeMsg}
              </p>
            </div>
          </div>
          <button type="button" className="btn soft" onClick={() => run.stop()}>
            Hentikan
          </button>
        </div>
      )}

      <div className="ws-grid" data-solo={inStage.length === 0 || undefined}>
        <div className="ws-main">
          {/* Agent Badge Header for current Stage */}
          <div className="ws-agent-head">
            <div className="ws-row">
              <span className="ws-agent-av" style={{ '--agent-c': currentAgent.badgeColor } as React.CSSProperties} aria-hidden="true">
                {currentAgent.name.slice(0, 2).toUpperCase()}
              </span>
              <div>
                <div className="ws-row ws-row-tight">
                  <b title={currentAgent.name}>{displayName}</b>
                  <span className="pill">{currentAgent.role}</span>
                </div>
                <small className="quiet">{currentAgent.tagline}</small>
              </div>
            </div>

          </div>

          {/* Stage 0: Strategi & Distribusi (CRE-01) */}
          {stage === 0 && (
            <form className="ws-form" onSubmit={submitBrief} noValidate>
              <div className="mk-form-intro">
                <h2>1. Strategi</h2>
                {colorbox && (
                  <button type="button" className="btn link" onClick={() => setForm(COLORBOX_SAMPLE)}>
                    Isi contoh Colorbox (untuk mencoba)
                  </button>
                )}
              </div>

              <div className="mk-grid">
                <Field className="mk-span-6" id="mk-objective" label="Tujuan kampanye" err={tried ? errs.objective : ''}>
                  <input
                    id="mk-objective"
                    value={form.objective}
                    onChange={(e) => setForm({ ...form, objective: e.target.value })}
                    aria-invalid={tried && !!errs.objective}
                    aria-describedby={tried && errs.objective ? 'mk-objective-err' : undefined}
                    placeholder="Contoh: inspirasi gaya kuliah di Instagram"
                  />
                </Field>
                {colorbox ? (
                  <ProductPicker id="mk-product" value={form.product} onChange={(v) => setForm({ ...form, product: v })} error={tried ? errs.product : ''} />
                ) : (
                  <Field className="mk-span-6" id="mk-product" label="Produk acuan" err={tried ? errs.product : ''}>
                    <input
                      id="mk-product"
                      value={form.product}
                      onChange={(e) => setForm({ ...form, product: e.target.value })}
                      aria-invalid={tried && !!errs.product}
                      placeholder="Contoh: kopi susu gula aren 500 ml"
                    />
                  </Field>
                )}
                <Field className="mk-span-2" id="mk-channel" label="Kanal media sosial" err={tried ? errs.channel : ''}>
                  <select
                    id="mk-channel"
                    value={form.channel}
                    onChange={(e) => setForm({ ...form, channel: e.target.value })}
                    aria-invalid={tried && !!errs.channel}
                    aria-describedby={tried && errs.channel ? 'mk-channel-err' : undefined}
                  >
                    <option value="">Pilih kanal</option>
                    {CHANNELS.map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                </Field>
                <Field className="mk-span-2" id="mk-contentType" label="Format konten" err={tried ? errs.contentType : ''}>
                  <select
                    id="mk-contentType"
                    value={form.contentType}
                    onChange={(e) => setForm({ ...form, contentType: e.target.value })}
                    aria-invalid={tried && !!errs.contentType}
                    aria-describedby={tried && errs.contentType ? 'mk-contentType-err' : undefined}
                  >
                    <option value="">Pilih format</option>
                    {CONTENT_TYPES.map((c) => (
                      <option key={c} value={c}>
                        {CONTENT_TYPE_LABELS[c] ?? c}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field className="mk-span-2" id="mk-count" label="Jumlah slide" hint="Isi 1 sampai 10." err={tried ? errs.count : ''}>
                  <input
                    id="mk-count"
                    inputMode="numeric"
                    value={form.count}
                    onChange={(e) => setForm({ ...form, count: e.target.value })}
                    aria-invalid={tried && !!errs.count}
                    aria-describedby={tried && errs.count ? 'mk-count-hint mk-count-err' : 'mk-count-hint'}
                  />
                </Field>
              </div>

              <details className="opts" open={FIELDS.some(([k]) => form[k].trim() !== '') || undefined}>
                <summary>Pengaturan tambahan (audiens, nada bahasa, ajakan, dll.)</summary>
                <div className="fgrid opts-body">
                  {FIELDS.map(([k, l]) => (
                    <Field key={k} id={`mk-${k}`} label={fieldLabel(k, l, colorbox)}>
                      <input id={`mk-${k}`} value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
                    </Field>
                  ))}
                </div>
              </details>

              {tried && Object.keys(errs).length > 0 && (
                <p className="field-err" id="mk-err-summary" role="alert" tabIndex={-1}>
                  Lengkapi {Object.keys(errs).length} kolom wajib di atas sebelum meminta konten.
                </p>
              )}

              <div className="form-actions ws-actions">
                <button
                  className="btn primary"
                  type="submit"
                  disabled={run.busy || cascading}
                  aria-describedby={tried && Object.keys(errs).length > 0 ? 'mk-err-summary' : undefined}
                >
                  Minta konten
                </button>
                <button type="button" className="btn soft" disabled={run.busy || cascading} onClick={askRunAll}>
                  Jalankan semua langkah (4 Pegawai AI)
                </button>
              </div>
            </form>
          )}

          {/* Stage 1: Naskah & Copywriting (CRE-02) */}
          {stage === 1 && (
            <div className="ws-act">
              <h2>2. Naskah</h2>
              <p className="quiet">Pegawai AI menulis pembuka singkat, naskah video, dan caption untuk setiap kanal dari strategi di atas.</p>
              <div className="ws-actions">
                <button className="btn primary" disabled={run.busy || cascading} onClick={callCopywriter}>
                  Minta naskah dan caption
                </button>
                <button type="button" className="btn soft" disabled={run.busy || cascading} onClick={askRunAll}>
                  Jalankan semua langkah (4 Pegawai AI)
                </button>
              </div>
            </div>
          )}

          {/* Stage 2: Desain Grafis & Motion (CRE-03) */}
          {stage === 2 && (
            <div className="ws-act">
              <h2>3. Desain</h2>
              <p className="quiet">Pegawai AI merancang tata letak dan gambar untuk postingan sesuai strategi dan naskah.</p>

              <div className="ws-actions ws-actions-after">
                <button className="btn primary" disabled={run.busy || cascading} onClick={callMotionDesigner}>
                  {run.busy && stage === 2 ? 'Sedang merancang visual...' : 'Minta desain visual & gambar'}
                </button>
                <button type="button" className="btn soft" disabled={run.busy || cascading} onClick={askRunAll}>
                  Jalankan semua langkah (4 Pegawai AI)
                </button>
              </div>

              {/* Only files the run actually returned: a sample path used to 404 on every slide. */}
              {stageFiles.length > 0 ? (
                <>
                  <h3 className="mk-h3">Gambar carousel (1080 × 1350 px)</h3>
                  <AttachmentList items={stageFiles} />
                </>
              ) : (
                <Empty title="Belum ada gambar">Klik tombol di atas untuk membuat desain. Gambar yang dihasilkan muncul di sini.</Empty>
              )}
            </div>
          )}

          {/* Stage 3: Video Vertikal & UGC (CRE-04) */}
          {stage === 3 && (
            <div className="ws-act">
              <h2>4. Video</h2>
              <p className="quiet">Pegawai AI menyusun alur video pendek 9:16 dan panduan pengambilan gambar untuk konten pelanggan.</p>
              <div className="ws-actions">
                <button className="btn primary" disabled={run.busy || cascading} onClick={callVideoUgc}>
                  Minta storyboard video & panduan UGC
                </button>
                <button type="button" className="btn soft" disabled={run.busy || cascading} onClick={askRunAll}>
                  Jalankan semua langkah (4 Pegawai AI)
                </button>
              </div>
            </div>
          )}

          {/* Stage 4: Review Manusia (Human Reviewer) */}
          {stage === 4 && (
            <div className="human-review-card">
              <div className="ws-row ws-row-split">
                <div>
                  <h2 className="tight">5. Periksa dan setujui</h2>
                  <p className="quiet tight">
                    {colorbox
                      ? 'Periksa hasil akhir sebelum carousel dijadwalkan atau diterbitkan di Instagram Colorbox.'
                      : `Periksa hasil akhir sebelum konten dijadwalkan atau diterbitkan untuk ${brand}.`}
                  </p>
                </div>
                <span
                  className={`pill ${
                    decision === 'approved' ? 'ok' : decision === 'revision' ? 'warn' : decision === 'rejected' ? 'bad' : ''
                  }`}
                >
                  Status:{' '}
                  {decision === 'approved'
                    ? 'Disetujui'
                    : decision === 'revision'
                      ? 'Perlu revisi'
                      : decision === 'rejected'
                        ? 'Ditolak'
                        : 'Menunggu pemeriksaan'}
                </span>
              </div>

              {/* Only real result files, never the old sample campaign's images. */}
              <div className="ws-block">
                <b className="small">Pratinjau gambar (4:5)</b>
                {stageFiles.length > 0 ? (
                  <AttachmentList items={stageFiles} />
                ) : (
                  <Empty title="Belum ada gambar untuk diperiksa">Jalankan tahap Desain dulu.</Empty>
                )}
              </div>

              {/* Quality Checklist */}
              <div className="ws-rule">
                <b className="small">Daftar periksa sebelum terbit:</b>
                <div className="review-checklist">
                  <label>
                    <input
                      type="checkbox"
                      checked={checklist.catalogFact}
                      onChange={(e) => setChecklist({ ...checklist, catalogFact: e.target.checked })}
                    />
                    <span>
                      <b>Fakta produk dan harga resmi:</b>{' '}
                      {colorbox
                        ? 'Nama produk dan harga sesuai katalog resmi Colorbox (tanpa diskon karangan atau stok fiktif).'
                        : 'Nama produk dan harga sesuai Profil Bisnis dan materi usaha (tanpa diskon karangan atau stok fiktif).'}
                    </span>
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      checked={checklist.noFabricHallucination}
                      onChange={(e) => setChecklist({ ...checklist, noFabricHallucination: e.target.checked })}
                    />
                    <span>
                      <b>Bahan sesuai katalog:</b>{' '}
                      {colorbox
                        ? 'Tidak menyebut bahan atau komposisi kain yang tidak tercantum di katalog.'
                        : 'Tidak menyebut bahan, ukuran, atau detail yang tidak tercantum di materi usaha.'}
                    </span>
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      checked={checklist.ratio45}
                      onChange={(e) => setChecklist({ ...checklist, ratio45: e.target.checked })}
                    />
                    <span>
                      <b>Ukuran dan proporsi gambar:</b> Kanvas 4:5 (1080 × 1350 px), tanpa tombol antarmuka Reels yang
                      menutupi gambar.
                    </span>
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      checked={checklist.brandTone}
                      onChange={(e) => setChecklist({ ...checklist, brandTone: e.target.checked })}
                    />
                    <span>
                      <b>Gaya bahasa dan tagar:</b>{' '}
                      {colorbox
                        ? 'Sapaan ramah Colorbox Babes dan tagar resmi #NeverJustOneThing.'
                        : 'Gaya bahasa sesuai Profil Bisnis usaha.'}
                    </span>
                  </label>
                  <label>
                    <input
                      type="checkbox"
                      checked={checklist.officialCTA}
                      onChange={(e) => setChecklist({ ...checklist, officialCTA: e.target.checked })}
                    />
                    <span>
                      <b>Ajakan yang jelas:</b>{' '}
                      {colorbox ? 'Mengarahkan ke website resmi colorbox.co.id atau toko resmi.' : 'Mengarahkan ke kanal resmi usaha Anda.'}
                    </span>
                  </label>
                </div>
              </div>

              {/* Review Notes */}
              <div className="field mk-review-notes">
                <label htmlFor="mk-review-notes">Catatan untuk tim</label>
                <textarea
                  id="mk-review-notes"
                  rows={3}
                  value={reviewNotes}
                  onChange={(e) => setReviewNotes(e.target.value)}
                  placeholder="Tulis catatan persetujuan atau poin revisi untuk pegawai AI..."
                />
              </div>

              {/* Decision Buttons */}
              <div>
                <b className="small quiet">Keputusan Anda:</b>
                <div className="decision-group">
                  <button
                    type="button"
                    className="decision-btn"
                    data-selected={decision === 'approved' ? 'approved' : undefined}
                    disabled={outs.length === 0 || !allChecked}
                    onClick={() => handleDecision('approved')}
                  >
                    Setujui
                  </button>
                  <button
                    type="button"
                    className="decision-btn"
                    data-selected={decision === 'revision' ? 'revision' : undefined}
                    disabled={outs.length === 0}
                    onClick={() => handleDecision('revision')}
                  >
                    Minta revisi
                  </button>
                  <button
                    type="button"
                    className="decision-btn"
                    data-selected={decision === 'rejected' ? 'rejected' : undefined}
                    disabled={outs.length === 0}
                    onClick={() => handleDecision('rejected')}
                  >
                    Tolak
                  </button>
                </div>
                <p className="quiet small" aria-live="polite">
                  Setujui aktif setelah semua 5 poin diperiksa.
                </p>
              </div>

              {/* Approval Banner */}
              {decision === 'approved' && (
                <div className="approval-banner">
                  <div className="ws-row ws-row-tight">
                    <Icon d={I.check} size={20} />
                    <b>Disetujui dan siap tayang</b>
                  </div>
                  <p className="small tight">
                    {colorbox
                      ? 'Carousel ini sudah lolos semua pemeriksaan dan cocok dengan katalog resmi Colorbox.'
                      : `Konten ini sudah lolos semua pemeriksaan dan cocok dengan Profil Bisnis ${brand}.`}
                  </p>
                  <small>
                    Disetujui pada {approvedAt ? hhmm(approvedAt) : hhmm(new Date())} WIB.
                  </small>
                </div>
              )}
            </div>
          )}

          {/* Running Status and Streaming Output */}
          <RunBar
            busy={run.busy}
            tools={run.tools}
            writing={!!run.text}
            since={run.startedAt}
            clarify={run.clarify}
            onAnswer={run.answer}
            onStop={run.stop}
            status={run.status}
            error={run.error}
            onRetry={last ?? undefined}
          />
          {run.busy && run.text && (
            <article className="rcard live">
              <div className="rbody">
                <LiveDraft text={stripBlock(run.text)} />
              </div>
            </article>
          )}

          {/* Latest Output or Empty placeholder */}
          {!run.busy &&
            (shown ? (
              <OutputView o={shown} meta={meta(shown)} />
            ) : stage === 4 ? (
              <Empty title="Belum ada hasil di tahap Persetujuan">
                <p>Selesaikan tahap sebelumnya dulu.</p>
                <button type="button" className="btn soft sm" onClick={() => setStage(2)}>
                  Ke tahap Desain grafis
                </button>
              </Empty>
            ) : stage > 0 || !run.error ? (
              <Empty title={`Belum ada hasil di tahap ${STAGE_LABELS[stage]}`}>
                {stage === 0
                  ? 'Isi formulir di atas, lalu minta konten untuk memulai.'
                  : 'Klik tombol di atas untuk menjalankan tahap ini.'}
              </Empty>
            ) : null)}
        </div>

        {/* History Sidebar */}
        {outs.length > 0 && (
          <aside className="ws-hist" aria-label="Riwayat hasil alur marketing">
            <h2>Riwayat hasil</h2>
            <ul>
              {[...outs].reverse().map((o) => (
                <li key={o.id}>
                  <button
                    type="button"
                    aria-current={shown?.id === o.id ? 'true' : undefined}
                    onClick={() => {
                      setStage(o.stage)
                      setView(o.id)
                    }}
                  >
                    <b>
                      {STAGE_LABELS[o.stage]} {revCount(o)}
                    </b>
                    <span className="quiet small">
                      {o.agentName} · {hhmm(o.at)}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </aside>
        )}
      </div>

      <details className="opts">
        <summary>Catatan tambahan tim</summary>
        <div className="opts-body">
          <p className="quiet small">Pilihan teknis untuk tim. Biarkan seperti ini kecuali Anda diminta mengubahnya.</p>
          <Switch
            checked={structured}
            onChange={setStructured}
            label="Hasil terstruktur untuk mesin (eksperimen)"
            hint="Meminta pegawai AI menyertakan data terstruktur di akhir jawaban."
          />
        </div>
      </details>

      {confirmAll && (
        <Dialog title="Jalankan semua langkah?" onClose={() => setConfirmAll(false)}>
          <div className="dlg-body">
            <p>Empat pegawai AI akan bekerja berurutan (±10 menit) dan memakai kuota. Anda bisa menghentikannya kapan saja.</p>
            <div className="dlg-foot">
              <button type="button" className="btn soft" onClick={() => setConfirmAll(false)}>
                Batal
              </button>
              <button type="button" className="btn primary" onClick={startRunAll}>
                Mulai
              </button>
            </div>
          </div>
        </Dialog>
      )}
    </>
  )
}

// The model may write image links in its text, but a file is only shown when the run returned it
// (same rule as rich.tsx).
const mdComponents = {
  a: ({ href, children }: { href?: string; children?: React.ReactNode }) => (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  ),
  img: () => null,
}

function OutputView({ o, meta }: { o: Output; meta: string }) {
  if (o.parsed.result) {
    return (
      <>
        <MarketingCard r={o.parsed.result} origin="agent" meta={meta} />
        <AttachmentList items={o.attachments} />
        <AnswerDetails text={o.parsed.text} />
        <Provenance refs={o.refs} workflow="marketing" />
      </>
    )
  }

  return (
    <>
      <article className="rcard plain-answer">
        <header>
          <b>{o.agentName}</b>
          <span className="pill">{STAGE_LABELS[o.stage]}</span>
        </header>
        <div className="rbody md">
          {o.text ? (
            <Markdown remarkPlugins={[remarkGfm]} components={mdComponents}>
              {o.text}
            </Markdown>
          ) : (
            <p className="quiet">Jawaban kosong.</p>
          )}
        </div>
        <Provenance refs={o.refs} workflow="marketing" />
      </article>
      <AttachmentList items={o.attachments} />
    </>
  )
}

function Field({
  id,
  className,
  label,
  err,
  hint,
  children,
}: {
  id: string
  className?: string
  label: string
  err?: string
  hint?: string
  children: React.ReactNode
}) {
  return (
    <div className={className ? `field ${className}` : 'field'}>
      <label htmlFor={id}>{label}</label>
      {children}
      {hint && (
        <small className="quiet" id={`${id}-hint`}>
          {hint}
        </small>
      )}
      {err && (
        <small className="err" id={`${id}-err`} role="alert">
          {err}
        </small>
      )}
    </div>
  )
}
