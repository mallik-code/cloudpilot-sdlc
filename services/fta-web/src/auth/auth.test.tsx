import { describe, expect, it, vi } from 'vitest';

import { loadConfig } from '@/config';

import { createBackend, createDevBackend } from './backend';

const firebase = vi.hoisted(() => ({
  initializeApp: vi.fn(() => ({})),
  getAuth: vi.fn(),
  onAuthStateChanged: vi.fn(),
  sendSignInLinkToEmail: vi.fn(() => Promise.resolve()),
  isSignInWithEmailLink: vi.fn(() => true),
  signInWithEmailLink: vi.fn(() => Promise.resolve()),
  signInWithPopup: vi.fn(() => Promise.resolve()),
  signOut: vi.fn(() => Promise.resolve()),
}));

vi.mock('firebase/app', () => ({ initializeApp: firebase.initializeApp }));
vi.mock('firebase/auth', () => ({
  GoogleAuthProvider: vi.fn(),
  getAuth: firebase.getAuth,
  onAuthStateChanged: firebase.onAuthStateChanged,
  sendSignInLinkToEmail: firebase.sendSignInLinkToEmail,
  isSignInWithEmailLink: firebase.isSignInWithEmailLink,
  signInWithEmailLink: firebase.signInWithEmailLink,
  signInWithPopup: firebase.signInWithPopup,
  signOut: firebase.signOut,
}));

describe('dev backend', () => {
  it('signs in and out and issues dev tokens', async () => {
    const backend = createDevBackend(window.sessionStorage);
    const seen: (string | null)[] = [];
    const unsubscribe = backend.onChange((user) => seen.push(user?.email ?? null));
    expect(await backend.getToken()).toBeNull();
    await backend.signInDev('asha@example.com');
    expect(await backend.getToken()).toBe('dev:asha@example.com');
    await expect(createDevBackend(window.sessionStorage).getToken()).resolves.toBe('dev:asha@example.com');
    await backend.signOut();
    unsubscribe();
    expect(seen).toEqual([null, 'asha@example.com', null]);
    expect(backend.isEmailLink('x')).toBe(false);
    await expect(backend.sendEmailLink('a', 'b')).rejects.toThrow();
    await expect(backend.completeEmailLink('a', 'b')).rejects.toThrow();
    await expect(backend.signInWithGoogle()).rejects.toThrow();
  });
});

describe('Identity Platform backend', () => {
  it('delegates to the Firebase Auth SDK', async () => {
    const user = { email: 'asha@example.com', displayName: 'Asha', getIdToken: () => Promise.resolve('id-token') };
    const auth = { authStateReady: () => Promise.resolve(), currentUser: user };
    firebase.getAuth.mockReturnValue(auth);
    firebase.onAuthStateChanged.mockImplementation((_auth: unknown, callback: (u: unknown) => void) => {
      callback(user);
      return () => undefined;
    });
    const config = loadConfig({ authMode: 'identity_platform', firebaseApiKey: 'k', firebaseAuthDomain: 'd', firebaseProjectId: 'p' });
    const backend = await createBackend(config);
    const listener = vi.fn();
    backend.onChange(listener);
    expect(listener).toHaveBeenCalledWith({ email: 'asha@example.com', displayName: 'Asha' });
    expect(await backend.getToken()).toBe('id-token');
    await backend.sendEmailLink('asha@example.com', 'https://app/login');
    expect(firebase.sendSignInLinkToEmail).toHaveBeenCalledWith(auth, 'asha@example.com', { url: 'https://app/login', handleCodeInApp: true });
    expect(backend.isEmailLink('https://app/login?oobCode=1')).toBe(true);
    await backend.completeEmailLink('asha@example.com', 'https://app/login?oobCode=1');
    await backend.signInWithGoogle();
    await backend.signOut();
    expect(firebase.signOut).toHaveBeenCalled();
    await expect(backend.signInDev('x')).rejects.toThrow();
  });
});
