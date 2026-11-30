import { Alert, Button, Group, Loader, Stack, Text, Title } from '@mantine/core';
import { IconAlertCircle, IconInbox } from '@tabler/icons-react';
import type { ReactNode } from 'react';

import { ApiError, userMessage } from '@/api/errors';
import { shortRef } from '@/lib/format';
import { t } from '@/strings/en';

export function LoadingState({ label }: { label: string }) {
  return (
    <Group gap="sm" py="xl" role="status" aria-live="polite">
      <Loader size="sm" aria-hidden />
      <Text>{label}</Text>
    </Group>
  );
}

interface EmptyProps {
  title: string;
  body: string;
  action?: ReactNode;
}

export function EmptyState({ title, body, action }: EmptyProps) {
  return (
    <Stack align="flex-start" gap="sm" py="lg">
      <IconInbox size={32} aria-hidden />
      <Title order={2} size="h4">
        {title}
      </Title>
      <Text maw={560}>{body}</Text>
      {action}
    </Stack>
  );
}

interface ErrorProps {
  error: unknown;
  onRetry?: () => void;
  title?: string;
}

/** Says what failed and what to do next; shows a quotable reference for support. */
export function ErrorState({ error, onRetry, title }: ErrorProps) {
  const reference = error instanceof ApiError && error.traceId ? shortRef(error.traceId) : null;
  return (
    <Alert
      color="red"
      variant="light"
      icon={<IconAlertCircle aria-hidden />}
      title={title ?? t.errors.pageError}
      role="alert"
    >
      <Stack gap="xs">
        <Text size="sm">{userMessage(error)}</Text>
        {reference && (
          <Text size="xs" ff="monospace">
            {t.errors.reference(reference)}
          </Text>
        )}
        {onRetry && (
          <Group>
            <Button size="xs" variant="default" onClick={onRetry}>
              {t.errors.retry}
            </Button>
          </Group>
        )}
      </Stack>
    </Alert>
  );
}
