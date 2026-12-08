import { useSyncExternalStore } from 'react'

// Admin screens and technical detail follow the account's role from /auth/me: owner, admin and super admin
// see them, everyone else does not. There is no per-browser switch.
const ADMIN_ROLE = /^(owner|admin|super_?admin)$/i
const listeners = new Set<() => void>()
let role: string | null = null

export const isAdminRole = (value?: string | null) => ADMIN_ROLE.test((value ?? '').trim())

/** The signed-in account's role; App sets it on login/boot and clears it on logout. */
export function setAuthRole(next: string | null) {
  const value = next && next.trim() ? next.trim() : null
  if (value === role) return
  role = value
  listeners.forEach((l) => l())
}

function subscribe(l: () => void) {
  listeners.add(l)
  return () => listeners.delete(l)
}


export function useIsAdmin(): boolean {
  return useSyncExternalStore(subscribe, () => isAdminRole(role), () => false)
}

/** The signed-in account's raw role, for the one place that names it (the sidebar footer). */
export function useAuthRole(): string | null {
  return useSyncExternalStore(subscribe, () => role, () => null)
}

/** Plain Indonesian name of a role, as Pengaturan and the sidebar show it. */
export function roleName(value?: string | null): 'Pemilik' | 'Admin' | 'Karyawan' {
  const v = (value ?? '').trim().toLowerCase()
  if (v === 'owner') return 'Pemilik'
  return isAdminRole(v) ? 'Admin' : 'Karyawan'
}

/** Whether admin-only screens and detail are shown; the same rule as `useIsAdmin`, named for its call sites. */
export const useAdminMode = useIsAdmin
