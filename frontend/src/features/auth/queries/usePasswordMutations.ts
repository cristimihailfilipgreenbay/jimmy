import { useMutation } from '@tanstack/react-query'
import { changePassword, forgotPassword, resetPassword } from './auth'

export const useForgotPassword = () => useMutation({ mutationFn: forgotPassword })

export const useResetPassword = () => useMutation({ mutationFn: resetPassword })

// The server answers with a fresh cookie, so this device stays signed in and other devices do not.
export const useChangePassword = () => useMutation({ mutationFn: changePassword })
