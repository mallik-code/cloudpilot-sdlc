import { Navigate, Outlet, useLocation } from 'react-router-dom';

import { LoadingState } from '@/components/states';

import { useAuth } from './AuthProvider';

/** Sends signed-out visitors to /login and brings them back afterwards. */
export function ProtectedRoute() {
  const { status } = useAuth();
  const location = useLocation();
  if (status === 'loading') return <LoadingState label="Checking your sign-in…" />;
  if (status === 'signedOut') {
    const next = encodeURIComponent(`${location.pathname}${location.search}`);
    return <Navigate to={`/login?next=${next}`} replace />;
  }
  return <Outlet />;
}
