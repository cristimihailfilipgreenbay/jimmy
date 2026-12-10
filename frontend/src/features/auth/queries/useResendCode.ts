import { useMutation } from '@tanstack/react-query'
import { resendCode } from './auth'

export const useResendCode = () => useMutation({ mutationFn: resendCode })
