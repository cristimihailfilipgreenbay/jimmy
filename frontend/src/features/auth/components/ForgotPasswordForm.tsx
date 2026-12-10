import { useState, type FormEvent } from 'react'
import { ArrowLeft, LoaderCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/lib/http'
import { firstErrors } from '../lib/firstError'
import { useForgotPassword, useResetPassword } from '../queries/usePasswordMutations'
import { forgotPasswordSchema, resetPasswordSchema } from '../schemas/auth'
import { ErrorBanner } from './ErrorBanner'
import { Field } from './Field'
import { PasswordField } from './PasswordField'
import { PasswordStrength } from './PasswordStrength'

/** Two steps: the email gets a code, then the code and a new password. */
export function ForgotPasswordForm({ onBack, onDone }: { onBack: () => void; onDone: () => void }) {
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [code, setCode] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const forgot = useForgotPassword()
  const reset = useResetPassword()

  function sendCode(e: FormEvent) {
    e.preventDefault()
    const parsed = forgotPasswordSchema.safeParse({ email })
    if (!parsed.success) {
      setErrors(firstErrors(parsed.error))
      return
    }
    setErrors({})
    forgot.mutate({ email: parsed.data.email }, { onSuccess: () => setSent(true) })
  }

  function submitReset(e: FormEvent) {
    e.preventDefault()
    const parsed = resetPasswordSchema.safeParse({ code, password })
    if (!parsed.success) {
      setErrors(firstErrors(parsed.error))
      return
    }
    setErrors({})
    reset.mutate({ email: email.trim(), code: parsed.data.code, new_password: parsed.data.password }, { onSuccess: onDone })
  }

  if (!sent) {
    return (
      <form onSubmit={sendCode} noValidate className="flex flex-col gap-4">
        <div>
          <h2 className="text-lg font-semibold">Reset your password</h2>
          <p className="mt-1 text-sm text-muted-foreground">Enter the email you signed up with and we’ll send you a code.</p>
        </div>
        {forgot.error && <ErrorBanner>{errorMessage(forgot.error, 'Could not send the code.')}</ErrorBanner>}
        <Field id="email" label="Email" error={errors.email}>
          <Input
            className="h-10 text-[15px]"
            id="email"
            type="email"
            autoComplete="email"
            autoFocus
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            aria-invalid={errors.email ? true : undefined}
            aria-describedby={errors.email ? 'email-error' : undefined}
          />
        </Field>
        <Button type="submit" variant="space" size="lg" className="w-full" disabled={forgot.isPending} disabledReason="Sending…" aria-busy={forgot.isPending}>
          {forgot.isPending ? (
            <>
              <LoaderCircle className="animate-spin" /> Sending…
            </>
          ) : (
            'Send code'
          )}
        </Button>
        <Button type="button" variant="ghost" onClick={onBack} className="w-full">
          <ArrowLeft /> Back to sign in
        </Button>
      </form>
    )
  }

  return (
    <form onSubmit={submitReset} noValidate className="flex flex-col gap-4">
      <div>
        <h2 className="text-lg font-semibold">Check your email</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          If <span className="font-medium text-foreground">{email.trim()}</span> has an account, we sent it a 6-digit code. It works for 10 minutes.
        </p>
      </div>
      {reset.error && <ErrorBanner>{errorMessage(reset.error, 'Could not reset your password.')}</ErrorBanner>}
      <Field id="code" label="Code" error={errors.code}>
        <Input
          className="h-10 text-center text-[15px] tracking-[.5em]"
          id="code"
          inputMode="numeric"
          autoComplete="one-time-code"
          autoFocus
          maxLength={6}
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
          aria-invalid={errors.code ? true : undefined}
          aria-describedby={errors.code ? 'code-error' : undefined}
        />
      </Field>
      <PasswordField
        id="new-password"
        label="New password"
        autoComplete="new-password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        error={errors.password}
        below={errors.password ? null : <PasswordStrength password={password} />}
      />
      <Button type="submit" variant="space" size="lg" className="w-full" disabled={reset.isPending} disabledReason="Saving…" aria-busy={reset.isPending}>
        {reset.isPending ? (
          <>
            <LoaderCircle className="animate-spin" /> Saving…
          </>
        ) : (
          'Set new password'
        )}
      </Button>
      <Button type="button" variant="ghost" onClick={() => forgot.mutate({ email: email.trim() })} disabled={forgot.isPending} disabledReason="Sending…" className="w-full">
        Send a new code
      </Button>
      <Button type="button" variant="ghost" onClick={onBack} className="w-full">
        <ArrowLeft /> Back to sign in
      </Button>
    </form>
  )
}
