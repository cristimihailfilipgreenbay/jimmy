import { Loader2, ScrollText } from 'lucide-react'
import { Button } from '@/components/ui/button'

// Above the composer when a chat has grown long: Jimmy asks before replacing the older messages
// with a summary. Nothing is summarised unless the Student says yes (or types /compact).
export function CompactNotice({ working, error, onCompact, onDismiss }: { working: boolean; error: string | null; onCompact: () => void; onDismiss: () => void }) {
  return (
    <div className="mb-2 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-lg border border-border bg-muted px-3 py-2 text-sm" role="status">
      <ScrollText className="size-4 flex-none text-muted-foreground" aria-hidden />
      <p className="min-w-0 flex-1">
        This chat is getting long. Summarise the earlier messages so Jimmy can keep going? They stay in the chat; the last few are kept word for word.
        {error && (
          <span className="mt-1 block text-destructive" role="alert">
            {error}
          </span>
        )}
      </p>
      <div className="flex gap-2">
        <Button size="sm" variant="space" disabled={working} onClick={onCompact}>
          {working && <Loader2 className="animate-spin" />} Summarise
        </Button>
        <Button size="sm" variant="ghost" disabled={working} onClick={onDismiss}>
          Not now
        </Button>
      </div>
    </div>
  )
}
