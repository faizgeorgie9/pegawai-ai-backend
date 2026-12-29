import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { ApiError, api, asStr, errText, subscribe } from './bff'
import type { Bot, ContentPlan, GroupMsg, ToolChip } from './bff'
import { LiveSteps } from './LiveSteps'
import { applyTool, settle, toolsFrom } from './steps'
import { useSmoothText } from './useSmoothText'
import { MentionsCtx, Md } from './rich'
import { ActionCard } from './ActionCard'
import { useVisibleActions } from './actions'
import { useData } from './data'
import { useAdminMode } from './adminMode'
import { PlanCard, withoutPlanBlock } from './PlanCard'
import { PanelButtons, SidePanel, Split } from './Panel'
import { MakeTaskButton } from './TaskPanel'
import { GmailDraftButton } from './gmail-ui'
import { RUNNING_HINT, RUNNING_PLACEHOLDER, STEER_KEY, STEER_TIP, isSteerKey } from './composerKeys'
import { KbAttach, KbLines, KbTrayView, asksToSave, useKbTray } from './kb-ui'
import { groupPath } from './router'
import { Preparing } from './ai-alive'
import { CopyButton } from './ui-basic'
import { AgentPill } from './a2a-ui'
import { BotAvatar, CLOSE, DOTS, ErrorLine, PENCIL, Icon, ThinkingBlock, botColor, cleanTaskText, clock, isTaskPrompt, roleLabel, useMedia } from './ui'

const sameId = (a: string, b: string) => a === b
type Problem = { text: string; upgrade?: boolean } | null
// The bot turn being written right now: text and steps come from that run's own stream (the same one Chat follows).
interface Turn {
  bot: string
  run: string // empty until the run has started
  text: string
  tools: ToolChip[]
  reasoning: string
}

