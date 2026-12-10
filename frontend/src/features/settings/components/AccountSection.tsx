import { useState } from 'react'
import { Info } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { ChangeEmailForm } from '@/features/auth/components/ChangeEmailForm'
import { ChangePasswordForm } from '@/features/auth/components/ChangePasswordForm'
import { DeleteAccountDialog } from '@/features/auth/components/DeleteAccountDialog'
import { cardClass } from '@/lib/styles'
import { cn } from '@/lib/utils'
import { SettingRow } from './SettingRow'

type Editing = 'email' | 'password' | null

// How the Student signs in: their email and password. One of the two can be changed at a time.
export function AccountSection({ email }: { email: string }) {
  const [editing, setEditing] = useState<Editing>(null)
  const [done, setDone] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)

  const finish = (message: string) => {
    setEditing(null)
    setDone(message)
  }
  const start = (what: Editing) => {
    setDone(null)
    setEditing(what)
  }

  return (
    <section className={cn(cardClass, 'mt-4 px-5 pb-1')} aria-labelledby="s-account">
      <h2 id="s-account" className="pt-5 font-semibold">
        Account
      </h2>
      {done && (
        <p role="status" className="mt-3 flex items-start gap-2 rounded-md border bg-muted p-3 text-sm">
          <Info className="mt-0.5 size-4 flex-none" aria-hidden />
          {done}
        </p>
      )}
      <div className="divide-y divide-border">
        <div className="py-4">
          <SettingRow id="r-email" title="Email" description={<span className="break-all">{email}</span>}>
            {editing !== 'email' && (
              <Button variant="outline" onClick={() => start('email')}>
                Change email
              </Button>
            )}
          </SettingRow>
          {editing === 'email' && <ChangeEmailForm onCancel={() => setEditing(null)} onDone={() => finish('Your email was changed. We told your old address.')} />}
        </div>
        <div className="py-4">
          <SettingRow id="r-password" title="Password" description="Needs your current password. Other devices are signed out.">
            {editing !== 'password' && (
              <Button variant="outline" onClick={() => start('password')}>
                Change password
              </Button>
            )}
          </SettingRow>
          {editing === 'password' && <ChangePasswordForm onCancel={() => setEditing(null)} onDone={() => finish('Your password was changed. Other devices were signed out.')} />}
        </div>
        <div className="py-4">
          <SettingRow id="r-delete" title="Delete account" description="Deletes your Study Spaces, Notes, Flashcards and everything else, for good.">
            <Button variant="outline" className="text-destructive hover:text-destructive" onClick={() => setDeleting(true)}>
              Delete account
            </Button>
          </SettingRow>
        </div>
      </div>
      <DeleteAccountDialog open={deleting} onOpenChange={setDeleting} />
    </section>
  )
}
