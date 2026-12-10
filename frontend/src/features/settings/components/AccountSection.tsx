import { useState, type ReactNode } from 'react'
import { CircleCheck, ChevronDown } from 'lucide-react'
import { Collapse } from '@/components/Collapse'
import { Button } from '@/components/ui/button'
import { ChangeEmailForm } from '@/features/auth/components/ChangeEmailForm'
import { ChangePasswordForm } from '@/features/auth/components/ChangePasswordForm'
import { DeleteAccountDialog } from '@/features/auth/components/DeleteAccountDialog'
import { cardClass } from '@/lib/styles'
import { cn } from '@/lib/utils'
import { SettingRow } from './SettingRow'

type Editing = 'email' | 'password' | null

// A button that opens its row's panel; the chevron turns while it is open.
function Toggle({ open, controls, onClick, children }: { open: boolean; controls: string; onClick: () => void; children: ReactNode }) {
  return (
    <Button variant="outline" aria-expanded={open} aria-controls={controls} onClick={onClick}>
      {children}
      <ChevronDown className={cn('transition-transform duration-200', open && 'rotate-180')} aria-hidden />
    </Button>
  )
}

// The form that belongs to a row, on a tinted panel under it.
function Panel({ open, id, children }: { open: boolean; id: string; children: ReactNode }) {
  return (
    <Collapse open={open} id={id}>
      <div className="mt-3 rounded-lg border bg-muted/40 p-4">{children}</div>
    </Collapse>
  )
}

// How the Student signs in: their email and password. One of the two can be changed at a time.
export function AccountSection({ email }: { email: string }) {
  const [editing, setEditing] = useState<Editing>(null)
  // The message stays in place while its box closes.
  const [done, setDone] = useState<{ text: string; open: boolean } | null>(null)
  const [deleting, setDeleting] = useState(false)

  const finish = (message: string) => {
    setEditing(null)
    setDone({ text: message, open: true })
  }
  const toggle = (what: Exclude<Editing, null>) => {
    setDone((d) => d && { ...d, open: false })
    setEditing(editing === what ? null : what)
  }

  return (
    <section className={cn(cardClass, 'mt-4 px-5 pb-1')} aria-labelledby="s-account">
      <h2 id="s-account" className="pt-5 font-semibold">
        Account
      </h2>
      <p className="text-sm text-muted-foreground">How you sign in to Jimmy.</p>
      <Collapse open={done?.open ?? false}>
        <p role="status" className="mt-3 flex items-start gap-2 rounded-md border border-success/30 bg-success-soft p-3 text-sm text-success">
          <CircleCheck className="mt-0.5 size-4 flex-none" aria-hidden />
          {done?.text}
        </p>
      </Collapse>
      <div className="mt-1 divide-y divide-border">
        <div className="py-4">
          <SettingRow id="r-email" title="Email" description={<span className="break-all">{email}</span>}>
            <Toggle open={editing === 'email'} controls="panel-email" onClick={() => toggle('email')}>
              Change email
            </Toggle>
          </SettingRow>
          <Panel open={editing === 'email'} id="panel-email">
            <ChangeEmailForm onCancel={() => setEditing(null)} onDone={() => finish('Your email was changed. We told your old address.')} />
          </Panel>
        </div>
        <div className="py-4">
          <SettingRow id="r-password" title="Password" description="Needs your current password. Other devices are signed out.">
            <Toggle open={editing === 'password'} controls="panel-password" onClick={() => toggle('password')}>
              Change password
            </Toggle>
          </SettingRow>
          <Panel open={editing === 'password'} id="panel-password">
            <ChangePasswordForm onCancel={() => setEditing(null)} onDone={() => finish('Your password was changed. Other devices were signed out.')} />
          </Panel>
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
