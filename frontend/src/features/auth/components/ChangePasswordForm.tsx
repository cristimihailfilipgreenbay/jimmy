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
    <form onSubmit={submit} noValidate className="grid gap-4 sm:grid-cols-2">
      {change.error && (
        <div className="sm:col-span-2">
          <ErrorBanner>{errorMessage(change.error, 'Could not change your password.')}</ErrorBanner>
        </div>
      )}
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
      <div className="flex flex-wrap items-center justify-between gap-3 border-t pt-4 sm:col-span-2">
        <p className="text-sm text-muted-foreground">Every other device where you are signed in will be signed out.</p>
        <div className="flex gap-2">
          <Button type="button" variant="ghost" onClick={onCancel}>
            Cancel
          </Button>
          <Button type="submit" disabled={change.isPending || !current || !password} disabledReason={change.isPending ? 'Saving…' : 'Enter your current and new password.'} aria-busy={change.isPending}>
            {change.isPending ? (
              <>
                <LoaderCircle className="animate-spin" /> Saving…
              </>
            ) : (
              'Change password'
            )}
          </Button>
        </div>
      </div>
    </form>
  )
}
