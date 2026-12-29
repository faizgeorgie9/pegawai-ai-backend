import { useEffect, useRef, useState } from 'react'

// Motion B helpers. Tiny on purpose: the CSS does the work, these only feed it.
export const motionReduced = () =>
  typeof window !== 'undefined' && !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

// Writes --i on every child for [data-stagger], including children added later. Once the first batch has
// entered, the marker is removed: a refresh or poll that swaps children in place never replays the entrance.
const LAST_STEP = 11 // children after the twelfth enter together, so a list of 60 is complete in under 1.5 s
export function useStagger<T extends HTMLElement = HTMLElement>() {
  const ref = useRef<T>(null)
  useEffect(() => {
    const parent = ref.current
    if (!parent) return
    let timer = 0
    let mo: MutationObserver | null = null
    const mark = () => {
      if (!parent.hasAttribute('data-stagger')) return
      const kids = Array.from(parent.children) as HTMLElement[]
      if (!kids.length) return
      kids.forEach((el, i) => el.style.setProperty('--i', String(Math.min(i, LAST_STEP))))
      // 620 ms entrance plus 70 ms between children, then the marker goes.
      window.clearTimeout(timer)
      timer = window.setTimeout(() => {
        parent.removeAttribute('data-stagger')
        mo?.disconnect()
      }, 620 + Math.min(kids.length - 1, LAST_STEP) * 70 + 40)
    }
    mark()
    if (typeof MutationObserver === 'undefined') return
    mo = new MutationObserver(mark)
    mo.observe(parent, { childList: true })
    return () => {
      window.clearTimeout(timer)
      mo?.disconnect()
    }
  }, [])
  return ref
}

// Puts .tab-ind under the active tab: same spring as the prototype's Masuk/Daftar switch.
export function useTabIndicator(active: number) {
  const track = useRef<HTMLDivElement>(null)
  const ind = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    const move = () => {
      const tabs = track.current?.querySelectorAll<HTMLElement>('[role="tab"], button')
      const el = tabs?.[active]
      const fill = ind.current
      if (!el || !fill) return
      fill.style.width = `${el.offsetWidth}px`
      fill.style.transform = `translateX(${el.offsetLeft}px)`
    }
    move()
    if (!track.current || typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(move)
    ro.observe(track.current)
    Array.from(track.current.children).forEach((el) => ro.observe(el))
    return () => ro.disconnect()
  }, [active])
  return { track, ind }
}

// Number ticker: counts from the previous value to the new one, once. Reduced motion shows the value at once.
export function useCountUp(target: number, ms = 900): number {
  const [n, setN] = useState(0)
  const shown = useRef(0)
  useEffect(() => {
    if (motionReduced()) {
      shown.current = target
      setN(target)
      return
    }
    const from = shown.current
    const start = performance.now()
    let raf = 0
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / ms)
      const v = from + (target - from) * (1 - Math.pow(1 - t, 3))
      shown.current = v
      setN(v)
      if (t < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [target, ms])
  return Math.round(n)
}
