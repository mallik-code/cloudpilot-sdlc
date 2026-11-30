import { Alert, Group, Stack, Text, Title } from '@mantine/core';
import { IconAlertTriangle, IconCircleCheck, IconCircleX } from '@tabler/icons-react';

import type { Assessment } from '@/api/types';
import { formatHs } from '@/lib/format';
import { VERDICT_COLORS, VERDICT_HEADLINES, VERDICT_LABELS } from '@/lib/labels';

const ICONS = {
  QUALIFIES: IconCircleCheck,
  DOES_NOT_QUALIFY: IconCircleX,
  INSUFFICIENT_EVIDENCE: IconAlertTriangle,
} as const;

/** The result headline: icon + word + colour, plus product and rule at a glance. */
export function VerdictBanner({ assessment }: { assessment: Assessment }) {
  const verdict = assessment.verdict;
  const Icon = ICONS[verdict];
  return (
    <Alert
      variant="light"
      color={VERDICT_COLORS[verdict]}
      icon={<Icon size={28} aria-hidden />}
      role="region"
      aria-labelledby="verdict-heading"
      styles={{ message: { color: 'var(--mantine-color-text)' } }}
    >
      <Stack gap={4}>
        <Group gap="xs" wrap="wrap">
          <Title order={2} size="h3" id="verdict-heading">
            {VERDICT_LABELS[verdict].toUpperCase()} (indicative)
          </Title>
        </Group>
        <Text fw={500}>{VERDICT_HEADLINES[verdict]}</Text>
        <Text size="sm">
          {assessment.product.name} · HS {formatHs(assessment.product.hs6)} · Rule {assessment.rule.criteria_label}
        </Text>
        <Text size="sm">{assessment.explanation}</Text>
      </Stack>
    </Alert>
  );
}
