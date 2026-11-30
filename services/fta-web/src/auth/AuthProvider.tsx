import { useQueryClient } from '@tanstack/react-query';
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import { setTokenSource, setUnauthorizedHandler } from '@/api/client';
import { config as appConfig, type AuthMode } from '@/config';

import { createBackend, type AuthBackend, type AuthUser } from './backend';

type Status = 'loading' | 'signedOut' | 'signedIn';

export interface AuthContextValue {
  status: Status;
  user: AuthUser | null;
  mode: AuthMode;
  googleEnabled: boolean;
  sessionExpired: boolean;
  backend: AuthBackend | null;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

interface Props {
  children: ReactNode;
  /** Tests inject a backend; the app builds one from runtime config. */
  backend?: AuthBackend;
}

export function AuthProvider({ children, backend: injected }: Props) {
  const queryClient = useQueryClient();
  const [backend, setBackend] = useState<AuthBackend | null>(injected ?? null);
  const [status, setStatus] = useState<Status>('loading');
  const [user, setUser] = useState<AuthUser | null>(null);
  const [sessionExpired, setSessionExpired] = useState(false);

  useEffect(() => {
    if (injected) return;
    let cancelled = false;
    createBackend(appConfig)
      .then((created) => {
        if (!cancelled) setBackend(created);
      })
      .catch((error: unknown) => {
        console.error('Sign-in setup failed', error);
        if (!cancelled) setStatus('signedOut');
      });
    return () => {
      cancelled = true;
    };
  }, [injected]);

  useEffect(() => {
    if (!backend) return;
    setTokenSource(() => backend.getToken());
    const unsubscribe = backend.onChange((next) => {
      setUser(next);
      setStatus(next ? 'signedIn' : 'signedOut');
      if (next) setSessionExpired(false);
    });
    setUnauthorizedHandler(() => {
      setSessionExpired(true);
      queryClient.clear();
      void backend.signOut();
    });
    return unsubscribe;
  }, [backend, queryClient]);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      mode: appConfig.authMode,
      googleEnabled: appConfig.googleSignIn,
      sessionExpired,
      backend,
      signOut: async () => {
        queryClient.clear();
        await backend?.signOut();
      },
    }),
    [status, user, sessionExpired, backend, queryClient],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used inside AuthProvider');
  return value;
}
