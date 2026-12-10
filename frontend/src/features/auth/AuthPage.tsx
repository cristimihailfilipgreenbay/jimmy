import { useState } from 'react'
import { Link, Navigate, useLocation } from 'react-router'
import { AuthShell } from './components/AuthShell'
import { AuthTabs, type AuthMode } from './components/AuthTabs'
import { ForgotPasswordForm } from './components/ForgotPasswordForm'
import { SignInForm } from './components/SignInForm'
import { SignUpForm } from './components/SignUpForm'
import { signedInHome } from './lib/signedInHome'
import { useMe } from './queries/useMe'

// Sign in and Sign up on one screen, in the design's "Peek" layout.
export function AuthPage() {
  const mode: AuthMode = useLocation().pathname === '/sign-up' ? 'sign-up' : 'sign-in'
  const { data, isPending } = useMe()
  const [forgot, setForgot] = useState(false)
  if (isPending) return null
  if (data) return <Navigate to={signedInHome(data)} replace />

  const up = mode === 'sign-up'
  return (
    <AuthShell>
      {forgot ? (
        <ForgotPasswordForm onBack={() => setForgot(false)} />
      ) : (
        <>
          <div className="mb-6 text-center">
            <h2 className="text-2xl font-semibold tracking-tight">{up ? 'Create your account' : 'Welcome back'}</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              {up ? 'Email and password now, the rest together after.' : 'Sign in to pick up where you left off.'}
            </p>
          </div>
          <AuthTabs mode={mode} />
          <div key={mode} className="animate-in fade-in slide-in-from-bottom-1 duration-200 motion-reduce:animate-none">
            {up ? <SignUpForm /> : <SignInForm onForgot={() => setForgot(true)} />}
          </div>
          <p className="mt-5 text-center text-sm text-muted-foreground">
            {up ? (
              <>
                Already have an account?{' '}
                <Link to="/sign-in" className="font-medium text-foreground hover:underline">
                  Sign in
                </Link>
              </>
            ) : (
              <>
                New to Jimmy?{' '}
                <Link to="/sign-up" className="font-medium text-foreground hover:underline">
                  Create an account
                </Link>
              </>
            )}
          </p>
        </>
      )}
    </AuthShell>
  )
}
