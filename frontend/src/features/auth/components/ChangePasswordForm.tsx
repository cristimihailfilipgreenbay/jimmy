import { useState, type FormEvent } from 'react'
import { LoaderCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { errorMessage } from '@/lib/http'
import { firstErrors } from '../lib/firstError'
import { useChangePassword } from '../queries/usePasswordMutations'
import { changePasswordSchema } from '../schemas/auth'
import { ErrorBanner } from './ErrorBanner'
import { PasswordField } from './PasswordField'
import { PasswordStrength } from './PasswordStrength'

/** Needs the current password. Other devices are signed out; this one stays signed in. */
export function ChangePasswordForm({ onDone, onCancel }: { onDone: () => void; onCancel: () => void }) {
  const [current, setCurrent] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const change = useChangePassword()

  function submit(e: FormEvent) {
    e.preventDefault()
    const parsed = changePasswordSchema.safeParse({ current, password })
    if (!parsed.success) {
      setErrors(firstErrors(parsed.error))
      return
    }
    setErrors({})
    change.mutate({ current_password: parsed.data.current, new_password: parsed.data.password }, { onSuccess: onDone })
  }

  return (
    <form onSubmit={submit} noValidate className="mt-4 flex max-w-sm flex-col gap-4">
      {change.error && <ErrorBanner>{errorMessage(change.error, 'Could not change your password.')}</ErrorBanner>}
      <PasswordField id="current-password" label="Current password" autoComplete="current-password" autoFocus value={current} onChange={(e) => setCurrent(e.target.value)} error={errors.current} />
      <PasswordField
        id="new-password"
        label="New password"
        autoComplete="new-password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        error={errors.password}
        below={errors.password ? null : <PasswordStrength password={password} />}
      />
      <p className="text-sm text-muted-foreground">Every other device where you are signed in will be signed out.</p>
      <div className="flex gap-2">
        <Button type="submit" disabled={change.isPending} disabledReason="Saving…" aria-busy={change.isPending}>
          {change.isPending ? (
            <>
              <LoaderCircle className="animate-spin" /> Saving…
            </>
          ) : (
            'Change password'
          )}
        </Button>
        <Button type="button" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </form>
  )
}