export default function GroupChat({ id, onRail }: { id: string; onRail: () => void }) {
  const { groups, bots, loadState, on, setDialog, setGroup, askNotify, viewing, reload } = useData()
  const group = groups.find((g) => g.id === id)
  const asked = useVisibleActions((a) => a.source?.group_id === id) // cards for what this team's agents asked here
  const admin = useAdminMode()
  const members = useMemo(
    () => (group?.members ?? []).map((m) => bots.find((b) => b.id === m)).filter((b): b is Bot => !!b),
    [group?.members, bots],
  )
  const [msgs, setMsgs] = useState<GroupMsg[]>([])
  const [state, setState] = useState<'loading' | 'ok' | 'error'>('loading')
  const [error, setError] = useState('')
  const [hasMore, setHasMore] = useState(false)
  const [older, setOlder] = useState(false)
  const [turn, setTurn] = useState<Turn | null>(null)
  const [rv, setRv] = useState(0) // bumped when group_reasoning arrives
  const [thoughts, setThoughts] = useState<Record<string, { text: string; seconds?: number }>>({}) // run_id -> reasoning
  const [pv, setPv] = useState(0) // bumped whenever the side panel's data may have changed
  const [pending, setPending] = useState<string[]>([]) // ids of queued user messages
  const [kbBusy, setKbBusy] = useState(false) // the BFF is reading a link this message asked to save
  const [problem, setProblem] = useState<Problem>(null)
  const [renaming, setRenaming] = useState<string | null>(null)
  const [more, setMore] = useState(false)
  const moreBtn = useRef<HTMLButtonElement>(null)
  const [planOut, setPlanOut] = useState(false)
  const phone = useMedia('(max-width: 640px)')
  const scroller = useRef<HTMLDivElement>(null)
  const stick = useRef(true)
  const anchor = useRef<number | null>(null)
  const planRaf = useRef<number>(0)
  const epoch = useRef(0)
  const running = !!group?.running
  const memberNames = members.map((m) => m.name).join(', ')
  const planPending = [...msgs].reverse().find((m) => m.plan?.state === 'pending')

  useEffect(() => {
    if (!more) return
    const off = () => setMore(false)
    document.addEventListener('click', off)
    return () => document.removeEventListener('click', off)
  }, [more])

  // The strip above the composer only shows while the pending plan's approve buttons are out of view.
  const syncPlanOut = useCallback(() => {
    const card = planPending && document.getElementById(`plan-${planPending.id}`)
    const view = scroller.current
    const target = card?.querySelector('.approval-actions') ?? card
    if (!target || !view) return setPlanOut(false)
    const a = target.getBoundingClientRect()
    const b = view.getBoundingClientRect()
    setPlanOut(a.bottom < b.top + 40 || a.top > b.bottom - 40)
  }, [planPending])
  useEffect(() => {
    syncPlanOut()
  }, [syncPlanOut, msgs])
  useEffect(() => () => {
    if (planRaf.current) window.cancelAnimationFrame(planRaf.current)
  }, [])
  const schedulePlanOut = useCallback(() => {
    if (planRaf.current) return
    planRaf.current = window.requestAnimationFrame(() => {
      planRaf.current = 0
      syncPlanOut()
    })
  }, [syncPlanOut])

  function goToPlan() {
    const card = planPending && document.getElementById(`plan-${planPending.id}`)
    const target = card?.querySelector('.approval-actions') ?? card
    target?.scrollIntoView({ block: 'center', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }

  useEffect(() => {
    viewing(groupPath(id))
    return () => viewing('')
  }, [id, viewing])

  function load() {
    const mine = ++epoch.current
    flashed.current = '' // a new group's message may reuse an id (sample data does)
    setState('loading')
    setMsgs([])
    setTurn(null)
    setPending([])
    setProblem(null)
    stick.current = true
    api.groupLive(id).then(
      (t) => mine === epoch.current && t && setTurn((cur) => cur ?? { bot: t.bot, run: t.run, text: '', tools: [], reasoning: '' }),
      () => {}, // a reload mid-turn recovers the live bubble; without it the final message still arrives
    )
    api.groupMessages(id).then(
      (m) => {
        if (mine !== epoch.current) return
        setMsgs(m)
        setHasMore(m.length >= 50)
        setState('ok')
      },
      (e) => {
        if (mine !== epoch.current) return
        setError(errText(e))
        setState('error')
      },
    )
  }
  useEffect(load, [id]) // eslint-disable-line react-hooks/exhaustive-deps

  // A link from Riwayat/Chat (#/grup/<id>?pesan=<id>) scrolls to that message and outlines it for two seconds.
  // A message outside the loaded 50 silently does nothing; older messages never load by themselves.
  const flashed = useRef('')
  const flashTimer = useRef<number | undefined>(undefined)
  useEffect(() => () => window.clearTimeout(flashTimer.current), [])
  const [linkTick, setLinkTick] = useState(0) // a new ?pesan= in the same group re-runs the highlight
  useEffect(() => {
    const bump = () => {
      flashed.current = ''
      setLinkTick((n) => n + 1)
    }
    window.addEventListener('hashchange', bump)
    return () => window.removeEventListener('hashchange', bump)
  }, [])
  useEffect(() => {
    if (state !== 'ok' || !msgs.length) return
    const mid = new URLSearchParams(location.hash.split('?')[1] ?? '').get('pesan')
    if (!mid || flashed.current === mid) return
    const el = [...document.querySelectorAll<HTMLElement>('[data-mid]')].find((x) => x.dataset.mid === mid)
    if (!el) return
    flashed.current = mid
    stick.current = false // stay on the linked message when a live turn or plan strip would scroll to the newest
    el.scrollIntoView({ block: el.offsetHeight > innerHeight * 0.6 ? 'start' : 'center' })
    el.setAttribute('data-flash', '')
    flashTimer.current = window.setTimeout(() => el.removeAttribute('data-flash'), 2000)
  }, [state, msgs, linkTick])

  useEffect(() => {
    const add = (m: GroupMsg) => setMsgs((cur) => (cur.some((x) => sameId(x.id, m.id)) ? cur : [...cur, m]))
    const bump = () => setPv((n) => n + 1)
    const offs = [
      on('group_message', (d) => {
        if (asStr(d.group_id) === id) {
          add(d.message as GroupMsg)
          bump()
        }
      }),
      on('group_reasoning', (d) => {
        if (asStr(d.group_id) === id) {
          setRv((n) => n + 1)
          bump()
        }
      }),
      on('group_typing', (d) => {
        if (asStr(d.group_id) !== id) return
        const bot = asStr(d.bot_id)
        const run = asStr(d.run_id)
        setTurn((cur) => {
          if (!d.on) return cur?.bot === bot ? null : cur
          if (cur?.bot === bot) return run && !cur.run ? { ...cur, run } : cur
          return { bot, run, text: '', tools: [], reasoning: '' }
        })
        bump()
      }),
      on('group_send', (d) => {
        if (asStr(d.group_id) === id && /done|complet|finish|stop|fail|error|idle|cancel|limit/i.test(asStr(d.status))) {
          setPending([])
          setTurn(null)
          bump()
        }
      }),
    ]
    return () => offs.forEach((f) => f())
  }, [id, on])

  const run = turn?.run
  useEffect(() => {
    if (!run) return
    const upd = (f: (t: Turn) => Turn) => setTurn((cur) => (cur && cur.run === run ? f(cur) : cur))
    const off = subscribe(`/runs/${encodeURIComponent(run)}/stream`, {
      snapshot: (d) =>
        upd((t) => ({ ...t, text: asStr(d.output), tools: toolsFrom(d.events) ?? t.tools, reasoning: asStr(d.reasoning) || t.reasoning })),
      delta: (d) => upd((t) => ({ ...t, text: t.text + asStr(d.text) })),
      tool: (d) => upd((t) => ({ ...t, tools: applyTool(t.tools, d) })),
      reasoning: (d) => upd((t) => ({ ...t, reasoning: [t.reasoning, asStr(d.text)].filter(Boolean).join('\n\n') })),
      done: () => {
        off() // a finished run's stream ends; left open, EventSource would reconnect forever
        upd((t) => ({ ...t, tools: settle(t.tools) })) // the final message replaces this bubble
      },
    })
    return off
  }, [run])

  useEffect(() => {
    let live = true
    api.thinking({ group_id: id }).then(
      (t) => live && setThoughts(Object.fromEntries(t.map((x) => [x.run_id, { text: x.reasoning, seconds: x.seconds }]))),
      () => {}, // the inline block is optional; the side panel reports errors
    )
    return () => {
      live = false
    }
  }, [id, rv, msgs.length])

  useLayoutEffect(() => {
    const el = scroller.current
    if (!el) return
    if (anchor.current !== null) {
      el.scrollTop = el.scrollHeight - anchor.current // keep the reader's place after older messages are prepended
      anchor.current = null
    } else if (stick.current) el.scrollTop = el.scrollHeight
  }, [msgs, turn, planOut])

  async function loadOlder() {
    if (older || !hasMore || msgs.length === 0) return
    setOlder(true)
    const el = scroller.current
    try {
      const m = await api.groupMessages(id, msgs[0].id)
      anchor.current = el ? el.scrollHeight - el.scrollTop : null
      setMsgs((cur) => [...m.filter((x) => !cur.some((c) => sameId(c.id, x.id))), ...cur])
      setHasMore(m.length >= 50)
    } catch (e) {
      setProblem({ text: errText(e) })
    } finally {
      setOlder(false)
    }
  }

  const sendText = useCallback(async (text: string, mode: 'queue' | 'steer', ids: string[]): Promise<boolean> => {
    setProblem(null)
    askNotify()
    stick.current = true
    setKbBusy(asksToSave(text))
    try {
      const r = await api.sendGroup(id, text, mode, ids)
      if (r.message.id) {
        setMsgs((cur) => (cur.some((x) => sameId(x.id, r.message.id)) ? cur : [...cur, r.message]))
        if (r.queued) setPending((p) => [...p, r.message.id])
      }
      setKbBusy(false)
      return true
    } catch (e) {
      setProblem({ text: errText(e), upgrade: e instanceof ApiError && e.upgrade })
      setKbBusy(false)
      return false
    }
  }, [id, askNotify])

  const handlePlanState = useCallback((mid: string, st: Pick<ContentPlan, 'task_id' | 'state'>) => {
    setMsgs((cur) => cur.map((x) => (x.id === mid && x.plan ? { ...x, plan: { ...x.plan, ...st } } : x)))
  }, [])

  // A queued message leaves the queue either way: delivered now, or removed. A 409 means the agent already picked it up.
  async function queuedAction(mid: string, act: 'steer' | 'cancel') {
    setProblem(null)
    try {
      await (act === 'steer' ? api.steerGroupMessage(id, mid) : api.cancelGroupMessage(id, mid))
      if (act === 'cancel') setMsgs((cur) => cur.filter((x) => x.id !== mid))
    } catch (e) {
      setProblem({ text: errText(e) })
    }
    setPending((p) => p.filter((x) => x !== mid))
  }

  async function stop() {
    try {
      await api.stopGroup(id)
    } catch (e) {
      setProblem({ text: errText(e) })
    }
  }

  async function rename(name: string) {
    setRenaming(null)
    const n = name.trim()
    if (!n || !group || n === group.name) return
    try {
      setGroup(await api.patchGroup(id, { name: n }))
    } catch (e) {
      setProblem({ text: errText(e) })
    }
  }

  if (!group) {
    return (
      <section className="convo">
        <div className="page-state">
          <h2 className="sr">Grup</h2>
          {loadState === 'loading' ? (
            <Preparing what="grup" min={240} />
          ) : loadState === 'error' ? (
            <ErrorLine text="Grup belum bisa dimuat." onRetry={reload} />
          ) : (
            <div className="empty">
              <h2>Pilih grup di kiri untuk melihat obrolan.</h2>
              <p>Kalau grup yang Anda cari sudah tidak ada, pilih grup lain dari daftar.</p>
              <a className="btn soft" href="#/obrolan/grup">
                Lihat daftar grup
              </a>
            </div>
          )}
        </div>
      </section>
    )
  }

  return (
    <Split panel={<SidePanel scope={{ group_id: id }} version={pv} group={group} members={members} />}>
    <section className="convo" aria-label={`Grup ${group.name}`}>
      <header className="convo-head convo-head-chat convo-head-group">
        <button className="btn soft sm rail-open" onClick={onRail}>
          Daftar grup
        </button>
        <div className="convo-title">
          {renaming !== null ? (
            <input
              className="rename title-edit"
              autoFocus
              value={renaming}
              maxLength={60}
              aria-label="Nama grup"
              onChange={(e) => setRenaming(e.target.value)}
              onBlur={() => void rename(renaming)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') void rename(renaming)
                else if (e.key === 'Escape') setRenaming(null)
              }}
            />
          ) : (
            <h2>
              <button className="title-btn" onClick={() => setRenaming(group.name)} aria-label={`Ubah nama grup ${group.name}`}>
                <span className="title-text">{group.name}</span>
                <Icon d={PENCIL} size={14} />
              </button>
            </h2>
          )}
          <p title={`${memberNames || 'Belum ada anggota'}${group.humans.length ? ` + ${group.humans.length} orang` : ''}`}>
            {memberNames || 'Belum ada anggota'}
            {group.humans.length ? ` + ${group.humans.length} orang` : ''}
            {running ? ' · obrolan grup sedang berjalan' : ''}
          </p>
        </div>
        <span className="avatar-stack" aria-hidden="true">
          {members.slice(0, 6).map((b) => (
            <BotAvatar key={b.id} bot={b} size={28} />
          ))}
          {group.humans.length > 0 && <span className="avatar-more">+{group.humans.length}</span>}
        </span>
        <span className="convo-extras">
          {admin && (
            <button className="btn soft sm" onClick={() => setDialog({ kind: 'group', id })}>
              Atur anggota
            </button>
          )}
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
            aria-label={`Menu grup ${group.name}`}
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
                    setDialog({ kind: 'group', id })
                  }}
                >
                  <Icon d={PENCIL} />
                  Atur anggota
                </button>
              )}
              <div role="none" className="convo-menu-row" onClick={() => setMore(false)}>
                <PanelButtons />
              </div>
            </div>
          )}
        </span>
      </header>

      <div
        className="scroll convo-body"
        ref={scroller}
        onScroll={(e) => {
          const el = e.currentTarget
          stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80
          if (el.scrollTop < 60) void loadOlder()
          schedulePlanOut()
        }}
      >
        <MentionsCtx.Provider value={members}>
        <div className="thread group-thread" aria-live="polite">
          {state === 'loading' && <p className="quiet center">Memuat pesan...</p>}
          {state === 'error' && <ErrorLine text={error} onRetry={load} />}
          {state === 'ok' && hasMore && (
            <button className="btn link more" onClick={() => void loadOlder()} disabled={older}>
              {older ? 'Memuat...' : 'Muat pesan lama'}
            </button>
          )}
          {state === 'ok' && msgs.length === 0 && (
            <div className="empty">
              <span className="avatar-stack big">
                {members.slice(0, 4).map((b) => (
                  <BotAvatar key={b.id} bot={b} size={44} />
                ))}
              </span>
              <h2>Belum ada pesan</h2>
              <p>Tulis tugas untuk grup ini. Sebut @nama untuk bertanya ke satu anggota.</p>
            </div>
          )}
          {msgs.filter((m) => !pending.includes(m.id)).map((m) => (
            <GroupBubble key={m.id} m={m} members={members} bot={bots.find((b) => b.id === m.bot_id)} queued={pending.includes(m.id)} thought={thoughts[m.run_id ?? '']} onPlanState={handlePlanState} />
          ))}
          {turn && <LiveBubble t={turn} bot={bots.find((b) => b.id === turn.bot)} />}
          {asked.map((a) => (
            <ActionCard key={a.id} action={a} />
          ))}
          {planPending && planOut && (
            <div className="plan-pin" role="status" style={{ marginTop: 'var(--s-3)' }}>
              <span>Rencana menunggu persetujuan Anda.</span>
              <button type="button" className="btn primary sm" onClick={goToPlan}>
                Lihat dan setujui
              </button>
            </div>
          )}
        </div>
        </MentionsCtx.Provider>
      </div>

      <div className="composer-wrap">
        {pending.length > 0 && (
          <ul className="queue-rows" aria-label="Pesan menunggu giliran">
            {pending.map((mid) => (
              <li key={mid} className="queue-row">
                <span className="queue-text">{msgs.find((m) => m.id === mid)?.text ?? 'Pesan Anda'}</span>
                <small>Menunggu giliran</small>
                <button type="button" className="btn link" onClick={() => void queuedAction(mid, 'steer')} title={STEER_TIP}>
                  Kirim sekarang
                </button>
                <button type="button" className="icon-btn tiny" aria-label="Hapus pesan ini dari antrean" onClick={() => void queuedAction(mid, 'cancel')}>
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
        <GroupComposer
          group={group}
          members={members}
          running={running}
          phone={phone}
          admin={admin}
          kbBusy={kbBusy}
          state={state}
          onSend={sendText}
          onStop={stop}
        />
      </div>
    </section>
    </Split>
  )
}

function GroupComposer({
  group,
  members,
  running,
  phone,
  admin,
  kbBusy,
  state,
  onSend,
  onStop,
}: {
  group: { id: string; name: string; mention_only?: boolean }
  members: Bot[]
  running: boolean
  phone: boolean
  admin: boolean
  kbBusy: boolean
  state: 'loading' | 'ok' | 'error'
  onSend: (text: string, mode: 'queue' | 'steer', ids: string[]) => Promise<boolean>
  onStop: () => Promise<void>
}) {
  const [draft, setDraft] = useState('')
  const kb = useKbTray(draft)
  const [mention, setMention] = useState<{ start: number; query: string } | null>(null)
  const [pick, setPick] = useState(0)
  const box = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    if (!location.hash.includes('tulis=1')) return
    const t = window.setTimeout(() => box.current?.focus(), 150) // "Minta tim Anda" on Beranda: the message box is ready
    return () => window.clearTimeout(t)
  }, [group.id, state])

  useEffect(() => {
    const el = box.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 160) + 'px'
  }, [draft])

  function track(el: HTMLTextAreaElement) {
    const upto = el.value.slice(0, el.selectionStart)
    const m = /(^|\s)@([\p{L}\p{N}_]*)$/u.exec(upto)
    setMention(m ? { start: upto.length - m[2].length - 1, query: m[2].toLowerCase() } : null)
    setPick(0)
  }
  const options = mention ? members.filter((b) => b.name.toLowerCase().replace(/\s/g, '').startsWith(mention.query)) : []
  function choose(b: Bot) {
    if (!mention || !box.current) return
    const caret = box.current.selectionStart
    const name = '@' + b.name.replace(/\s/g, '') + ' '
    const next = draft.slice(0, mention.start) + name + draft.slice(caret)
    setDraft(next)
    setMention(null)
    const at = mention.start + name.length
    window.setTimeout(() => {
      box.current?.focus()
      box.current?.setSelectionRange(at, at)
    }, 0)
  }

  async function submit(mode: 'queue' | 'steer') {
    const text = draft.trim()
    if (!text) return
    setDraft('')
    setMention(null)
    const ids = kb.take()
    const ok = await onSend(text, mode, ids)
    if (!ok) setDraft((d) => d || text)
  }

  return (
    <>
        {group.mention_only && !running && members.length > 0 && (
          <p className="mention-note">Pegawai AI menjawab hanya jika disebut namanya, misalnya @{members[0].name.split(' ')[0]}.</p>
        )}
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault()
            void submit('queue')
          }}
        >
          {options.length > 0 && (
            <ul className="mention" role="listbox" aria-label="Anggota grup">
              {options.map((b, i) => (
                <li key={b.id} role="option" aria-selected={i === pick}>
                  <button type="button" className="mention-row" data-on={i === pick || undefined} onMouseDown={(e) => e.preventDefault()} onClick={() => choose(b)}>
                    <BotAvatar bot={b} size={24} />
                    <b>{b.name}</b>
                    <small>{roleLabel(b.role)}</small>
                  </button>
                </li>
              ))}
            </ul>
          )}
          <KbTrayView kb={kb} />
          {kbBusy && <KbLines busy />}
          <label className="sr" htmlFor="gmsg">
            Pesan untuk Grup {group.name}
          </label>
          <textarea
            id="gmsg"
            ref={box}
            rows={1}
            value={draft}
            placeholder={
              running
                ? RUNNING_PLACEHOLDER
                : group.mention_only
                  ? 'Tulis pesan untuk rekan kerja, atau @nama pegawai AI agar ia ikut menjawab.'
                  : phone
                    ? 'Tulis tugas untuk grup, atau @nama'
                    : 'Tulis pesan. Ketik @ untuk menyebut anggota.'
            }
            onChange={(e) => {
              setDraft(e.target.value)
              track(e.target)
            }}
            onKeyUp={(e) => {
              if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') track(e.currentTarget)
            }}
            onKeyDown={(e) => {
              if (options.length > 0) {
                if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
                  e.preventDefault()
                  setPick((p) => (p + (e.key === 'ArrowDown' ? 1 : options.length - 1)) % options.length)
                  return
                }
                if (e.key === 'Enter' || e.key === 'Tab') {
                  e.preventDefault()
                  choose(options[pick])
                  return
                }
                if (e.key === 'Escape') return setMention(null)
              }
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault()
                void submit(running && isSteerKey(e) ? 'steer' : 'queue')
              }
            }}
          />
          <div className="composer-actions">
            <KbAttach kb={kb} />
            {running && (
              <>
                <button type="button" className="btn stop" onClick={() => void onStop()}>
                  <span className="square" aria-hidden="true" />
                  Berhenti
                </button>
                <button type="button" className="btn soft" onClick={() => void submit('steer')} disabled={!draft.trim()} title={STEER_TIP}>
                  Kirim sekarang <kbd>{STEER_KEY}</kbd>
                </button>
              </>
            )}
            <button type="submit" className="btn primary" disabled={!draft.trim()}>
              {running ? <>Kirim setelah selesai <kbd>Enter</kbd></> : 'Kirim'}
            </button>
          </div>
        </form>
        <p className="composer-note">
          {running ? RUNNING_HINT : admin ? 'Enter untuk kirim, Shift+Enter untuk baris baru.' : ''}{' '}
          {!admin && <>Percakapan ini dapat dilihat pemilik usaha. </>}
          {admin && <a href="#/marketing">Pakai formulir brief</a>}
        </p>
    </>
  )
}

