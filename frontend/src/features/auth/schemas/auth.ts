import { z } from 'zod'

// Mirrors the backend's StudentOut. The name stays empty until onboarding.
export const studentSchema = z.object({
  id: z.uuid(),
  display_name: z.string().nullable(),
  email: z.string(),
  // False until the emailed code is entered; the app is closed until then.
  email_verified: z.boolean(),
  // False until onboarding is finished.
  onboarded: z.boolean(),
})
export type Student = z.infer<typeof studentSchema>

const emailSchema = z.string().trim().min(1, 'Enter your email address.').pipe(z.email('That doesn’t look like an email address.'))

// Mirrors the backend's SignUpIn (terms is checked here only).
export const signUpSchema = z.object({
  email: emailSchema,
  password: z.string().min(8, 'Use at least 8 characters.').max(128, 'Use 128 characters or fewer.'),
  terms: z.boolean().refine((agreed) => agreed, 'Please agree to continue.'),
})

export const signInSchema = z.object({
  email: emailSchema,
  password: z.string().min(1, 'Enter your password.'),
  remember: z.boolean(),
})

export const forgotPasswordSchema = z.object({ email: emailSchema })

// Six digits; the server also counts anything else as a wrong guess.
export const verifyEmailSchema = z.object({
  code: z
    .string()
    .trim()
    .regex(/^\d{6}$/, 'Enter the 6 digits from the email.'),
})

const newPasswordSchema = z.string().min(8, 'Use at least 8 characters.').max(128, 'Use 128 characters or fewer.')

// Mirrors the backend's ResetPasswordIn (the email is kept from the first step).
export const resetPasswordSchema = z.object({
  code: z
    .string()
    .trim()
    .regex(/^\d{6}$/, 'Enter the 6 digits from the email.'),
  password: newPasswordSchema,
})

// Mirrors the backend's ChangePasswordIn.
export const changePasswordSchema = z.object({
  current: z.string().min(1, 'Enter your current password.'),
  password: newPasswordSchema,
})

// Mirrors the backend's ChangeEmailIn.
export const changeEmailSchema = z.object({
  email: emailSchema,
  password: z.string().min(1, 'Enter your current password.'),
})
