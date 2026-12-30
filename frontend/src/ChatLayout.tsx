import { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useIsAdmin } from './adminMode'
import { api, errText, isAbort } from './bff'
import type { Bot, Session } from './bff'
import Chat from './Chat'
import { useData } from './data'
const GroupChat = lazy(() => import('./Group'))
import { botPath, go, groupPath } from './router'
import { BotAvatar, CLOSE, DOTS, ErrorLine, I, Icon, PENCIL, PLUS, TRASH, ago, botColor, roleLabel, teamLabel } from './ui'
import { Preparing } from './ai-alive'
import { PageState, statusText } from './ui-basic'
import './chat.css'
import './telegram.css'

// Chat and Grup: a left column with the list (agents by team, or groups) and the conversation on the right.
// Under 900 px the column is the page itself until something is chosen; after that it opens as a sheet from the header.
const WIDE = '(min-width: 901px)'
const remember = (key: string, id?: string) => {
  try {
    if (id) localStorage.setItem(key, id)
    return localStorage.getItem(key) ?? ''
  } catch {
    return ''
  }
}

// The team's project manager is the main contact: listed first in its team.
const isLead = (b: Bot) => /project manager/i.test(b.role)

const titleOf = (s: Session) => s.title || s.preview.replace(/\.{3}$/, '') || 'Obrolan tanpa judul'

const PAGE = 30
const merge = (fresh: Session[], old: Session[]) => {
  const have = new Set(fresh.map((s) => s.id))
  return [...fresh, ...old.filter((s) => !have.has(s.id))].sort((a, b) => b.lastActive - a.lastActive)
}

// The session list of the open bot: both the rail and the chat use it. The newest page first; "Muat lebih banyak" adds older ones.
function useSessions(botId?: string, sid?: string) {
  const [sessions, setSessions] = useState<Session[]>([])
  const [next, setNext] = useState<number | null>(null)
  const paged = useRef(false) // older pages are on screen: a refresh of the first page must not move `next` back
  const sidNow = useRef(sid)
  sidNow.current = sid
  const [state, setState] = useState<'loading' | 'ok' | 'error'>('loading')
  const [error, setError] = useState('')
  const ctl = useRef<AbortController | null>(null)
  const refresh = useCallback(
    (quiet = false) => {
      if (!botId) return
      ctl.current?.abort()
      const c = (ctl.current = new AbortController())
      api.sessions(botId, { limit: PAGE, sid: sidNow.current }, c.signal).then(
        (r) => {
          if (paged.current) setSessions((cur) => merge(r.items, cur))
          else {
            setSessions(r.items)
            setNext(r.next)
          }
          setState('ok')
        },
        (e) => {
          if (isAbort(e)) return
          if (!quiet) {
            setError(errText(e))
            setState('error')
          }
        },
      )
    },
    [botId],
  )
  const bot = useRef(botId)
  const loadMore = useCallback(async () => {
    if (!botId || next === null) return
    const r = await api.sessions(botId, { limit: PAGE, offset: next })
    if (bot.current !== botId) return
    paged.current = true
    setSessions((cur) => merge(cur, r.items))
    setNext(r.next)
  }, [botId, next])
  useEffect(() => {
    bot.current = botId
    paged.current = false
    setSessions([])
    setNext(null)
    setState('loading')
    refresh()
    return () => ctl.current?.abort()
  }, [refresh, botId])
  return { sessions, state, error, refresh, setSessions, more: next !== null, loadMore }
}
type Hist = ReturnType<typeof useSessions>

function Rail({ label, title, action, open, onClose, children }: { label: string; title: string; action: React.ReactNode; open: boolean; onClose: () => void; children: React.ReactNode }) {
  return (
    <>
      <nav className="rail" aria-label={label} data-open={open || undefined}>
        <header className="rail-head">
          <h2>{title}</h2>
          {action}
          <button className="icon-btn close-rail" aria-label="Tutup daftar" onClick={onClose}>
            <Icon d={CLOSE} />
          </button>
        </header>
        <div className="rail-body">{children}</div>
      </nav>
      {open && <button className="scrim rail-scrim" aria-label="Tutup daftar" onClick={onClose} />}
    </>
  )
}

function Intro({ title, text, children }: { title: string; text: string; children?: React.ReactNode }) {
  return (
    <section className="page intro" aria-labelledby="intro-h">
      <div className="empty">
        <h2 id="intro-h">{title}</h2>
        <p>{text}</p>
        {children}
      </div>
    </section>
  )
}

