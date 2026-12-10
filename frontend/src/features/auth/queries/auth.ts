import { request, requestVoid } from '@/lib/http'
import { studentSchema } from '../schemas/auth'

export const getMe = () => request('/auth/me', studentSchema)

export const signUp = (body: { email: string; password: string }) =>
  request('/auth/sign-up', studentSchema, { method: 'POST', body: JSON.stringify(body) })

export const signIn = (body: { email: string; password: string; remember: boolean }) =>
  request('/auth/sign-in', studentSchema, { method: 'POST', body: JSON.stringify(body) })

export const signOut = () => requestVoid('/auth/sign-out', { method: 'POST' })

export const verifyEmail = (body: { code: string }) =>
  request('/auth/verify-email', studentSchema, { method: 'POST', body: JSON.stringify(body) })

export const resendCode = () => requestVoid('/auth/resend-code', { method: 'POST' })

export const forgotPassword = (body: { email: string }) =>
  requestVoid('/auth/forgot-password', { method: 'POST', body: JSON.stringify(body) })

export const resetPassword = (body: { email: string; code: string; new_password: string }) =>
  requestVoid('/auth/reset-password', { method: 'POST', body: JSON.stringify(body) })

export const changePassword = (body: { current_password: string; new_password: string }) =>
  requestVoid('/auth/change-password', { method: 'POST', body: JSON.stringify(body) })

export const changeEmail = (body: { new_email: string; password: string }) =>
  requestVoid('/auth/change-email', { method: 'POST', body: JSON.stringify(body) })

export const confirmEmailChange = (body: { code: string }) =>
  request('/auth/confirm-email-change', studentSchema, { method: 'POST', body: JSON.stringify(body) })

export const deleteAccount = (body: { password: string }) =>
  requestVoid('/auth/delete-account', { method: 'POST', body: JSON.stringify(body) })
