import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { ApiError, api, asStr, errText, foldMessages, isAbort, newKey, subscribe, toAttachments, toClarify, usageOf } from './bff'
import type { Attachment, Bot, ChatMessage, Raw, Session, SseState } from './bff'
import { AttachmentList } from './attachments'
import { ActionCard } from './ActionCard'
import { useVisibleActions } from './actions'
import { useAdminMode } from './adminMode'
import { useData } from './data'
import { featureOn } from './features'
import { Cs21Card } from './ResultCards'
import { partialReplyDraft, toCs21 } from './results'
import { applyTool, settle, toolsFrom } from './steps'
import { LiveDraft, LiveSteps } from './LiveSteps'
import { useSmoothText } from './useSmoothText'
import { Md } from './rich'
import type { Cs21 } from './results'
import { go, botPath } from './router'
import { GmailDraftButton } from './gmail-ui'
import { KbLines, asksToSave } from './kb-ui'
import { ChatComposer } from './ChatComposer'
import type { ChatComposerHandle } from './ChatComposer'
import { STEER_TIP } from './composerKeys'
import { ClarifyCard } from './ui-extra'
import { StreamText } from './ai-alive'
import { CopyButton, statusText } from './ui-basic'
import { PanelButtons, SidePanel, Split } from './Panel'
import { MakeTaskButton } from './TaskPanel'
import { BotAvatar, CLOSE, DOTS, Icon, PENCIL, ThinkingBlock, botColor, cleanTaskText, isTaskPrompt, nf, roleLabel, useMedia } from './ui'
import { AgentPill, ForwardedTo, PeerBanner } from './a2a-ui'

const THINK_KEY = 'pegawai.showThinking'
function readThink(): boolean {
  try {
    return localStorage.getItem(THINK_KEY) === '1'
  } catch {
    return false
  }
}

type Problem = { text: string; upgrade?: boolean } | null

