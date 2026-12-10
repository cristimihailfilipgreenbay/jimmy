import { useState, type FormEvent } from 'react'
import { LoaderCircle } from 'lucide-react'
import { AlertDialog, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import { errorMessage } from '@/lib/http'
import { useDeleteAccount } from '../queries/useDeleteAccount'
import { ErrorBanner } from './ErrorBanner'
import { PasswordField } from './PasswordField'

/** Asks for the current password before deleting the account and everything in it. */
export function DeleteAccountDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | undefined>()
  const remove = useDeleteAccount()

  function submit(e: FormEvent) {
    e.preventDefault()
    if (!password) {
      setError('Enter your current password.')
      return
    }
    setError(undefined)
    remove.mutate({ password })
  }

  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        if (!next) {
          setPassword('')
          setError(undefined)
          remove.reset()
        }
        onOpenChange(next)
      }}
    >
      <AlertDialogContent>
        <form onSubmit={submit} noValidate className="grid gap-4">
          <AlertDialogHeader>
            <AlertDialogTitle>Delete your account?</AlertDialogTitle>
            <AlertDialogDescription>
              This deletes every Study Space, Note, Flashcard, conversation, setting and fact Jimmy remembers about you, and your account itself. It cannot be undone.
            </AlertDialogDescription>
          </AlertDialogHeader>
          {remove.error && <ErrorBanner>{errorMessage(remove.error, 'Could not delete your account.')}</ErrorBanner>}
          <PasswordField id="delete-password" label="Current password" autoComplete="current-password" autoFocus value={password} onChange={(e) => setPassword(e.target.value)} error={error} />
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <Button type="submit" variant="destructive" disabled={remove.isPending || !password} disabledReason={remove.isPending ? 'Deleting…' : 'Enter your current password.'} aria-busy={remove.isPending}>
              {remove.isPending ? (
                <>
                  <LoaderCircle className="animate-spin" /> Deleting…
                </>
              ) : (
                'Delete account'
              )}
            </Button>
          </AlertDialogFooter>
        </form>
      </AlertDialogContent>
    </AlertDialog>
  )
}
