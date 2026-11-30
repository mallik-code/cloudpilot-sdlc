import { initializeApp } from 'firebase/app';
import {
  GoogleAuthProvider,
  getAuth,
  isSignInWithEmailLink,
  onAuthStateChanged,
  sendSignInLinkToEmail,
  signInWithEmailLink,
  signInWithPopup,
  signOut,
} from 'firebase/auth';

import type { AppConfig } from '@/config';

import type { AuthBackend } from './backend';

/**
 * Identity Platform through the Firebase Auth web SDK. The SDK keeps and
 * refreshes the ID token itself; the app never stores tokens by hand.
 */
export function createFirebaseBackend(appConfig: AppConfig): AuthBackend {
  const app = initializeApp({
    apiKey: appConfig.firebaseApiKey,
    authDomain: appConfig.firebaseAuthDomain,
    projectId: appConfig.firebaseProjectId,
  });
  const auth = getAuth(app);
  return {
    onChange(listener) {
      return onAuthStateChanged(auth, (user) => {
        listener(user ? { email: user.email, displayName: user.displayName } : null);
      });
    },
    async getToken() {
      await auth.authStateReady();
      return auth.currentUser ? auth.currentUser.getIdToken() : null;
    },
    sendEmailLink: (email, returnUrl) =>
      sendSignInLinkToEmail(auth, email, { url: returnUrl, handleCodeInApp: true }),
    isEmailLink: (url) => isSignInWithEmailLink(auth, url),
    async completeEmailLink(email, url) {
      await signInWithEmailLink(auth, email, url);
    },
    async signInWithGoogle() {
      await signInWithPopup(auth, new GoogleAuthProvider());
    },
    signInDev: () => Promise.reject(new Error('Dev sign-in is disabled')),
    signOut: () => signOut(auth),
  };
}
