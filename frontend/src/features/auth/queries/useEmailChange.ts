import { useMutation, useQueryClient } from '@tanstack/react-query'
import { changeEmail, confirmEmailChange } from './auth'
import { meKey } from './useMe'

// Also how a new code is asked for: the same call again, under the server's resend limits.
export const useChangeEmail = () => useMutation({ mutationFn: changeEmail })

export function useConfirmEmailChange() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: confirmEmailChange,
    // The account now has the new address; the rest of what is cached is the same Student's.
    onSuccess: (student) => qc.setQueryData(meKey, student),
  })
}
