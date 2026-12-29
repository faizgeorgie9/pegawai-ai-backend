// The live stream carries the browser notifications, which only show while the tab is hidden: a dropped stream must
// come back in a hidden tab as well, and a long healthy connection must not leave a long wait behind.
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { subscribe } from './bff'

const closedStream = () => new Response(new ReadableStream({ start: (c) => c.close() }), { status: 200 })
const fetchMock = vi.fn()

beforeEach(() => {
  vi.useFakeTimers()
  vi.stubGlobal('fetch', fetchMock)
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden')
})
afterEach(() => {
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  fetchMock.mockReset()
})

it('reconnects in a hidden tab, quickly after a working connection and slower while the server is down', async () => {
  fetchMock.mockImplementation(() => Promise.resolve(closedStream()))
  const stop = subscribe('/events', {})
  for (let i = 1; i <= 6; i++) await vi.advanceTimersByTimeAsync(1900)
  expect(fetchMock.mock.calls.length).toBeGreaterThanOrEqual(6) // every reconnect worked, so the wait never grew

  fetchMock.mockReset()
  fetchMock.mockImplementation(() => Promise.reject(new TypeError('offline')))
  await vi.advanceTimersByTimeAsync(60_000)
  expect(fetchMock.mock.calls.length).toBeGreaterThanOrEqual(4)
  expect(fetchMock.mock.calls.length).toBeLessThanOrEqual(8)
  stop()
  const n = fetchMock.mock.calls.length
  await vi.advanceTimersByTimeAsync(60_000)
  expect(fetchMock.mock.calls.length).toBe(n)
})
