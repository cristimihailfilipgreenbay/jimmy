import { useMutation, useQueryClient } from '@tanstack/react-query'
import { verifyEmail } from './auth'
import { replaceSession } from './session'

export function useVerifyEmail() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: verifyEmail,
    onSuccess: (student) => replaceSession(qc, student),
  })
}