export function ChatLayout({ botId, sid }: { botId?: string; sid?: string }) {
  const { bots, loadState, error, reload, setDialog } = useData()
  const canCreate = useIsAdmin()
  const hist = useSessions(botId, sid)
  const bot = bots.find((b) => b.id === botId)
  const [open, setOpen] = useState(false)
  const [whoOpen, setWhoOpen] = useState(false)
  const [menu, setMenu] = useState<string | null>(null)
  const teams = useMemo(() => {
    const grouped = bots.reduce<Record<string, Bot[]>>((acc, b) => ((acc[b.team] ??= []).push(b), acc), {})
    for (const list of Object.values(grouped)) list.sort((a, b) => Number(isLead(b)) - Number(isLead(a))) // stable: the rest keep their order
    return grouped
  }, [bots])

  useEffect(() => {
    setOpen(false)
    setWhoOpen(false)
  }, [botId, sid])
  // On a wide screen "Chat" opens the agent you used last (or the first one); on a phone the list is the page.
  useEffect(() => {
    const last = remember('pa.lastBot', botId)
    if (!botId && loadState === 'ok' && window.matchMedia(WIDE).matches) {
      const target = bots.find((b) => b.id === last) ?? bots[0]
      if (target) go(botPath(target.id), true)
    }
  }, [botId, bots, loadState])
  useEffect(() => {
    if (!whoOpen) return
    const off = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setWhoOpen(false)
    }
    document.addEventListener('keydown', off)
    return () => document.removeEventListener('keydown', off)
  }, [whoOpen])
  useEffect(() => {
    if (!menu) return
    const off = () => setMenu(null)
    document.addEventListener('click', off)
    return () => document.removeEventListener('click', off)
  }, [menu])

  // The history sits below the employee switcher: open the sheet on a phone and put the keyboard on the first conversation.
  function showHistory() {
    setWhoOpen(false)
    setOpen(true)
    window.setTimeout(() => document.querySelector<HTMLElement>('#chat-history .sess-main')?.focus(), 50)
  }

  return (
    <div className="with-rail" data-picked={botId ? '' : undefined}>
      <Rail
        label="Pegawai dan riwayat percakapan"
        title="Pegawai"
        action={
          canCreate ? (
            <a className="btn soft sm" href="#/agen/baru">
              Pegawai AI baru
            </a>
          ) : undefined
        }
        open={open}
        onClose={() => setOpen(false)}
      >
        {bot && (
          <section className="rail-who" aria-label="Pegawai yang sedang dibuka">
            <button
              type="button"
              className="who-btn"
              aria-expanded={whoOpen}
              aria-controls="who-list"
              style={{ ['--bot' as string]: botColor(bot) }}
              onClick={() => setWhoOpen((v) => !v)}
            >
              <BotAvatar bot={bot} size={32} />
              <span className="bot-text">
                <span className="bot-name">
                  <b>{bot.name}</b>
                </span>
                <small className="st">{roleLabel(bot.role)}</small>
              </span>
              <span className="who-change">{whoOpen ? 'Tutup' : 'Ganti'}</span>
              <Icon d={I.down} size={16} />
            </button>
          </section>
        )}
        <div id="who-list" className="who-list" hidden={!!bot && !whoOpen}>
          {loadState === 'loading' && <Preparing what="daftar pegawai" size="sm" min={160} />}
          {loadState === 'error' && bots.length === 0 && <ErrorLine text={error} onRetry={reload} />}
          {loadState === 'ok' && bots.length === 0 && (
            <p className="quiet pad">
              {canCreate ? 'Belum ada pegawai AI. Klik Pegawai AI baru untuk membuat yang pertama.' : 'Minta pemilik akun membuatkan pegawai AI untuk Anda.'}
            </p>
          )}
          {Object.entries(teams).map(([team, list]) => (
            <div key={team} className="bot-group" data-team={team}>
              <h3>{teamLabel(team)}</h3>
              <ul>
                {list.map((b) => (
                  <li key={b.id} className="bot-li">
                    <a className="row" href={'#' + botPath(b.id)} aria-current={botId === b.id ? 'page' : undefined} title={roleLabel(b.role)} style={{ ['--bot' as string]: botColor(b) }}>
                      <BotAvatar bot={b} size={28} />
                      <span className="bot-text">
                        <span className="bot-name">
                          <b>{b.name}</b>
                          {isLead(b) && <small className="lead">Kontak utama</small>}
                        </span>
                        <small className="st">{b.status === 'idle' && !b.deleteError ? roleLabel(b.role) : statusText(b)}</small>
                      </span>
                      <span className="status-dot" data-s={b.status} role="img" aria-label={b.status === 'idle' ? 'Siap' : b.status === 'working' ? 'Bekerja' : 'Berdiskusi'} />
                    </a>
                    {canCreate && (
                      <span className="row-menu">
                        <button
                          className="icon-btn"
                          aria-label={`Menu ${b.name}`}
                          aria-expanded={menu === b.id}
                          onClick={(e) => {
                            e.stopPropagation()
                            setMenu(menu === b.id ? null : b.id)
                          }}
                        >
                          <Icon d={DOTS} />
                        </button>
                        {menu === b.id && (
                          <div className="popmenu" role="menu">
                            <button
                              role="menuitem"
                              onClick={() => {
                                setMenu(null)
                                setDialog({ kind: 'edit', bot: b })
                              }}
                            >
                              <Icon d={PENCIL} />
                              Atur pegawai
                            </button>
                            {!b.builtin && (
                              <button role="menuitem" onClick={() => setDialog({ kind: 'delete', bot: b })}>
                                <Icon d={TRASH} />
                                Hapus pegawai
                              </button>
                            )}
                          </div>
                        )}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        {bot && <History bot={bot} hist={hist} sid={sid} />}
      </Rail>

      <div className="rail-main">
        {botId ? (
          bot ? (
            <Chat key={bot.id} bot={bot} sid={sid} sessions={hist.sessions} onSessions={() => hist.refresh(true)} onRail={() => setOpen(true)} onHistory={showHistory} />
          ) : (
            <PageState what="Pegawai AI" loadState={loadState} error={error} reload={reload} />
          )
        ) : loadState !== 'ok' ? (
          <PageState what="Pegawai AI" loadState={loadState} error={error} reload={reload} />
        ) : bots.length === 0 ? (
          <Intro
            title="Belum ada pegawai AI"
            text={canCreate ? 'Buat yang pertama, lalu ajak bicara di sini.' : 'Minta pemilik akun membuatkan pegawai AI untuk Anda.'}
          >
            {canCreate && (
              <a className="btn primary" href="#/agen/baru">
                Pegawai AI baru
              </a>
            )}
          </Intro>
        ) : (
          <Intro title="Pilih pegawai" text="Pilih salah satu pegawai AI di daftar untuk mulai mengobrol. Untuk beberapa pegawai sekaligus, buka tab Grup.">
            <p className="quiet small">
              <a className="empty-link" href="#/obrolan/grup">
                Buka Grup
              </a>
            </p>
          </Intro>
        )}
      </div>
    </div>
  )
}

export function GroupLayout({ groupId }: { groupId?: string }) {
  const { bots, groups, loadState, error, reload, setDialog } = useData()
  const canCreate = useIsAdmin()
  // A group needs two members: below that "Grup baru" could only open a dialog with nothing to pick.
  const canTeam = bots.length >= 2
  const gid = groupId
  const [open, setOpen] = useState(false)
  useEffect(() => setOpen(false), [groupId])
  useEffect(() => {
    const last = remember('pa.lastGroup', gid)
    if (!groupId && loadState === 'ok' && window.matchMedia(WIDE).matches) {
      const target = groups.find((g) => g.id === last) ?? groups[0]
      if (target) go(groupPath(target.id), true)
    }
  }, [groupId, groups, loadState])

  return (
    <div className="with-rail" data-picked={gid ? '' : undefined}>
      <Rail
        label="Daftar grup"
        title="Grup"
        action={
          canCreate && canTeam ? (
            <button className="btn soft sm" onClick={() => setDialog({ kind: 'group' })}>
              Grup baru
            </button>
          ) : undefined
        }
        open={open}
        onClose={() => setOpen(false)}
      >
        {loadState === 'loading' && <Preparing what="daftar grup" size="sm" min={160} />}
        {loadState === 'error' && groups.length === 0 && <ErrorLine text={error} onRetry={reload} />}
        {loadState === 'ok' && groups.length === 0 && (
          <p className="quiet pad">
            {canTeam
              ? 'Belum ada grup. Grup berisi 2 sampai 6 pegawai yang mengerjakan satu tugas bersama. Klik Grup baru.'
              : canCreate
                ? 'Grup butuh minimal 2 pegawai AI. Buat satu pegawai lagi dulu.'
                : 'Minta pemilik akun membuatkan pegawai AI untuk Anda.'}
          </p>
        )}
        <ul>
          {groups.map((g) => {
            const ms = g.members.map((m) => bots.find((b) => b.id === m)).filter((b): b is Bot => !!b)
            const names = ms.map((b) => b.name).join(', ') || `${g.members.length} anggota`
            return (
              <li key={g.id}>
                <a className="row" href={'#' + groupPath(g.id)} aria-current={gid === g.id ? 'page' : undefined}>
                  <span className="avatar-stack" aria-hidden="true">
                    {ms.slice(0, 3).map((b) => (
                      <BotAvatar key={b.id} bot={b} size={24} />
                    ))}
                    {g.humans.length > 0 && <span className="avatar-more">+{g.humans.length}</span>}
                  </span>
                  <span className="bot-text">
                    <b>{g.name}</b>
                    <small className="st">{g.running ? 'Diskusi berjalan' : `${names}${g.humans.length ? ` + ${g.humans.length} orang` : ''}`}</small>
                  </span>
                  {g.running && <span className="live-dot" role="img" aria-label="Diskusi berjalan" />}
                </a>
              </li>
            )
          })}
        </ul>
      </Rail>

      <div className="rail-main">
        {gid ? (
          <Suspense fallback={<Preparing what="grup" min={240} />}>
            <GroupChat key={gid} id={gid} onRail={() => setOpen(true)} />
          </Suspense>
        ) : loadState !== 'ok' ? (
          <PageState what="Grup" loadState={loadState} error={error} reload={reload} />
        ) : canTeam ? (
          canCreate ? (
            <Intro title="Pilih grup" text="Beberapa pegawai AI bekerja sama dalam satu obrolan. Pilih grup di kiri, atau buat grup baru.">
              <button className="btn primary hide-narrow" onClick={() => setDialog({ kind: 'group' })}>
                Grup baru
              </button>
            </Intro>
          ) : (
            <Intro title="Pilih grup" text="Pilih grup di kiri. Obrolan di grup ikut terlihat pemilik usaha." />
          )
        ) : (
          <Intro
            title="Grup"
            text={
              canCreate
                ? 'Grup berisi minimal 2 pegawai AI. Buat satu pegawai lagi untuk mulai bekerja bersama.'
                : 'Minta pemilik akun membuatkan pegawai AI untuk Anda.'
            }
          >
            {canCreate && (
              <a className="btn primary hide-narrow" href="#/agen/baru">
                Pegawai AI baru
              </a>
            )}
          </Intro>
        )}
      </div>
    </div>
  )
}

function History({ bot, hist, sid }: { bot: Bot; hist: Hist; sid?: string }) {
  const { sessions, state, error, refresh, setSessions } = hist
  const [problem, setProblem] = useState('')
  const [busy, setBusy] = useState(false)

  async function more() {
    setBusy(true)
    setProblem('')
    await hist.loadMore().catch((e) => setProblem(errText(e)))
    setBusy(false)
  }
  async function rename(s: Session, title: string) {
    const t = title.trim()
    if (!t || t === s.title) return
    const before = sessions
    setSessions((cur) => cur.map((x) => (x.id === s.id ? { ...x, title: t } : x)))
    try {
      await api.renameSession(bot.id, s.id, t)
    } catch (e) {
      setSessions(before)
      setProblem(errText(e))
    }
  }
  async function remove(s: Session) {
    try {
      await api.deleteSession(bot.id, s.id)
      setSessions((cur) => cur.filter((x) => x.id !== s.id))
      if (s.id === sid) go(botPath(bot.id))
    } catch (e) {
      setProblem(errText(e))
    }
  }

  return (
    <section className="history" id="chat-history" aria-label={`Riwayat percakapan ${bot.name}`}>
      <div className="sec-head">
        <h3>
          Riwayat
          {sessions.length > 0 && !hist.more && <span className="pill neutral count-pill num">{sessions.length}</span>}
        </h3>
        <button className="btn soft sm" title="Mulai percakapan baru, riwayat lama tetap ada" onClick={() => go(botPath(bot.id))}>
          <Icon d={PLUS} />
          Obrolan baru
        </button>
      </div>
      {problem && (
        <p className="problem-bar small" role="alert">
          {problem}
        </p>
      )}
      {state === 'loading' && <Preparing what="riwayat obrolan" size="sm" min={160} />}
      {state === 'error' && (
        <ErrorLine
          text={error}
          onRetry={() => {
            hist.setSessions([])
            refresh()
          }}
        />
      )}
      {state === 'ok' && sessions.length === 0 && <p className="quiet pad">Belum ada percakapan.</p>}
      <ul>
        {sessions.map((s) => (
          <SessionRow key={s.id} botId={bot.id} botName={bot.name} s={s} current={s.id === sid} onRename={(t) => void rename(s, t)} onDelete={() => void remove(s)} />
        ))}
        {hist.more && (
          <li className="sess-more">
            <button type="button" className="btn soft sm" disabled={busy} onClick={() => void more()}>
              {busy ? 'Memuat…' : 'Muat lebih banyak'}
            </button>
          </li>
        )}
      </ul>
    </section>
  )
}

function SessionRow(p: { botId: string; botName: string; s: Session; current: boolean; onRename: (t: string) => void; onDelete: () => void }) {
  const [mode, setMode] = useState<'view' | 'edit' | 'confirm'>('view')
  const [name, setName] = useState('')
  const rowRef = useRef<HTMLLIElement>(null)
  const title = titleOf(p.s)
  const agoText = ago(p.s.lastActive)
  const fromTelegram = p.s.source === 'telegram'
  const peer = p.s.peer
  // Where the conversation came from: another agent first (handed over), else its Telegram bot.
  const src = peer ? 'Dari ' + (peer.name || 'pegawai lain') : fromTelegram ? 'Telegram' : ''
  const label = peer ? `${title}, dari pegawai ${peer.name || 'pegawai lain'}, ${agoText}` : fromTelegram ? `${title}, dari Telegram, ${agoText}` : undefined
  // The history list scrolls: without this, a delete click on a row near the fold looks like nothing happened.
  useEffect(() => {
    if (mode === 'confirm') rowRef.current?.scrollIntoView({ block: 'nearest' })
  }, [mode])
  if (mode === 'edit') {
    return (
      <li className="sess editing">
        <input
          className="rename"
          autoFocus
          value={name}
          maxLength={80}
          aria-label="Judul baru"
          onChange={(e) => setName(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              p.onRename(name)
              setMode('view')
            } else if (e.key === 'Escape') setMode('view')
          }}
          onBlur={() => {
            p.onRename(name)
            setMode('view')
          }}
        />
      </li>
    )
  }
  if (mode === 'confirm') {
    return (
      <li className="sess confirm" role="alert" ref={rowRef}>
        <span>
          Hapus percakapan &ldquo;{title}&rdquo;? Hanya percakapan ini yang dihapus. Ingatan {p.botName} dan dokumen di Pengetahuan tidak berubah.
        </span>
        <span className="confirm-actions">
          <button
            className="btn danger"
            onClick={() => {
              setMode('view')
              p.onDelete()
            }}
          >
            Hapus percakapan
          </button>
          <button className="btn quiet-btn" onClick={() => setMode('view')}>
            Batal
          </button>
        </span>
      </li>
    )
  }
  return (
    <li className="sess" aria-current={p.current ? 'true' : undefined}>
      <a className="sess-main" href={'#' + botPath(p.botId, p.s.id)} aria-label={label}>
        {src ? (
          <div className="sess-line">
            <span className="sess-title">{title}</span>
            <span className="pill plain sess-src">{src}</span>
          </div>
        ) : (
          <span className="sess-title">{title}</span>
        )}
        <span className="sess-time">{agoText}</span>
      </a>
      <span className="sess-actions">
        <button
          className="icon-btn"
          aria-label={`Ubah judul ${title}`}
          onClick={() => {
            setName(title)
            setMode('edit')
          }}
        >
          <Icon d={PENCIL} />
        </button>
        <button className="icon-btn" aria-label={`Hapus percakapan ${title}`} onClick={() => setMode('confirm')}>
          <Icon d={TRASH} />
        </button>
      </span>
    </li>
  )
}
