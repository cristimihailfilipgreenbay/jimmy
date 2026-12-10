import { useState, type ReactNode } from 'react'

/**
 * Opens and closes its content with a height and fade animation (`.reveal-panel` in
 * `index.css`). The content is mounted only while open, and until the close animation
 * ends, so a form inside starts empty each time. Closed content cannot be focused.
 */
export function Collapse({ open, id, children }: { open: boolean; id?: string; children: ReactNode }) {
  const [mounted, setMounted] = useState(open)
  if (open && !mounted) setMounted(true)
  // With reduced motion the animation is switched off and never ends, so unmount at once.
  if (!open && mounted && window.matchMedia('(prefers-reduced-motion: reduce)').matches) setMounted(false)

  if (!mounted) return null
  return (
    <div
      id={id}
      className="reveal-panel"
      data-open={open}
      inert={!open}
      onAnimationEnd={(e) => {
        if (!open && e.target === e.currentTarget) setMounted(false)
      }}
    >
      {/* The padding, offset by the negative margin, leaves room for focus rings. */}
      <div className="-m-1 min-h-0 overflow-hidden p-1">{children}</div>
    </div>
  )
}
