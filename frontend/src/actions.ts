import { useEffect, useSyncExternalStore } from 'react'
import { api } from './bff'
import type { PendingAction } from './bff'
import { useData } from './data'

// Approval cards for risky agent actions (delete a file, send an email): the agent only asks, the user decides.
// One shared list for the whole app: the BFF announces every change on the global stream, so a single fetch serves
// the sidebar badge, Beranda and every chat. Before, each consumer fetched on mount, and Beranda's two consumers
// (sidebar and page) sent /actions twice on the same load.
// The hooks live apart from the card so the first chunk (the sidebar badge) does not pull the card's CSS and
// its lazy social preview with it.

let items: PendingAction[] = []
let inFlight: Promise<void> | null = null
let lastAt = 0
let owner = ''
const listeners = new Set<() => void>()

// The token scopes the list: after another account signs in, its decisions cannot keep the previous list on screen.
const tokenScope = () => {
  try {
    return localStorage.getItem('pegawai_ai_token') ?? ''
  } catch {
    return ''
  }
}

function publish(next: PendingAction[]) {
  items = next
  listeners.forEach((fn) => fn())
}

// One request at a time. A second caller while it runs gets the same promise; callers that mount together
// (the sidebar and the page in one commit) share one read instead of sending one each.
export function refreshActions(): Promise<void> {
  if (inFlight) return inFlight
  const who = tokenScope()
  const p = api.actions().then(
    (next) => {
      if (who === tokenScope()) publish(next)
    },
    () => undefined, // a failed refresh keeps what is on screen
  )
  lastAt = Date.now()
  inFlight = p
  void p.then(() => {
    if (inFlight === p) inFlight = null
  })
  return p
}

const subscribe = (fn: () => void) => {
  const who = tokenScope()
  if (who !== owner) {
    owner = who
    items = []
    lastAt = 0
  }
  listeners.add(fn)
  // A screen that mounts long after the list was read gets a fresh copy; SSE keeps live actions fresh in between.
  if (Date.now() - lastAt > 60_000) void refreshActions()
  return () => {
    listeners.delete(fn)
  }
}

export function seedActions(next: PendingAction[]): void {
  owner = tokenScope()
  lastAt = Date.now()
  inFlight = null
  publish(next)
}

export function resetActions(): void {
  owner = ''
  lastAt = 0
  inFlight = null
  publish([])
}

export function useActions(): PendingAction[] {
  const { on } = useData()
  const list = useSyncExternalStore(subscribe, () => items)
  useEffect(() => on('action', () => void refreshActions()), [on])
  return list
}

const RECENT = 60 * 60 * 1000 // a decided card stays visible for an hour so the result can be read
const isRecent = (a: PendingAction) => a.status === 'pending' || (!!a.decided_at && Date.now() - new Date(a.decided_at).getTime() < RECENT)

// What to show where: pending ones and just-decided ones. `match` narrows to one chat or team.
export function useVisibleActions(match?: (a: PendingAction) => boolean): PendingAction[] {
  return useActions().filter((a) => isRecent(a) && (!match || match(a)))
}
