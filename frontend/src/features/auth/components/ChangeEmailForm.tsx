import { useState, type FormEvent } from 'react'
import { LoaderCircle, Mail } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/lib/http'
import { firstErrors } from '../lib/firstError'
import { useChangeEmail, useConfirmEmailChange } from '../queries/useEmailChange'
import { changeEmailSchema, verifyEmailSchema } from '../schemas/auth'
import { ErrorBanner } from './ErrorBanner'
import { Field } from './Field'
import { PasswordField } from './PasswordField'

/**
 * Two steps: the new address and the current password send a code to the new address;
 * the account keeps its old address until that code is entered.
 */
export function ChangeEmailForm({ onDone, onCancel }: { onDone: () => void; onCancel: () => void }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [sentTo, setSentTo] = useState<string | null>(null)
  const [code, setCode] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const ask = useChangeEmail()
  const confirm = useConfirmEmailChange()

  function sendCode(e: FormEvent) {
    e.preventDefault()
    const parsed = changeEmailSchema.safeParse({ email, password })
    if (!parsed.success) {
      setErrors(firstErrors(parsed.error))
      return
    }
    setErrors({})
    ask.mutate({ new_email: parsed.data.email, password: parsed.data.password }, { onSuccess: () => setSentTo(parsed.data.email) })
  }

  function submitCode(e: FormEvent) {
    e.preventDefault()
    const parsed = verifyEmailSchema.safeParse({ code })
    if (!parsed.success) {
      setErrors(firstErrors(parsed.error))
      return
    }
    setErrors({})
    confirm.mutate(parsed.data, { onSuccess: onDone })
  }

  if (sentTo === null) {
    return (
      <form onSubmit={sendCode} noValidate className="fade-in grid gap-4 sm:grid-cols-2">
        {ask.error && (
          <div className="sm:col-span-2">
            <ErrorBanner>{errorMessage(ask.error, 'Could not send the code.')}</ErrorBanner>
          </div>
        )}
        <Field id="new-email" label="New email" error={errors.email}>
          <Input
            className="h-10 text-[15px]"
            id="new-email"
            type="email"
            autoComplete="email"
            autoFocus
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            aria-invalid={errors.email ? true : undefined}
            aria-describedby={errors.email ? 'new-email-error' : undefined}
          />
        </Field>
        <PasswordField id="email-password" label="Current password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} error={errors.password} />
        <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4 sm:col-span-2">
          <p className="text-sm text-muted-foreground">We send a code to the new address. You keep signing in with your current one until you enter it.</p>
          <div className="flex gap-2">
            <Button type="button" variant="ghost" onClick={onCancel}>
              Cancel
            </Button>
            <Button type="submit" disabled={ask.isPending || !email.trim() || !password} disabledReason={ask.isPending ? 'Sending…' : 'Enter the new email and your current password.'} aria-busy={ask.isPending}>
              {ask.isPending ? (
                <>
                  <LoaderCircle className="animate-spin" /> Sending…
                </>
              ) : (
                'Send code'
              )}
            </Button>
          </div>
        </div>
      </form>
    )
  }

  return (
    <form onSubmit={submitCode} noValidate className="fade-in grid gap-4">
      {confirm.error && <ErrorBanner>{errorMessage(confirm.error, 'Could not check the code.')}</ErrorBanner>}
      {ask.error && <ErrorBanner>{errorMessage(ask.error, 'Could not send a new code.')}</ErrorBanner>}
      <div className="flex items-start gap-3">
        <span className="grid size-9 flex-none place-items-center rounded-md bg-card text-muted-foreground ring-1 ring-border" aria-hidden>
          <Mail className="size-4" />
        </span>
        <p className="text-sm text-muted-foreground">
          We sent a 6-digit code to <span className="font-medium text-foreground">{sentTo}</span>. It works for 10 minutes.
        </p>
      </div>
      <div className="max-w-52">
        <Field id="email-code" label="Code" error={errors.code}>
          <Input
            className="h-10 text-center text-[15px] tracking-[.5em]"
            id="email-code"
            inputMode="numeric"
            autoComplete="one-time-code"
            autoFocus
            maxLength={6}
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
            aria-invalid={errors.code ? true : undefined}
            aria-describedby={errors.code ? 'email-code-error' : undefined}
          />
        </Field>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4">
        <Button type="button" variant="ghost" onClick={() => ask.mutate({ new_email: sentTo, password })} disabled={ask.isPending} disabledReason="Sending…">
          Send a new code
        </Button>
        <div className="flex gap-2">
          <Button type="button" variant="ghost" onClick={onCancel}>
            Cancel
          </Button>
          <Button type="submit" disabled={confirm.isPending || !code} disabledReason={confirm.isPending ? 'Checking…' : 'Enter the 6-digit code.'} aria-busy={confirm.isPending}>
            {confirm.isPending ? (
              <>
                <LoaderCircle className="animate-spin" /> Checking…
              </>
            ) : (
              'Confirm new email'
            )}
          </Button>
        </div>
      </div>
    </form>
  )
}
