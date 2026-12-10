import { useMutation, useQueryClient } from '@tanstack/react-query'
import { deleteAccount } from './auth'
import { replaceSession } from './session'

export function useDeleteAccount() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: deleteAccount,
    // The cookie is gone; the Student is signed out and the route guard sends them to sign in.
    onSuccess: () => replaceSession(qc, null),
  })
}
