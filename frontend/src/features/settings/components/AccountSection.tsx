import { useState } from 'react'
import { Info } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { ChangePasswordForm } from '@/features/auth/components/ChangePasswordForm'
import { cardClass } from '@/lib/styles'
import { cn } from '@/lib/utils'
import { SettingRow } from './SettingRow'

// How the Student signs in: their email and password.
export function AccountSection({ email }: { email: string }) {
  const [changing, setChanging] = useState(false)
  const [changed, setChanged] = useState(false)
  return (
    <section className={cn(cardClass, 'mt-4 px-5 pb-1')} aria-labelledby="s-account">
      <h2 id="s-account" className="pt-5 font-semibold">
        Account
      </h2>
      <div className="divide-y divide-border">
        <SettingRow id="r-email" title="Email" description={<span className="break-all">{email}</span>}>
          <span />
        </SettingRow>
        <div className="py-4">
          <SettingRow id="r-password" title="Password" description="Needs your current password. Other devices are signed out.">
            {!changing && (
              <Button
                variant="outline"
                onClick={() => {
                  setChanged(false)
                  setChanging(true)
                }}
              >
                Change password
              </Button>
            )}
          </SettingRow>
          {changed && (
            <p role="status" className="mt-2 flex items-start gap-2 rounded-md border bg-muted p-3 text-sm">
              <Info className="mt-0.5 size-4 flex-none" aria-hidden />
              Your password was changed. Other devices were signed out.
            </p>
          )}
          {changing && (
            <ChangePasswordForm
              onCancel={() => setChanging(false)}
              onDone={() => {
                setChanging(false)
                setChanged(true)
              }}
            />
          )}
        </div>
      </div>
    </section>
  )
}
