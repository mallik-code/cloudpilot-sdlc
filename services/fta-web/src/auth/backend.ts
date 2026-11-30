import type { AppConfig } from '@/config';

export interface AuthUser {
  email: string | null;
  displayName: string | null;
}

/** What the app needs from a sign-in provider. */
export interface AuthBackend {
  /** Subscribe to sign-in state; returns an unsubscribe function. */
  onChange(listener: (user: AuthUser | null) => void): () => void;
  getToken(): Promise<string | null>;
  sendEmailLink(email: string, returnUrl: string): Promise<void>;
  isEmailLink(url: string): boolean;
  completeEmailLink(email: string, url: string): Promise<void>;
  signInWithGoogle(): Promise<void>;
  signInDev(email: string): Promise<void>;
  signOut(): Promise<void>;
}

const DEV_SESSION_KEY = 'fta.devUser';

/** Local-only backend: the API accepts `Bearer dev:<email>` in dev mode. */
export function createDevBackend(storage: Storage | null = safeSessionStorage()): AuthBackend {
  let email: string | null = storage?.getItem(DEV_SESSION_KEY) ?? null;
  const listeners = new Set<(user: AuthUser | null) => void>();
  const notify = () => {
    const user = email ? { email, displayName: null } : null;
    listeners.forEach((listener) => {
      listener(user);
    });
  };
  return {
    onChange(listener) {
      listeners.add(listener);
      listener(email ? { email, displayName: null } : null);
      return () => listeners.delete(listener);
    },
    getToken: () => Promise.resolve(email ? `dev:${email}` : null),
    sendEmailLink: () => Promise.reject(new Error('Email links need Identity Platform')),
    isEmailLink: () => false,
    completeEmailLink: () => Promise.reject(new Error('Email links need Identity Platform')),
    signInWithGoogle: () => Promise.reject(new Error('Google sign-in needs Identity Platform')),
    signInDev(next) {
      email = next;
      storage?.setItem(DEV_SESSION_KEY, next);
      notify();
      return Promise.resolve();
    },
    signOut() {
      email = null;
      storage?.removeItem(DEV_SESSION_KEY);
      notify();
      return Promise.resolve();
    },
  };
}

function safeSessionStorage(): Storage | null {
  try {
    return window.sessionStorage;
  } catch {
    return null;
  }
}

/** Identity Platform backend, loaded on demand so the SDK stays out of the main bundle. */
export async function createBackend(appConfig: AppConfig): Promise<AuthBackend> {
  if (appConfig.authMode === 'dev') return createDevBackend();
  const { createFirebaseBackend } = await import('./firebaseBackend');
  return createFirebaseBackend(appConfig);
}
