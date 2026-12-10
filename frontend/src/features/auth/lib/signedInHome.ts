import type { Student } from '../schemas/auth'

/** Where a signed-in Student belongs: the code screen, onboarding, or the app. */
export function signedInHome(student: Student): string {
  if (!student.email_verified) return '/verify-email'
  return student.onboarded ? '/' : '/welcome'
}
