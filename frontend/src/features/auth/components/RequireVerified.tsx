import { Navigate, Outlet } from 'react-router'
import { useMe } from '../queries/useMe'

/** The app is closed to a Student who has not entered the code emailed at sign-up. */
export function RequireVerified() {
  const { data } = useMe()
  if (!data?.email_verified) return <Navigate to="/verify-email" replace />
  return <Outlet />
}
