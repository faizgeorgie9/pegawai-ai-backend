// jsdom plus the handful of browser APIs the app relies on. Only platform gaps live here; no product code.
import { afterEach, vi } from 'vitest'
import { cleanup } from '@testing-library/react'

// Blob URLs: jsdom has no implementation. Tests that care about them spy on these functions.
let urlSeq = 0
if (typeof URL.createObjectURL !== 'function') {
  URL.createObjectURL = () => `blob:test/${++urlSeq}`
}
if (typeof URL.revokeObjectURL !== 'function') {
  URL.revokeObjectURL = () => undefined
}

// <dialog> top layer: jsdom does not implement showModal/close behaviour the app uses for its panels.
if (typeof HTMLDialogElement !== 'undefined') {
  if (typeof HTMLDialogElement.prototype.showModal !== 'function') {
    HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
      this.setAttribute('open', '')
    }
  }
  if (typeof HTMLDialogElement.prototype.close !== 'function') {
    HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
      this.removeAttribute('open')
      this.dispatchEvent(new Event('close'))
    }
  }
}

// Layout APIs jsdom lacks; components call them to keep focus and scroll position.
if (!Element.prototype.scrollIntoView) Element.prototype.scrollIntoView = () => undefined
if (!window.matchMedia) {
  window.matchMedia = (query: string) =>
    ({
      matches: false,
      media: query,
      onchange: null,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
      addListener: () => undefined,
      removeListener: () => undefined,
      dispatchEvent: () => false,
    }) as MediaQueryList
}
if (!window.scrollTo) window.scrollTo = () => undefined

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  try {
    localStorage.clear()
    sessionStorage.clear()
  } catch {
    /* private mode in the runner: nothing to clear */
  }
  history.replaceState(null, '', '/')
  document.body.innerHTML = ''
})
