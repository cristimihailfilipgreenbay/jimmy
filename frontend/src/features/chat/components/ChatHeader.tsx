import { List, MoreHorizontal } from 'lucide-react'
import { Button } from '@/components/ui/button'

// Above the messages: which chat is open, how long it is, and its menu. It stays under the app
// bar while the messages scroll. On a phone it also holds the button that opens the list of
// chats, which is where a new chat is started.
export function ChatHeader({
  title,
  subtitle,
  chatCount,
  canOpenMenu,
  onChats,
  onMenu,
}: {
  title: string
  subtitle: string
  chatCount: number
  canOpenMenu: boolean
  onChats: () => void
  onMenu: (x: number, y: number, returnTo: HTMLElement) => void
}) {
  return (
    <div className="sticky top-14 z-20 -mx-4 flex items-center gap-2 border-b border-border bg-background/95 px-4 py-2.5 backdrop-blur">
      <Button variant="outline" size="sm" className="lg:hidden" aria-haspopup="dialog" onClick={onChats}>
        <List /> Chats
        <span className="rounded-full bg-muted px-1.5 text-[11px] tabular-nums">{chatCount}</span>
      </Button>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-semibold">{title}</p>
        <p className="truncate text-xs text-muted-foreground">{subtitle}</p>
      </div>
      {canOpenMenu && (
        <Button
          variant="ghost"
          size="icon-sm"
          aria-haspopup="menu"
          aria-label="Options for this chat"
          onClick={(e) => {
            const box = e.currentTarget.getBoundingClientRect()
            onMenu(box.right - 240, box.bottom + 6, e.currentTarget)
          }}
        >
          <MoreHorizontal />
        </Button>
      )}
    </div>
  )
}