const GroupBubble = memo(function GroupBubble({ m, members, bot, queued, thought, onPlanState }: { m: GroupMsg; members: Bot[]; bot?: Bot; queued: boolean; thought?: { text: string; seconds?: number }; onPlanState: (mid: string, s: Pick<ContentPlan, 'task_id' | 'state'>) => void }) {
  if (m.role === 'system') return <p className="sys-msg">{m.text}</p>
  if (m.role === 'user') {
    const clean = cleanTaskText(m.text)
    return (
      <div className="msg user">
        {m.sender && <p className="gmsg-sender">{m.sender}</p>}
        <p>{clean}</p>
        {queued && <span className="pending-tag">Menunggu giliran, dikirim setelah semua anggota selesai menjawab</span>}
        {clean.trim() && !isTaskPrompt(m.text) && (
          <div className="msg-tools user-tools">
            <MakeTaskButton text={clean} group={m.group_id} />
          </div>
        )}
      </div>
    )
  }
  // Same rule as the server's routing (groups._mentioned): @bot-id or @first-name hands the turn to that member.
  // shortcut: old messages have no `to_bot_ids`, so the client still guesses from mentions; drop the guess once history carries it.
  const tokens = new Set([...m.text.matchAll(/@(\w+)/g)].map((x) => x[1].toLowerCase()))
  const delegates = members.filter((b) => b.id !== m.bot_id && (tokens.has(b.id.toLowerCase()) || tokens.has(b.name.split(' ')[0].toLowerCase())))
  const fromServer = m.to_bot_ids !== undefined
  const to = fromServer ? members.filter((b) => m.to_bot_ids?.includes(b.id)) : delegates
  const handOff = fromServer && to.length > 0
  return (
    <div className="msg bot gmsg" id={m.plan ? `plan-${m.id}` : undefined} data-mid={m.id} style={{ ['--bot' as string]: botColor(bot) }}>
      <BotAvatar bot={bot ?? { name: '?', color: '' }} size={32} />
      <div className="msg-body">
        <p className="gmsg-who">
          <b>{bot?.name ?? 'Pegawai'}</b>
          {bot?.role && <span>{roleLabel(bot.role)}</span>}
          {handOff && <AgentPill />}
          <time>{clock(m.created_at)}</time>
        </p>
        {thought?.text && <ThinkingBlock text={thought.text} running={false} seconds={thought.seconds} />}
        <div className={handOff ? 'bubble a2a-bubble' : 'bubble'}>
          <Md text={m.plan ? withoutPlanBlock(m.text) : m.text} />
        </div>
        {m.text.trim() && (
          <div className="msg-tools">
            <CopyButton text={m.plan ? withoutPlanBlock(m.text) : m.text} what="jawaban" />
            <GmailDraftButton text={m.plan ? withoutPlanBlock(m.text) : m.text} />
          </div>
        )}
        {to.length > 0 && (
          <p className="delegates" aria-label={fromServer ? `Untuk ${to.map((b) => b.name).join(', ')}` : `Membagi tugas ke ${to.map((b) => b.name).join(', ')}`}>
            {fromServer ? 'Untuk →' : 'Membagi tugas →'}
            {to.map((b) => (
              <span key={b.id} className="delegate" style={{ ['--bot' as string]: botColor(b) }}>
                <BotAvatar bot={b} size={16} />
                {b.name.split(' ')[0]}
              </span>
            ))}
          </p>
        )}
        {m.task && <a className="task-chip" href="#/kanban">Tugas: {m.task.title}</a>}
        {m.plan && <PlanCard groupId={m.group_id} messageId={m.id} plan={m.plan} onState={(st) => onPlanState(m.id, st)} />}
      </div>
    </div>
  )
})

