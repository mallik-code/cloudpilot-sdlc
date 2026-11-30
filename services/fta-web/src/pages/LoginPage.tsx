import { Alert, Button, Card, Divider, Stack, Text, TextInput } from '@mantine/core';
import { IconBrandGoogle, IconMail } from '@tabler/icons-react';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Navigate, useSearchParams } from 'react-router-dom';

import { useAuth } from '@/auth/AuthProvider';
import { Disclaimer } from '@/components/common';
import { PageTitle } from '@/components/PageTitle';
import { LoadingState } from '@/components/states';
import { t } from '@/strings/en';

const EMAIL_KEY = 'fta.emailForSignIn'; // the email address only; never a token
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function safeNext(next: string | null): string {
  return next?.startsWith('/') && !next.startsWith('//') ? next : '/products';
}

function storedEmail(): string {
  try {
    return window.localStorage.getItem(EMAIL_KEY) ?? '';
  } catch {
    return '';
  }
}

function rememberEmail(email: string | null): void {
  try {
    if (email) window.localStorage.setItem(EMAIL_KEY, email);
    else window.localStorage.removeItem(EMAIL_KEY);
  } catch {
    /* storage unavailable: the user re-enters the email */
  }
}

export function LoginPage() {
  const { status, mode, backend, googleEnabled, sessionExpired } = useAuth();
  const [params] = useSearchParams();
  const next = safeNext(params.get('next'));
  const [email, setEmail] = useState('');
  const [emailError, setEmailError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);
  const isLinkReturn = backend?.isEmailLink(window.location.href) ?? false;
  const completing = useRef(false);

  // Finishing an email-link sign-in: use the remembered email, or ask for it.
  useEffect(() => {
    if (!backend || !isLinkReturn || completing.current) return;
    const remembered = storedEmail();
    if (!remembered) return;
    completing.current = true;
    backend
      .completeEmailLink(remembered, window.location.href)
      .then(() => {
        rememberEmail(null);
      })
      .catch(() => {
        setFailure('That sign-in link has expired or was already used. Request a new one.');
      });
  }, [backend, isLinkReturn]);

  if (status === 'loading') return <LoadingState label="Checking your sign-in…" />;
  if (status === 'signedIn') return <Navigate to={next} replace />;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const value = email.trim();
    if (!value) {
      setEmailError('Enter your email address');
      return;
    }
    if (!EMAIL_PATTERN.test(value)) {
      setEmailError('Email address must look like name@example.com');
      return;
    }
    setEmailError(null);
    setFailure(null);
    setBusy(true);
    try {
      if (mode === 'dev') {
        await backend?.signInDev(value);
      } else if (isLinkReturn) {
        await backend?.completeEmailLink(value, window.location.href);
      } else {
        await backend?.sendEmailLink(value, `${window.location.origin}/login?next=${encodeURIComponent(next)}`);
        rememberEmail(value);
        setSentTo(value);
      }
    } catch {
      setFailure('We could not sign you in. Check the email address and try again.');
    } finally {
      setBusy(false);
    }
  };

  const google = async () => {
    setFailure(null);
    try {
      await backend?.signInWithGoogle();
    } catch {
      setFailure('Google sign-in did not complete. Try again or use an email link.');
    }
  };

  const buttonLabel = mode === 'dev' ? t.login.devContinue : isLinkReturn ? t.login.finishSignIn : t.login.sendLink;

  return (
    <Stack maw={440} mx="auto" py="xl" px="md" component="main" id="main">
      <PageTitle>{t.login.title}</PageTitle>
      <Text>{t.login.intro}</Text>
      {sessionExpired && (
        <Alert color="yellow" variant="light" role="alert">
          {t.login.expired}
        </Alert>
      )}
      <Card withBorder padding="lg">
        {sentTo ? (
          <Alert color="green" variant="light" icon={<IconMail aria-hidden />} role="status">
            {t.login.linkSent(sentTo)}
          </Alert>
        ) : (
          <form onSubmit={(event) => void submit(event)} noValidate>
            <Stack>
              {mode === 'dev' && (
                <Alert variant="light" color="gray" title={t.login.devTitle} role="note">
                  {t.login.devHint}
                </Alert>
              )}
              <TextInput
                label={isLinkReturn ? t.login.confirmEmail : t.login.emailLabel}
                description={mode === 'dev' ? undefined : t.login.emailHint}
                type="email"
                autoComplete="email"
                spellCheck={false}
                value={email}
                onChange={(event) => {
                  setEmail(event.currentTarget.value);
                }}
                error={emailError}
                required
              />
              {failure && (
                <Alert color="red" variant="light" role="alert">
                  {failure}
                </Alert>
              )}
              <Button type="submit" loading={busy} aria-busy={busy}>
                {busy ? t.login.sending : buttonLabel}
              </Button>
            </Stack>
          </form>
        )}
        {mode === 'identity_platform' && googleEnabled && !sentTo && (
          <>
            <Divider my="md" label="or" labelPosition="center" />
            <Button variant="default" fullWidth leftSection={<IconBrandGoogle size={16} aria-hidden />} onClick={() => void google()}>
              {t.login.google}
            </Button>
          </>
        )}
      </Card>
      <Disclaimer />
    </Stack>
  );
}