export default function Chat({ bot, sid, sessions, onSessions, onRail, onHistory }: { bot: Bot; sid?: string; sessions: Session[]; onSessions: () => void; onRail: () => void; onHistory: () => void }) {
  const [pv, setPv] = useState(0) // bumped whenever the side panel's data may have changed
  const bump = () => setPv((n) => n + 1)
  const admin = useAdminMode()
  const wide = useMedia('(min-width: 901px)') // the rail (with its own Percakapan baru) is always visible; the header copy is for the sheet
  const { bots, setDialog, askNotify, refreshMe, viewing, runs } = useData()
  const attached = useRef('') // last run this view followed, so a run is never attached twice
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const stored = useRef<{ rows: Raw[]; turns: number }>({ rows: [], turns: 0 }) // loaded history: the first `turns` messages come from `rows`
  const [older, setOlder] = useState({ next: '', busy: false }) // cursor of the messages before the ones on screen, '' when there are none
  const fromBottom = useRef<number | null>(null) // scroll position to restore after older messages are put on top
  const [sessionFiles, setSessionFiles] = useState<Attachment[]>([]) // files of a stored conversation whose messages carry none (contract gap G1)
  const [loading, setLoading] = useState(false)
  const [run, setRun] = useState<{ id: string } | null>(null) // id '' while the POST is in flight
  const [conn, setConn] = useState<SseState>('open')
  const [queue, setQueue] = useState<{ text: string; kb: string[] }[]>([])
  const [problem, setProblem] = useState<Problem>(null)
  const composer = useRef<ChatComposerHandle>(null)
  const [showThink, setShowThink] = useState(readThink)
  const [more, setMore] = useState(false)
  const moreBtn = useRef<HTMLButtonElement>(null)
  const sidRef = useRef(sid)
  const ownSid = useRef<string | undefined>(undefined) // a session this view created itself: already on screen, do not reload
  const live = useRef('') // key of the assistant message being filled
  const runIdRef = useRef('') // the same value as run?.id, for callbacks that must not change identity per render
  useEffect(() => {
    runIdRef.current = run?.id ?? ''
  }, [run?.id])
  const unstream = useRef<(() => void) | null>(null)
  const deltaBuf = useRef('')
  const deltaRaf = useRef(0)
  const sessionsTimer = useRef(0)
  const epoch = useRef(0)
  const scroller = useRef<HTMLDivElement>(null)
  const stick = useRef(true)
  const active = sessions.find((s) => s.id === sid)

  useEffect(() => {
    viewing(botPath(bot.id, sid))
    return () => viewing('')
  }, [bot.id, sid, viewing])

  const edit = useCallback((key: string, fn: (m: ChatMessage) => ChatMessage) => setMessages((cur) => cur.map((m) => (m.key === key ? fn(m) : m))), [])

  // Durations come from /thinking; a message only gets one when its reasoning text matches exactly one run.
  function loadTimes(forSid: string | undefined) {
    if (!forSid) return
    api.thinking({ session_id: forSid }).then(
      (t) => {
        if (sidRef.current !== forSid) return
        const seen = new Map<string, number | undefined>()
        const dup = new Set<string>()
        for (const x of t) {
          const k = x.reasoning.trim()
          if (!k) continue
          if (seen.has(k)) dup.add(k)
          seen.set(k, x.seconds)
        }
        setMessages((cur) =>
          cur.map((m) => {
            const k = m.reasoning.trim()
            const sec = m.role === 'assistant' && k && !dup.has(k) ? seen.get(k) : undefined
            return sec === undefined || sec === m.seconds ? m : { ...m, seconds: sec }
          }),
        )
      },
      () => {}, // optional: the block falls back to "Tampilkan langkah kerja"
    )
  }

  // Newest page of a stored conversation; returns its turns.
  async function loadLatest(forSid: string, mine: number) {
    const p = await api.messages(bot.id, forSid)
    const turns = foldMessages(p.rows)
    if (mine === epoch.current) {
      stored.current = { rows: p.rows, turns: turns.length }
      setOlder({ next: p.next, busy: false })
    }
    return turns
  }

  // Shows a run that is still going under the stored messages (its question too, when Hermes has not stored it yet).
  function follow(runId: string, input: string, msgs: ChatMessage[]) {
    const lastUser = [...msgs].reverse().find((m) => m.role === 'user')
    const a: ChatMessage = { key: newKey('a'), role: 'assistant', content: '', reasoning: '', tools: [] }
    const extra: ChatMessage[] = []
    if (input && lastUser?.content.trim() !== input.trim()) extra.push({ key: newKey('u'), role: 'user', content: input, reasoning: '', tools: [] })
    setMessages([...msgs, ...extra, a])
    setRun({ id: runId })
    attach(runId, a.key)
  }
  async function loadOlder() {
    if (!sid) return
    const mine = epoch.current
    setOlder((o) => ({ ...o, busy: true }))
    try {
      const p = await api.messages(bot.id, sid, older.next)
      if (mine !== epoch.current) return
      const { rows, turns } = stored.current
      const all = [...p.rows, ...rows] // folded again as a whole: the oldest turn on screen may have started on the older page
      const history = foldMessages(all)
      stored.current = { rows: all, turns: history.length }
      const el = scroller.current
      stick.current = false
      fromBottom.current = el ? el.scrollHeight - el.scrollTop : null
      setMessages((cur) => [...history, ...cur.slice(turns)])
      setOlder({ next: p.next, busy: false })
      loadTimes(sid)
    } catch (e) {
      if (mine !== epoch.current) return
      setOlder((o) => ({ ...o, busy: false }))
      setProblem({ text: errText(e) })
    }
  }
  useLayoutEffect(() => {
    const el = scroller.current
    if (el && fromBottom.current !== null) el.scrollTop = el.scrollHeight - fromBottom.current
    fromBottom.current = null
  }, [messages])

  function attach(runId: string, key: string) {
    attached.current = runId
    live.current = key
    deltaBuf.current = ''
    if (deltaRaf.current) {
      window.cancelAnimationFrame(deltaRaf.current)
      deltaRaf.current = 0
    }
    const flushDelta = () => {
      if (deltaRaf.current) {
        window.cancelAnimationFrame(deltaRaf.current)
        deltaRaf.current = 0
      }
      const chunk = deltaBuf.current
      if (!chunk) return
      deltaBuf.current = ''
      edit(key, (m) => ({ ...m, content: m.content + chunk, approval: undefined }))
    }
    const finish = () => {
      flushDelta()
      unstream.current?.()
      unstream.current = null
      setRun(null)
      setConn('open')
      refreshMe()
      bump()
      onSessions()
      loadTimes(sidRef.current)
      if (sessionsTimer.current) window.clearTimeout(sessionsTimer.current)
      sessionsTimer.current = window.setTimeout(() => {
        sessionsTimer.current = 0
        onSessions()
      }, 6000) // Hermes names the topic a few seconds later
    }
    const stop = subscribe(
      `/runs/${encodeURIComponent(runId)}/stream`,
      {
        snapshot: (d) => {
          flushDelta()
          edit(key, (m) => ({
            ...m,
            content: asStr(d.output) || m.content,
            reasoning: asStr(d.reasoning) || m.reasoning,
            tools: toolsFrom(d.tools ?? d.tool_events ?? d.events) ?? m.tools,
            clarify: toClarify(d.clarify) ?? m.clarify,
          }))
        },
        delta: (d) => {
          deltaBuf.current += asStr(d.text)
          if (!deltaRaf.current) deltaRaf.current = window.requestAnimationFrame(flushDelta)
        },
        reasoning: (d) => {
          const t = asStr(d.text)
          if (t) edit(key, (m) => ({ ...m, reasoning: m.reasoning ? m.reasoning + '\n\n' + t : t }))
          bump()
        },
        tool: (d) => edit(key, (m) => ({ ...m, tools: applyTool(m.tools, d) })),
        approval: (d) => {
          flushDelta()
          edit(key, (m) => ({
            ...m,
            approval: { request_id: asStr(d.request_id), description: asStr(d.description), choices: Array.isArray(d.choices) ? d.choices.map((c: unknown) => asStr(c)) : [] },
          }))
        },
        clarify: (d) => {
          flushDelta()
          edit(key, (m) => ({ ...m, clarify: toClarify(d) }))
        },
        clarify_done: () => edit(key, (m) => ({ ...m, clarify: undefined })),
        done: (d) => {
          flushDelta()
          const status = asStr(d.status).toLowerCase()
          const usage = d.usage ? usageOf(d.usage) : undefined
          edit(key, (m) => ({
            ...m,
            clarify: undefined,
            content: asStr(d.output) || m.content,
            reasoning: asStr(d.reasoning) || m.reasoning,
            tokens: usage,
            approval: undefined,
            tools: settle(m.tools),
            stopped: /stop|cancel|interrupt/.test(status) || undefined,
            error: /fail|error/.test(status) ? asStr(d.error) || 'Pegawai belum berhasil menyelesaikan tugas ini.' : undefined,
            attachments: toAttachments(d.attachments),
          }))
          finish()
        },
      },
      setConn,
    )
    unstream.current = stop
  }

  async function startRun(text: string, kbIds: string[] = []) {
    setRun({ id: '' })
    setProblem(null)
    stick.current = true
    const u: ChatMessage = { key: newKey('u'), role: 'user', content: text, reasoning: '', tools: [], kbBusy: asksToSave(text) || undefined }
    const a: ChatMessage = { key: newKey('a'), role: 'assistant', content: '', reasoning: '', tools: [] }
    setMessages((cur) => [...cur, u, a])
    try {
      const r = await api.startRun(bot.id, text, sidRef.current, undefined, undefined, kbIds)
      setMessages((cur) => cur.map((m) => (m.key === u.key ? { ...m, kbBusy: undefined, kb: r.kb } : m)))
      if (!sidRef.current && r.session_id) {
        sidRef.current = r.session_id
        ownSid.current = r.session_id
        go(botPath(bot.id, r.session_id), true)
      }
      setRun({ id: r.run.id })
      bump()
      onSessions()
      attach(r.run.id, a.key)
    } catch (e) {
      setRun(null)
      setMessages((cur) => cur.filter((m) => m.key !== u.key && m.key !== a.key))
      setProblem({ text: errText(e), upgrade: e instanceof ApiError && e.upgrade })
      composer.current?.restore(text)
    }
  }

  // The route's session changed (or first mount): load it, and reattach to a run that is still going.
  useEffect(() => {
    if (sid && sid === ownSid.current) return
    ownSid.current = undefined
    sidRef.current = sid
    const mine = ++epoch.current
    unstream.current?.()
    unstream.current = null
    setRun(null)
    setConn('open')
    setQueue([])
    setMessages([])
    stored.current = { rows: [], turns: 0 }
    setOlder({ next: '', busy: false })
    setSessionFiles([])
    setProblem(null)
    setLoading(!!sid)
    stick.current = true
    if (!sid) return
    void (async () => {
      try {
        const activeP = api.runs('active').catch(() => [])
        const msgs = await loadLatest(sid, mine)
        if (mine !== epoch.current) return
        setMessages(msgs)
        loadTimes(sid) // after the messages are in place: it writes the durations onto them
        // Contract gap G1: stored messages may not carry the run's files, so read them per session instead.
        // When they do carry files, that is the better source and this section stays hidden. The read is skipped
        // while the artifacts endpoint does not exist (features.ts), so a session open costs no 404.
        if (!msgs.some((m) => m.attachments?.length) && featureOn('output')) {
          void api.artifacts({ bot_id: bot.id, session_id: sid }).then(
            (items) => {
              if (mine === epoch.current) setSessionFiles(items)
            },
            () => undefined, // optional: the section simply does not appear
          )
        }
        const active = await activeP
        if (mine !== epoch.current) return
        const r = active.find((x) => x.bot_id === bot.id && x.session_id === sid && x.kind !== 'group')
        if (r) follow(r.id, r.input, msgs)
      } catch (e) {
        if (mine === epoch.current && !isAbort(e)) setProblem({ text: errText(e) })
      } finally {
        if (mine === epoch.current) setLoading(false)
      }
    })()
    // attach/onSessions are stable enough for this effect: it must only re-run when the session changes
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sid, bot.id])
  useEffect(() => () => {
    unstream.current?.()
    if (deltaRaf.current) window.cancelAnimationFrame(deltaRaf.current)
    if (sessionsTimer.current) window.clearTimeout(sessionsTimer.current)
  }, [])

  // A run that starts in this session while the view is open and idle (the next turn of an evaluation sequence run
  // by the server): reload the messages, so the finished turn shows, and follow the new run live.
  useEffect(() => {
    if (!sid || run || loading) return
    const r = runs.find((x) => x.bot_id === bot.id && x.session_id === sid && x.kind !== 'group') // runs holds only active runs
    if (!r || r.id === attached.current) return
    const mine = epoch.current
    void (async () => {
      const msgs = await loadLatest(sid, mine).catch(() => null)
      if (!msgs || mine !== epoch.current || attached.current === r.id) return
      stick.current = true
      follow(r.id, r.input, msgs)
    })()
    // attach is stable enough here; this must re-run only when the active runs or this view's state change
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runs, sid, run, loading, bot.id])

  // Queued messages go out one at a time as soon as the run ends.
  useEffect(() => {
    if (!run && queue.length) {
      const [next, ...rest] = queue
      setQueue(rest)
      void startRun(next.text, next.kb)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run, queue])

  useEffect(() => {
    if (!more) return
    const off = () => setMore(false)
    document.addEventListener('click', off)
    return () => document.removeEventListener('click', off)
  }, [more])

  useEffect(() => {
    const el = scroller.current
    if (el && stick.current) el.scrollTop = el.scrollHeight
  }, [messages, queue])

  function toggleThink() {
    const v = !showThink
    setShowThink(v)
    try {
      localStorage.setItem(THINK_KEY, v ? '1' : '0')
    } catch {
      /* private mode: the toggle still works for this visit */
    }
  }

  // A message from the composer: it goes out now, or waits its turn behind the run in flight.
  function sendMessage(text: string, kbIds: string[]) {
    askNotify()
    if (run) setQueue((q) => [...q, { text, kb: kbIds }])
    else void startRun(text, kbIds)
  }

  // Sends text to the running agent now. `false` means it did not go out, so the composer puts the text back.
  async function steerText(text: string): Promise<boolean> {
    if (!text || !run) return false
    if (!run.id) {
      setQueue((q) => [...q, { text, kb: [] }])
      return true
    }
    try {
      await api.steerRun(run.id, text)
      edit(live.current, (m) => ({ ...m, notes: [...(m.notes ?? []), text] }))
      return true
    } catch (e) {
      // 409: the bot already finished, so the message goes out as a new one.
      if (e instanceof ApiError && e.status === 409) {
        setQueue((q) => [...q, { text, kb: [] }])
        return true
      }
      setProblem({ text: errText(e) })
      return false
    }
  }

  // A queued chip's "Kirim sekarang": it leaves the queue and comes back at the front if it could not be delivered.
  async function steerQueued(i: number) {
    const text = queue[i]?.text
    if (!text || !run) return
    setQueue((q) => q.filter((_, n) => n !== i))
    if (!(await steerText(text))) setQueue((q) => [{ text, kb: [] }, ...q])
  }

  async function stopRun() {
    if (!run?.id) return
    try {
      await api.stopRun(run.id)
    } catch (e) {
      setProblem({ text: errText(e) })
    }
  }

  // Approval and clarification answers keep a stable identity so a streamed delta re-renders one message row, not all.
  const approve = useCallback(
    async (m: ChatMessage, deny: boolean) => {
      const a = m.approval
      if (!a || !runIdRef.current) return
      const choice = deny
        ? (a.choices.find((c) => /deny|tolak|reject|no/i.test(c)) ?? 'deny')
        : (a.choices.find((c) => /once|allow|izin|approve|yes/i.test(c)) ?? a.choices[0] ?? 'once')
      edit(m.key, (x) => ({ ...x, approval: undefined }))
      try {
        await api.approve(runIdRef.current, choice)
      } catch (e) {
        edit(m.key, (x) => ({ ...x, approval: a }))
        setProblem({ text: errText(e) })
      }
    },
    [edit],
  )

  const answer = useCallback(
    async (m: ChatMessage, text: string) => {
      if (!m.clarify || !runIdRef.current) return
      try {
        await api.clarify(runIdRef.current, text)
        edit(m.key, (x) => ({ ...x, clarify: undefined }))
      } catch (e) {
        setProblem({ text: errText(e) })
      }
    },
    [edit],
  )

  const running = !!run
  const asked = useVisibleActions((a) => !!sid && a.source?.session_id === sid) // cards for what this agent asked in this chat

  return (
    <Split panel={<SidePanel scope={sid ? { session_id: sid } : null} version={pv} bot={bot} />}>
    <section className="convo" aria-label={`Obrolan dengan ${bot.name}`}>
      <header className="convo-head convo-head-chat" style={{ ['--bot' as string]: botColor(bot) }}>
        <button className="btn soft sm rail-open" onClick={onRail}>
          Riwayat
        </button>
        <BotAvatar bot={bot} size={36} />
        <div className="convo-title">
          <h2>{bot.name}</h2>
          <p title={statusText(bot)}>
            {roleLabel(bot.role)}
            {admin && active?.model && active.messageCount !== -1 ? ` · ${active.model}` : ''}
          </p>
        </div>
        {admin && (
          <span className="convo-extras">
            <button className="btn soft sm" title="Atur pegawai" onClick={() => setDialog({ kind: 'edit', bot })}>
              Atur
            </button>
          </span>
        )}
        {!wide && (
          <button className="btn soft sm convo-new" title="Mulai percakapan baru, riwayat lama tetap ada" onClick={() => go(botPath(bot.id))}>
            Obrolan baru
          </button>
        )}
        <span className="convo-extras">
          <button className="switch" role="switch" aria-checked={showThink} onClick={toggleThink}>
            <span className="knob" aria-hidden="true" />
            Lihat proses kerja
          </button>
          <PanelButtons />
        </span>
        <span
          className="convo-more"
          onKeyDown={(e) => {
            if (e.key === 'Escape') {
              setMore(false)
              moreBtn.current?.focus()
            }
          }}
        >
          <button
            ref={moreBtn}
            className="icon-btn"
            aria-label={`Menu ${bot.name}`}
            aria-haspopup="menu"
            aria-expanded={more}
            onClick={(e) => {
              e.stopPropagation()
              setMore((v) => !v)
            }}
          >
            <Icon d={DOTS} />
          </button>
          {more && (
            <div className="popmenu" role="menu" onClick={(e) => e.stopPropagation()}>
              {admin && (
                <button
                  role="menuitem"
                  onClick={() => {
                    setMore(false)
                    setDialog({ kind: 'edit', bot })
                  }}
                >
                  <Icon d={PENCIL} />
                  Atur pegawai
                </button>
              )}
              <button role="menuitemcheckbox" aria-checked={showThink} onClick={toggleThink}>
                Lihat proses kerja{showThink ? ': nyala' : ': mati'}
              </button>
              <div role="none" className="convo-menu-row" onClick={() => setMore(false)}>
                <PanelButtons />
              </div>
            </div>
          )}
        </span>
      </header>

      <div
        className="scroll"
        ref={scroller}
        onScroll={(e) => {
          const el = e.currentTarget
          stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80
        }}
      >
        <div className="thread" aria-live="polite" aria-busy={running}>
          {loading && <p className="quiet center">Memuat percakapan...</p>}
          {!loading && messages.length === 0 && (
            <div className="empty">
              <BotAvatar bot={bot} size={56} />
              <h2>{sid && !problem ? 'Obrolan kosong' : `Mulai obrolan baru dengan ${bot.name}`}</h2>
              <p>
                {roleLabel(bot.role)}. Tulis pesan di bawah; {bot.name} melanjutkan obrolan ini sampai Anda memilih Obrolan baru.
              </p>
              {sessions.length > 0 && (
                <p className="quiet small">
                  Ada percakapan lain dengan {bot.name}.{' '}
                  <button type="button" className="btn link" onClick={onHistory}>
                    Buka riwayat
                  </button>
                </p>
              )}
              {sessions.length === 0 && admin && bot.team === 'marketing' && (
                <a className="empty-link" href="#/marketing">
                  Perlu dibuatkan konten? Minta konten
                </a>
              )}
              {sessions.length === 0 && admin && bot.team === 'customer_support' && (
                <a className="empty-link" href="#/alat-admin/cs">
                  Coba jawaban pelanggan
                </a>
              )}
            </div>
          )}
          {older.next && !loading && (
            <button type="button" className="btn soft sm older" disabled={older.busy} onClick={() => void loadOlder()}>
              {older.busy ? 'Memuat…' : 'Muat pesan sebelumnya'}
            </button>
          )}
          {!loading && active?.peer && <PeerBanner peer={active.peer} />}
          {messages.map((m, i) => (
            <Message
              key={m.key}
              m={m}
              bot={bot}
              bots={bots}
              model={active?.model}
              showThink={showThink}
              live={running && i === messages.length - 1 && m.role === 'assistant'}
              reconnecting={conn === 'retry' && running && i === messages.length - 1}
              onApprove={approve}
              onAnswer={answer}
            />
          ))}
          {sessionFiles.length > 0 && !messages.some((m) => m.attachments?.length) && (
            <section className="att-session" aria-label="Berkas dari percakapan ini">
              <h3 style={{ fontSize: 14, fontWeight: 600, margin: 'var(--s-4) 0 0' }}>Berkas dari percakapan ini · {sessionFiles.length}</h3>
              <AttachmentList items={sessionFiles} result />
            </section>
          )}
          {asked.map((a) => (
            <ActionCard key={a.id} action={a} />
          ))}
        </div>
      </div>

      <div className="composer-wrap">
        {queue.length > 0 && (
          <ul className="queue-rows" aria-label="Pesan menunggu giliran">
            {queue.map((t, i) => (
              <li key={i} className="queue-row">
                <span className="queue-text">{t.text}</span>
                <small>Menunggu giliran</small>
                <button type="button" className="btn link" disabled={!run?.id} onClick={() => void steerQueued(i)} title={STEER_TIP}>
                  Kirim sekarang
                </button>
                <button type="button" className="icon-btn tiny" aria-label="Hapus pesan ini dari antrean" onClick={() => setQueue((q) => q.filter((_, n) => n !== i))}>
                  <Icon d={CLOSE} size={12} />
                </button>
              </li>
            ))}
          </ul>
        )}
        {problem && (
          <p className="problem-bar" role="alert">
            {problem.text}
            {problem.upgrade && (
              <a className="btn link" href="#/pengaturan/paket">
                Ajukan naik paket
              </a>
            )}
          </p>
        )}
        <ChatComposer
          handleRef={composer}
          botName={bot.name}
          running={running}
          canStop={!!run?.id}
          onSend={sendMessage}
          onSteer={steerText}
          onStop={() => void stopRun()}
        />
        {!admin && (
          <p className="composer-note privacy-note" role="note">
            Percakapan ini dapat dilihat pemilik usaha.
          </p>
        )}
      </div>
    </section>
    </Split>
  )
}

const JSON_START = /^\s*(```(?:json)?\s*)?\{/i

// A CS agent answers in JSON (CS v2.1). The chat shows the reply draft; the card with everything else opens from "Lihat detail".
function csFromText(text: string): Cs21 | null {
  const t = text.trim().replace(/^```(?:json)?\s*/i, '').replace(/```\s*$/, '')
  if (!t.startsWith('{')) return null
  try {
    return toCs21(JSON.parse(t))
  } catch {
    return null
  }
}

// Words and time for a plain answer. The incoming text is coalesced (~200 ms) before StreamText sees it, so its
// word timer is not restarted by every streamed chunk; the answer still lands word by word, never blank.
const MD_MARK = /(^|\n)\s{0,3}(#{1,6}\s|[-*+]\s|\d+[.)]\s|>\s|```|~~~|\|)|(\*\*|__|`|!\[|\[[^\]]*\]\(|https?:\/\/)/

function usePacedText(text: string, ms: number) {
  const [paced, setPaced] = useState(text)
  const last = useRef(0)
  useEffect(() => {
    if (paced === text) return
    const now = performance.now()
    const wait = Math.max(0, ms - (now - last.current))
    if (!wait) {
      last.current = now
      setPaced(text)
      return
    }
    const t = window.setTimeout(() => {
      last.current = performance.now()
      setPaced(text)
    }, wait)
    return () => window.clearTimeout(t)
  }, [text, ms, paced])
  return paced
}

function PlainAnswer({ text, live }: { text: string; live: boolean }) {
  const paced = usePacedText(text, 200)
  if (!live) return <p className="answer-text">{text}</p>
  // Past a couple of hundred words the per-word spans cost more than they say; the text simply appears as it streams.
  const words = text.match(/\S+/g)?.length ?? 0
  if (words > 140) return <p className="answer-text">{text}</p>
  return (
    <p className="answer-text answer-stream">
      <StreamText text={paced} streaming />
    </p>
  )
}

// Memoised: a delta edits one message object, so only that row re-renders; a keystroke never reaches it.
const Message = memo(function Message(p: {
  m: ChatMessage
  bot: Bot
  bots: Bot[]
  model?: string
  showThink: boolean
  live: boolean
  reconnecting: boolean
  onApprove: (m: ChatMessage, deny: boolean) => void
  onAnswer: (m: ChatMessage, text: string) => Promise<void>
}) {
  const { m, bot, bots, live } = p
  const admin = useAdminMode() // model names and token counts are admin detail
  const sender = m.from_bot ? bots.find((b) => b.id === m.from_bot) : undefined
  const cs = useMemo(() => (m.role === 'assistant' ? csFromText(m.content) : null), [m.role, m.content])
  const draft = useMemo(() => (live && m.role === 'assistant' ? partialReplyDraft(m.content) : null), [live, m.role, m.content]) // CS reply while its JSON is still open
  // A plain answer (no heading, list, bold, code, table or link) streams word by word; anything with markup keeps the
  // smooth Markdown path, where the same text is parsed block by block and each new block fades in.
  const plain = m.role === 'assistant' && !!m.content.trim() && !MD_MARK.test(m.content)
  // The smooth position always tracks the live text, even while the plain renderer shows it: if a markdown marker
  // turns up mid-answer the Markdown path takes over at the current word, never rewinding to the start.
  const sm = useSmoothText(m.content, live && m.role === 'assistant')
  // While working the reasoning has its own line; afterwards it folds into the steps line, when there is one.
  const thinking = m.reasoning.trim() ? <ThinkingBlock text={m.reasoning} running={live && !m.content && !m.approval && !m.clarify} seconds={m.seconds} defaultOpen={p.showThink} /> : null
  // A task's prompt reaches the BFF with the agent's instruction appended; the owner sees only what they asked.
  const clean = m.role === 'user' ? cleanTaskText(m.content) : m.content
  if (m.role === 'user') {
    // Another agent wrote this line: it is not the owner's message and never offers "Jadikan tugas".
    if (m.from_bot) {
      return (
        <div className="msg bot a2a-msg" style={{ ['--bot' as string]: botColor(sender) }}>
          <BotAvatar bot={sender} size={32} />
          <div className="msg-body">
            <p className="gmsg-who">
              <b>{sender?.name ?? 'Pegawai lain'}</b>
              {sender?.role && <span>{roleLabel(sender.role)}</span>}
              <AgentPill />
            </p>
            <div className="bubble">
              <Md text={clean} />
            </div>
          </div>
        </div>
      )
    }
    return (
      <div className="msg user">
        <p>{clean}</p>
        <KbLines items={m.kb} busy={m.kbBusy} />
        {clean.trim() && !isTaskPrompt(m.content) && (
          <div className="msg-tools user-tools">
            <MakeTaskButton text={clean} bot={bot.id} />
          </div>
        )}
      </div>
    )
  }
  return (
    <div className="msg bot" style={{ ['--bot' as string]: botColor(bot) }}>
      <BotAvatar bot={bot} size={28} />
      <div className="msg-body">
        <LiveSteps
          tools={m.tools}
          running={live && !m.approval && !m.clarify}
          writing={!!m.content}
          finished={!live && !m.error && !m.stopped}
          seconds={m.seconds}
          defaultOpen={p.showThink}
        >
          {thinking}
        </LiveSteps>
        {live || !m.tools.length ? thinking : null}
        {cs ? (
          <div className="cs-msg">
            <p className="quiet small">Draf balasan pelanggan · draf internal, perlu tinjauan manusia</p>
            <p className="draft-text">{cs.reply}</p>
            <details className="cs-detail">
              <summary>Lihat detail</summary>
              <Cs21Card r={cs} validation={null} origin="agent" raw={m.content} />
            </details>
          </div>
        ) : draft ? (
          <LiveDraft text={draft} label="Draf balasan · sedang ditulis" />
        ) : live && JSON_START.test(m.content) ? (
          <p className="quiet">Menyusun draf balasan…</p>
        ) : m.content ? (
          plain ? (
            <div className="answer">
              <PlainAnswer text={m.content} live={live} />
            </div>
          ) : (
            <div className={live && m.content.length < 6000 ? 'answer answer-live' : 'answer'}>
              <Md text={sm.text} caret={sm.caret} />
            </div>
          )
        ) : null}
        {!live && m.attachments?.length ? <AttachmentList items={m.attachments} result /> : null}
        {!live && m.to_bots?.length ? <ForwardedTo to={m.to_bots} bots={bots} /> : null}
        {!live && (cs?.reply || m.content) && (
          <div className="msg-tools">
            <CopyButton text={cs ? cs.reply : m.content} what={cs ? 'draf balasan' : 'jawaban'} />
            <GmailDraftButton text={cs ? cs.reply : m.content} />
          </div>
        )}
        {m.approval && (
          <div className="approval" role="group" aria-label="Butuh izin">
            <p className="approval-title">Pegawai meminta izin</p>
            <p>{m.approval.description || 'Pegawai ingin menjalankan satu tindakan.'}</p>
            <div className="approval-actions">
              <button className="btn primary" onClick={() => p.onApprove(m, false)}>
                Izinkan sekali
              </button>
              <button className="btn soft" onClick={() => p.onApprove(m, true)}>
                Tolak
              </button>
            </div>
          </div>
        )}
        {m.clarify && <ClarifyCard key={m.clarify.request_id} c={m.clarify} onAnswer={(t) => p.onAnswer(m, t)} />}
        {m.notes?.map((n, i) => (
          <p key={i} className="meta">
            Anda mengarahkan: {n}
          </p>
        ))}
        {p.reconnecting && <p className="meta reconnect">Menyambung ulang…</p>}
        {m.error && (
          <p className="meta bad" role="alert">
            {m.error}
          </p>
        )}
        {m.stopped && <p className="meta">Dihentikan.</p>}
        {admin && m.tokens && !live && (
          <p className="meta num">
            {[p.model, `${nf.format(m.tokens.input)} masuk, ${nf.format(m.tokens.output)} keluar`].filter(Boolean).join(' · ')}
          </p>
        )}
      </div>
    </div>
  )
})
