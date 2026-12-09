import { useEffect, useRef } from 'react'
import type { KeyboardEventHandler, ReactNode, RefObject } from 'react'
import { useTabIndicator } from './motion'

// One sliding fill under the current tab. The tabs stay plain buttons (their own roles, keyboard handling and
// disabled state are untouched); only the selected element moves, so a switch reads as one spring instead of two
// buttons changing colour. `useTabIndicator` writes the fill's width and offset.
export function TabTrack({
  active,
  label,
  labelledBy,
  role = 'tablist',
  className,
  onKeyDown,
  trackRef,
  children,
}: {
  active: number
  label?: string
  labelledBy?: string
  role?: 'tablist' | 'group'
  className?: string
  onKeyDown?: KeyboardEventHandler<HTMLDivElement>
  trackRef?: RefObject<HTMLDivElement | null>
  children: ReactNode
}) {
  const { track, ind } = useTabIndicator(active)
  // The strip wraps on a phone; the fill must follow the active button, not the whole two-row track.
  useEffect(() => {
    const box = track.current
    const fill = ind.current
    if (!box || !fill) return
    const size = () => {
      const el = box.querySelectorAll<HTMLElement>('[role="tab"], button')[active]
      if (!el) return
      fill.style.top = `${el.offsetTop}px`
      fill.style.height = `${el.offsetHeight}px`
      fill.style.bottom = 'auto'
    }
    size()
    if (typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(size)
    ro.observe(box)
    Array.from(box.children).forEach((el) => ro.observe(el))
    return () => ro.disconnect()
  }, [active])
  return (
    <div
      ref={(el) => {
        track.current = el
        if (trackRef) trackRef.current = el
      }}
      className={'tab-track' + (className ? ' ' + className : '')}
      role={role}
      aria-label={label}
      aria-labelledby={labelledBy}
      onKeyDown={onKeyDown}
    >
      <span className="tab-ind" ref={ind} aria-hidden="true" />
      {children}
    </div>
  )
}

// The same move down a column (Pengaturan's sections). The nav is the positioning box; under 760 px it becomes a
// row of tabs and CSS hides the fill, so the underline the row already had takes over.
export function useTabIndicatorY(active: number) {
  const track = useRef<HTMLElement>(null)
  const ind = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    const move = () => {
      const items = track.current?.querySelectorAll<HTMLElement>('a, button')
      const el = items?.[active]
      const fill = ind.current
      if (!el || !fill) return
      fill.style.height = `${el.offsetHeight}px`
      fill.style.transform = `translateY(${el.offsetTop}px)`
    }
    move()
    const box = track.current
    if (!box || typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(move)
    ro.observe(box)
    Array.from(box.children).forEach((el) => ro.observe(el))
    return () => ro.disconnect()
  }, [active])
  return { track, ind }
}
