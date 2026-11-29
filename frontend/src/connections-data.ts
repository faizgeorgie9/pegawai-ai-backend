import { useCallback } from 'react'
import { api } from './bff'
import { cachedRead } from './session-cache'
import { useLoad } from './ui-basic'

// Real per-user connections (BFF: bff/connections.py). The state comes from the BFF; nothing here pretends to be connected.
// Kept in its own module so screens that only read the list (the Gmail draft button, the Drive picker) do not pull
// the Aplikasi page, its social/WhatsApp cards and their stylesheets into their route.
export function useConnections() {
  const fn = useCallback(() => cachedRead('connections', () => api.connections()), [])
  return useLoad(fn)
}
