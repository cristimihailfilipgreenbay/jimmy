import { useEffect, useState, type FormEvent } from 'react'
import { Navigate } from 'react-router'
import { Info, LoaderCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { errorMessage } from '@/lib/http'
import { AuthShell } from './components/AuthShell'
import { ErrorBanner } from './components/ErrorBanner'
import { Field } from './components/Field'
import { firstErrors } from './lib/firstError'
import { signedInHome } from './lib/signedInHome'
import { useMe } from './queries/useMe'
import { useResendCode } from './queries/useResendCode'
import { useSignOut } from './queries/useSignOut'
import { useVerifyEmail } from './queries/useVerifyEmail'
import { verifyEmailSchema } from './schemas/auth'

// How long "Send a new code" stays off after one was sent; the server enforces its own limits.
const RESEND_COOLDOWN_SECONDS = 60

/** The code the app emailed at sign-up. Closed to anyone who is signed in and not yet verified. */
export function VerifyEmailPage() {
  const { data, isPending } = useMe()
  const [code, setCode] = useState('')
  const [error, setError] = useState<string | undefined>()
  const [wait, setWait] = useState(0)
  const verify = useVerifyEmail()
  const resend = useResendCode()
  const signOut = useSignOut()

  useEffect(() => {
    if (wait <= 0) return
    const timer = setTimeout(() => setWait(wait - 1), 1000)
    return () => clearTimeout(timer)
  }, [wait])

  if (isPending) return null
  if (!data) return <Navigate to="/sign-in" replace />
  // Done (or never needed): on to onboarding or the app.
  if (data.email_verified) return <Navigate to={signedInHome(data)} replace />

  function submit(e: FormEvent) {
    e.preventDefault()
    const parsed = verifyEmailSchema.safeParse({ code })
    if (!parsed.success) {
      setError(firstErrors(parsed.error).code)
      return
    }
    setError(undefined)
    verify.mutate(parsed.data)
  }

  function sendNewCode() {
    verify.reset()
    resend.mutate(undefined, {
      onSuccess: () => {
        setCode('')
        setWait(RESEND_COOLDOWN_SECONDS)
      },
    })
  }

  return (
    <AuthShell>
      <div className="mb-6 text-center">
        <h2 className="text-2xl font-semibold tracking-tight">Check your email</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          We sent a 6-digit code to <span className="font-medium text-foreground">{data.email}</span>. It works for 10 minutes.
        </p>
      </div>
      {verify.error && <ErrorBanner>{errorMessage(verify.error, 'Could not check the code.')}</ErrorBanner>}
      {resend.error && <ErrorBanner>{errorMessage(resend.error, 'Could not send a new code.')}</ErrorBanner>}
      <form onSubmit={submit} noValidate className="flex flex-col gap-4">
        <Field id="code" label="Code" error={error}>
          <Input
            className="h-10 text-center text-[15px] tracking-[.5em]"
            id="code"
            inputMode="numeric"
            autoComplete="one-time-code"
            autoFocus
            maxLength={6}
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? 'code-error' : undefined}
          />
        </Field>
        {resend.isSuccess && (
          <p role="status" className="flex items-start gap-2 rounded-md border bg-muted p-3 text-sm">
            <Info className="mt-0.5 size-4 flex-none" aria-hidden />A new code is on its way.
          </p>
        )}
        <Button type="submit" variant="space" size="lg" className="w-full" disabled={verify.isPending} disabledReason="Checking the code…" aria-busy={verify.isPending}>
          {verify.isPending ? (
            <>
              <LoaderCircle className="animate-spin" /> Checking…
            </>
          ) : (
            'Verify email'
          )}
        </Button>
        <Button type="button" variant="ghost" onClick={sendNewCode} disabled={resend.isPending || wait > 0} disabledReason={wait > 0 ? `You can ask again in ${wait} seconds.` : 'Sending…'} className="w-full">
          {wait > 0 ? `Send a new code (${wait}s)` : 'Send a new code'}
        </Button>
      </form>
      <p className="mt-5 text-center text-sm text-muted-foreground">
        Wrong address?{' '}
        <button type="button" onClick={() => signOut.mutate()} className="font-medium text-foreground hover:underline">
          Sign out
        </button>{' '}
        and sign up again.
      </p>
    </AuthShell>
  )
}
