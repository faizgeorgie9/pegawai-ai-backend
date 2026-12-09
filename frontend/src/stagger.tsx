import type { ReactNode } from 'react'
import { useStagger } from './motion'

// Cards and rows enter in reading order: [data-stagger] on the list, --i on each child (useStagger writes it).
// One component per tag keeps the ref typed; the CSS lives in motion.css and is static under reduced motion.
export function StaggerUl({ className, children }: { className?: string; children: ReactNode }) {
  const ref = useStagger<HTMLUListElement>()
  return (
    <ul ref={ref} data-stagger className={className}>
      {children}
    </ul>
  )
}

export function StaggerDiv({ className, children }: { className?: string; children: ReactNode }) {
  const ref = useStagger<HTMLDivElement>()
  return (
    <div ref={ref} data-stagger className={className}>
      {children}
    </div>
  )
}

export function StaggerTbody({ children }: { children: ReactNode }) {
  const ref = useStagger<HTMLTableSectionElement>()
  return (
    <tbody ref={ref} data-stagger>
      {children}
    </tbody>
  )
}
