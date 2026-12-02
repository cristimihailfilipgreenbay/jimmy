# Email codes for sign-up, reset and email change; token version for sign-out

The spec excluded password reset because the app sent no email. The app will be public, so it needs verified email addresses, a way back into an account and a way to change email and password. This reverses that line in `docs/spec.md`.

Decision, all in `backend/app/auth/` (sign-up and sign-in stay there too):

- A `verification_codes` table holds a hashed 6-digit code per Student and purpose (signup, reset, change_email), with an expiry (10 minutes), an attempt count (5) and, for change_email, the new address. Resend is limited to once a minute and 5 an hour. One mechanism serves all flows.
- An unverified Student cannot use the app, in the same way the app is closed until `onboarded` is true. `students.email_verified_at` is set when the code is entered; Students who existed before are marked verified by the migration.
- Forgot password sends a code and returns the same reply whether or not the email has an account. Change password asks for the current password. Change email asks for the current password and sends a code to the new address; the old address stays valid until it is confirmed. The old address gets a notice.
- The JWT is stateless, so signing out other sessions needs a `students.token_version` that is part of the token. A reset or a password change increases it and `current_student` rejects older tokens.
- The sender is a small interface: SMTP (Mailpit locally, a real provider in production, chosen by `SMTP_*` in `.env`) and a fake for unit tests. The provider and domain are decided with the deployment, not here.

Considered: links instead of codes (need a public URL in the email, which a local clone does not have); server-side session rows (a bigger change than one integer); an `app/email` feature (the flows belong to auth).

Consequences: the code rules (expiry, attempts, resend limit) are a new test seam. A forgotten-password code sent to a mistyped address reveals nothing, but also helps nobody. The email provider is not chosen yet; until then only Mailpit works.
