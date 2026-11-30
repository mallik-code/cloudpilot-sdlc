import { ActionIcon, Alert, Badge, Group, Popover, Text } from '@mantine/core';
import {
  IconAlertTriangle,
  IconCircleCheck,
  IconCircleX,
  IconInfoCircle,
  IconQuestionMark,
} from '@tabler/icons-react';
import type { ReactNode } from 'react';

import type { Verdict } from '@/api/types';
import { GLOSSARY, VERDICT_COLORS, VERDICT_LABELS } from '@/lib/labels';
import { t } from '@/strings/en';

/** The legal disclaimer, shown wherever a result or download appears. */
export function Disclaimer({ compact = false }: { compact?: boolean }) {
  if (compact) {
    return (
      <Text size="xs" c="dimmed">
        {t.disclaimer}
      </Text>
    );
  }
  return (
    <Alert variant="light" color="gray" icon={<IconInfoCircle aria-hidden />} role="note">
      <Text size="sm">{t.disclaimer}</Text>
    </Alert>
  );
}

/** Explains a term on click or keyboard; works on touch, unlike hover-only tooltips. */
export function Term({ term, children }: { term: keyof typeof GLOSSARY; children: ReactNode }) {
  return (
    <Group gap={4} wrap="nowrap" component="span" display="inline-flex">
      <span>{children}</span>
      <Popover width={280} withArrow shadow="md" position="top">
        <Popover.Target>
          <ActionIcon
            variant="subtle"
            size="sm"
            radius="xl"
            aria-label={`What does ${typeof children === 'string' ? children : term} mean?`}
          >
            <IconQuestionMark size={14} aria-hidden />
          </ActionIcon>
        </Popover.Target>
        <Popover.Dropdown>
          <Text size="sm">{GLOSSARY[term]}</Text>
        </Popover.Dropdown>
      </Popover>
    </Group>
  );
}

const VERDICT_ICONS = {
  QUALIFIES: IconCircleCheck,
  DOES_NOT_QUALIFY: IconCircleX,
  INSUFFICIENT_EVIDENCE: IconAlertTriangle,
} as const;

/** Verdict as colour + icon + word: never colour alone. */
export function VerdictBadge({ verdict }: { verdict: Verdict | null | undefined }) {
  if (!verdict) {
    return (
      <Badge variant="outline" color="gray">
        Not checked
      </Badge>
    );
  }
  const Icon = VERDICT_ICONS[verdict];
  return (
    <Badge
      variant="light"
      color={VERDICT_COLORS[verdict]}
      leftSection={<Icon size={14} aria-hidden />}
      styles={{ label: { color: 'var(--mantine-color-text)' } }}
    >
      {VERDICT_LABELS[verdict]}
    </Badge>
  );
}

export function UnverifiedRulesNotice() {
  return (
    <Alert variant="light" color="yellow" icon={<IconAlertTriangle aria-hidden />} role="note">
      <Text size="sm">{t.rulesUnverified}</Text>
    </Alert>
  );
}
