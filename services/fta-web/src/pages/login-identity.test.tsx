import { screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import type { AuthBackend } from '@/auth/backend';
import type * as ConfigModule from '@/config';

vi.mock('@/config', async (importOriginal) => {
  const actual: typeof ConfigModule = await importOriginal();
  return {
    ...actual,
    config: { ...actual.config, authMode: 'identity_platform', googleSignIn: true },
  };
});

const { renderWithBackend } = await import('@/test/renderWithBackend');

function fakeBackend(overrides: Partial<AuthBackend> = {}) {
  const mocks = {
    sendEmailLink: vi.fn<(email: string, url: string) => Promise<void>>(() => Promise.resolve()),
    completeEmailLink: vi.fn<(email: string, url: string) => Promise<void>>(() => Promise.resolve()),
  };
  const backend: AuthBackend = {
    onChange: (listener) => {
      listener(null);
      return () => undefined;
    },
    getToken: () => Promise.resolve(null),
    sendEmailLink: mocks.sendEmailLink,
    isEmailLink: () => false,
    completeEmailLink: mocks.completeEmailLink,
    signInWithGoogle: vi.fn(() => Promise.resolve()),
    signInDev: vi.fn(() => Promise.reject(new Error('disabled'))),
    signOut: vi.fn(() => Promise.resolve()),
    ...overrides,
  };
  return { backend, mocks };
}

describe('Identity Platform sign-in', () => {
  it('validates the email, then sends a sign-in link and says where', async () => {
    const { backend, mocks } = fakeBackend();
    const { user } = renderWithBackend('/login?next=/ask', backend);
    await user.type(await screen.findByLabelText('Email address'), 'not-an-email');
    await user.click(screen.getByRole('button', { name: 'Email me a sign-in link' }));
    expect(await screen.findByText('Email address must look like name@example.com')).toBeInTheDocument();
    await user.clear(screen.getByLabelText('Email address'));
    await user.type(screen.getByLabelText('Email address'), 'asha@example.com');
    await user.click(screen.getByRole('button', { name: 'Email me a sign-in link' }));
    expect(await screen.findByText(/We sent a sign-in link to asha@example.com/)).toBeInTheDocument();
    expect(mocks.sendEmailLink).toHaveBeenCalledWith('asha@example.com', expect.stringContaining('/login?next=%2Fask'));
    expect(window.localStorage.getItem('fta.emailForSignIn')).toBe('asha@example.com');
  });

  it('finishes an email-link sign-in, asking for the email when it is not remembered', async () => {
    window.localStorage.removeItem('fta.emailForSignIn');
    const { backend, mocks } = fakeBackend({ isEmailLink: () => true });
    const { user } = renderWithBackend('/login', backend);
    await user.type(await screen.findByLabelText(/Enter the email address you used/), 'asha@example.com');
    await user.click(screen.getByRole('button', { name: 'Finish signing in' }));
    await waitFor(() => {
      expect(mocks.completeEmailLink).toHaveBeenCalledWith('asha@example.com', expect.any(String));
    });
  });

  it('completes automatically with a remembered email and reports expired links', async () => {
    window.localStorage.setItem('fta.emailForSignIn', 'asha@example.com');
    const { backend } = fakeBackend({ isEmailLink: () => true, completeEmailLink: () => Promise.reject(new Error('expired')) });
    renderWithBackend('/login', backend);
    expect(await screen.findByText(/has expired or was already used/)).toBeInTheDocument();
  });

  it('offers Google sign-in and explains a failure', async () => {
    const { backend } = fakeBackend({ signInWithGoogle: () => Promise.reject(new Error('popup closed')) });
    const { user } = renderWithBackend('/login', backend);
    await user.click(await screen.findByRole('button', { name: 'Continue with Google' }));
    expect(await screen.findByText(/Google sign-in did not complete/)).toBeInTheDocument();
  });
});
