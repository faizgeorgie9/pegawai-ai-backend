// A brand-new owner's first step. After login, an admin with no employees made here is taken to #/mulai
// once. Choosing "Lewati, saya tambah sendiri" or finishing the wizard is remembered per account, so the
// app never forces the same person twice; Beranda keeps its own start card either way.
import { useEffect } from 'react'
import type { Bot } from './bff'

const TOKEN_KEY = 'pegawai_ai_token'
const SETTLED = 'pegawai.mulai.selesai'
const REMINDER = 'pegawai.profil.pengingat'

/** The signed-in account id from the session token's subject. A UI preference key only, never a security check. */
export function accountId(): string {
  try {
    const part = (localStorage.getItem(TOKEN_KEY) ?? '').split('.')[1] ?? ''
    if (!part) return 'tamu'
    const b64 = part.replace(/-/g, '+').replace(/_/g, '/')
    const bytes = Uint8Array.from(atob(b64.padEnd(Math.ceil(b64.length / 4) * 4, '=')), (c) => c.charCodeAt(0))
    const payload = JSON.parse(new TextDecoder().decode(bytes))
    return String(payload.sub ?? 'tamu')
  } catch {
    return 'tamu'
  }
}

const hasFlag = (base: string) => {
  try {
    return localStorage.getItem(`${base}.${accountId()}`) === '1'
  } catch {
    return false // private mode: the prompt may come back next visit, which is better than hiding the start card
  }
}
const setFlag = (base: string) => {
  try {
    localStorage.setItem(`${base}.${accountId()}`, '1')
  } catch {
    /* private mode: this visit only */
  }
}

/** The owner skipped or finished #/mulai: no automatic trip there again. */
export const startSettled = () => hasFlag(SETTLED)
export const settleStart = () => setFlag(SETTLED)
/** The gentle "Lengkapi Profil Bisnis" card on Beranda, dismissed by the owner. */
export const reminderHidden = () => hasFlag(REMINDER)
export const hideReminder = () => setFlag(REMINDER)

// Once per account for this app session: a manual trip back to Beranda before deciding does not bounce again.
const redirected = new Set<string>()

export function useAutoStart(isAdmin: boolean, ready: boolean, bots: Bot[]) {
  useEffect(() => {
    if (!ready || !isAdmin) return
    if (bots.some((b) => !b.builtin)) return // the owner already made an employee themselves
    if (startSettled()) return
    const who = accountId()
    if (redirected.has(who)) return
    redirected.add(who)
    if (location.hash !== '#/mulai') location.hash = '#/mulai'
  }, [isAdmin, ready, bots])
}