// The group engine's "nothing to add" reply ([SILENT], see groups.SILENT): protocol, never words on screen.
const SILENT_MARKER = '[SILENT]'

function LiveBubble({ t, bot }: { t: Turn; bot?: Bot }) {
  const raw = t.text.trim()
  const text = SILENT_MARKER.startsWith(raw) ? '' : raw.split(SILENT_MARKER).join('').trim()
  const sm = useSmoothText(text, true)
  if (raw && !text) return null // this bot is deciding to stay silent: no bubble, no typing state
  const waiting = !text
  return (
    <div className="msg bot gmsg" style={{ ['--bot' as string]: botColor(bot) }}>
      <BotAvatar bot={bot ?? { name: '?', color: '' }} size={32} />
      <div className="msg-body">
        <p className="gmsg-who">
          <b>{bot?.name ?? 'Pegawai'}</b>
          {bot?.role && <span>{roleLabel(bot.role)}</span>}
        </p>
        <LiveSteps tools={t.tools} running writing={!waiting} />
        {t.reasoning.trim() ? <ThinkingBlock text={t.reasoning} running={waiting} /> : null}
        {!waiting && (
          <div className={sm.text.length < 6000 ? 'bubble answer-live' : 'bubble'}>
            <Md text={sm.text} caret={sm.caret} />
          </div>
        )}
      </div>
    </div>
  )
}
