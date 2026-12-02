import { useState } from 'react'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import { cardClass } from '@/lib/styles'
import { cn } from '@/lib/utils'
import { useUsage } from '../queries/useDeveloper'
import { formatCost } from '../lib/cost'
import type { DeveloperSettings, Usage } from '../schemas/developer'

const PURPOSES: Record<string, string> = {
  tutor: 'Tutor',
  guard: 'Input guard',
  scan: 'Injection scan',
  conflict: 'Conflict check',
  promotion: 'Promotion',
  question: 'Question writer',
  grader: 'Grader',
  topics: 'Topics',
  flashcards: 'Flashcards',
  summary: 'Summary',
  embedding: 'Embedding',
}

const time = (iso: string) => new Date(iso).toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit' })

// Every Model call from the ledger, with the Daily limit and the switch for showing usage under each answer.
export function UsageTable({
  studentId,
  settings,
  onShowUsage,
  onDailyLimit,
}: {
  studentId: string
  settings: DeveloperSettings | undefined
  onShowUsage: (show: boolean) => void
  onDailyLimit: (usd: number) => void
}) {
  const { data: usage } = useUsage(studentId)
  const items = usage?.items ?? []
  const [limit, setLimit] = useState<string | null>(null)
  const max = settings?.max_daily_limit_usd ?? 0
  const parsed = limit === null ? null : Number(limit)
  const invalid = parsed !== null && (!Number.isFinite(parsed) || parsed <= 0 || (max > 0 && parsed > max))
  const saveLimit = () => {
    if (parsed === null || invalid) return
    if (parsed !== settings?.daily_limit_usd) onDailyLimit(parsed)
    setLimit(null)
  }
  const dailyLimit = usage?.daily_limit_usd ?? 0
  const reached = dailyLimit > 0 && (usage?.today_usd ?? 0) >= dailyLimit
  return (
    <section className={cn(cardClass, 'mt-4')} aria-labelledby="d-usage">
      <div className="flex flex-wrap items-center justify-between gap-3 p-5 pb-3">
        <div>
          <h2 id="d-usage" className="font-semibold">
            Model calls
          </h2>
          <p className="text-sm text-muted-foreground">
            Last {items.length} of {usage?.calls ?? 0} calls · total {formatCost(usage?.total_usd ?? 0)}
          </p>
        </div>
        <label className="flex items-center gap-2 text-sm">
          Show under each answer
          <Switch checked={settings?.show_usage ?? true} disabled={!settings} onCheckedChange={onShowUsage} aria-label="Show usage under each answer" />
        </label>
      </div>
      <div className="flex flex-wrap items-end gap-x-6 gap-y-2 border-t border-border px-5 py-3">
        <div>
          <label htmlFor="d-limit" className="mb-1.5 block text-sm font-medium">
            Daily limit (USD)
          </label>
          <Input
            id="d-limit"
            type="number"
            min={0.01}
            step={0.01}
            max={max > 0 ? max : undefined}
            className="w-32 font-mono"
            value={limit ?? (settings && settings.daily_limit_usd > 0 ? settings.daily_limit_usd : '')}
            placeholder={settings && settings.daily_limit_usd === 0 ? 'none' : undefined}
            disabled={!settings}
            aria-invalid={invalid}
            onChange={(e) => setLimit(e.target.value)}
            onBlur={saveLimit}
            onKeyDown={(e) => e.key === 'Enter' && saveLimit()}
          />
        </div>
        <p className={cn('text-sm', reached ? 'text-destructive' : 'text-muted-foreground')} role={reached ? 'alert' : undefined}>
          {reached ? 'Daily limit reached. ' : ''}
          Today {formatCost(usage?.today_usd ?? 0)}
          {dailyLimit > 0 ? ` of ${formatCost(dailyLimit)}` : ' (no limit)'} · resets at midnight UTC
        </p>
        {invalid && (
          <p role="alert" className="text-xs text-destructive">
            {max > 0 ? `Use an amount above 0 and up to $${max.toFixed(2)}: you can lower the limit, not raise it.` : 'Use an amount above 0.'}
          </p>
        )}
      </div>
      {usage?.context && <ContextMeter context={usage.context} />}
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <caption className="sr-only">Model calls</caption>
          <thead className="border-y border-border bg-muted/50 text-left text-xs text-muted-foreground">
            <tr>
              <th className="px-5 py-2 font-medium">Time</th>
              <th className="px-3 py-2 font-medium">Purpose</th>
              <th className="px-3 py-2 font-medium">Model</th>
              <th className="px-3 py-2 text-right font-medium">In</th>
              <th className="px-3 py-2 text-right font-medium">Out</th>
              <th className="px-3 py-2 text-right font-medium">Latency</th>
              <th className="px-3 py-2 font-medium">Status</th>
              <th className="px-5 py-2 text-right font-medium">Cost</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {items.map((u) => (
              <tr key={u.id}>
                <td className="whitespace-nowrap px-5 py-2.5 text-xs text-muted-foreground">{time(u.created_at)}</td>
                <td className="px-3 py-2.5">{PURPOSES[u.purpose] ?? u.purpose}</td>
                <td className="px-3 py-2.5 font-mono text-xs">{u.model || '—'}</td>
                <td className="px-3 py-2.5 text-right font-mono tabular-nums">{u.tokens_in.toLocaleString()}</td>
                <td className="px-3 py-2.5 text-right font-mono tabular-nums">{u.tokens_out.toLocaleString()}</td>
                <td className="px-3 py-2.5 text-right font-mono tabular-nums">{(u.latency_ms / 1000).toFixed(1)} s</td>
                <td className={cn('px-3 py-2.5 text-xs', u.status === 'failed' && 'text-destructive')}>{u.status}</td>
                <td className="px-5 py-2.5 text-right font-mono tabular-nums" title={u.cost_estimated ? 'Estimated from the list price: OpenRouter sent no cost' : undefined}>
                  {u.cost_estimated && '≈ '}
                  {formatCost(u.cost_usd)}
                </td>
              </tr>
            ))}
            {usage && items.length === 0 && (
              <tr>
                <td colSpan={8} className="px-5 py-6 text-center text-muted-foreground">
                  No Model calls yet. Ask Jimmy something and each call shows here.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <p className="px-5 py-3 text-xs text-muted-foreground">Costs are OpenRouter’s own figures. A call marked ≈ is tokens times the model’s list price. Failed calls are listed too.</p>
    </section>
  )
}

// The latest chat against the model's context window. Past the mark, the older messages are summarised.
function ContextMeter({ context }: { context: NonNullable<Usage['context']> }) {
  const share = Math.min(100, (context.used_tokens / context.window_tokens) * 100)
  const mark = (context.threshold_tokens / context.window_tokens) * 100
  return (
    <div className="border-t border-border px-5 py-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
        <span className="font-medium">Context window</span>
        <span className="text-muted-foreground">
          ≈ {context.used_tokens.toLocaleString()} of {context.window_tokens.toLocaleString()} tokens in the latest chat ({context.model})
          {context.summarised && ' · earlier messages summarised'}
        </span>
      </div>
      <div
        className="relative mt-2 h-2 rounded-full bg-muted"
        role="meter"
        aria-label="Context window used by the latest chat"
        aria-valuemin={0}
        aria-valuemax={context.window_tokens}
        aria-valuenow={context.used_tokens}
      >
        <div className={cn('h-2 rounded-full', share >= mark ? 'bg-destructive' : 'bg-space')} style={{ width: `${share}%` }} />
        <span className="absolute -top-1 h-4 w-px bg-foreground/60" style={{ left: `${mark}%` }} title="Older messages are summarised past this mark" />
      </div>
    </div>
  )
}
