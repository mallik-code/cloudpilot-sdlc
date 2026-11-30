import { Badge, Button, Card, Group, Progress, Stack, Text } from '@mantine/core';
import { IconSparkles } from '@tabler/icons-react';

import type { HsCandidate } from '@/api/types';
import { formatHs } from '@/lib/format';
import { t } from '@/strings/en';

interface Props {
  candidate: HsCandidate;
  onChoose: (code: string) => void;
  isBusy: boolean;
}

/** One AI suggestion. Never pre-selected: the user must click to confirm (UI-6). */
export function HsSuggestionCard({ candidate, onChoose, isBusy }: Props) {
  const percent = Math.round(candidate.confidence * 100);
  return (
    <Card withBorder padding="md" component="article" aria-labelledby={`hs-${candidate.code}`}>
      <Stack gap="xs">
        <Group justify="space-between" wrap="nowrap">
          <Text id={`hs-${candidate.code}`} fw={700} ff="monospace" size="lg">
            {formatHs(candidate.code)}
          </Text>
          <Badge variant="light" color="violet" leftSection={<IconSparkles size={12} aria-hidden />}>
            {t.aiLabel}
          </Badge>
        </Group>
        <Text size="sm">{candidate.description}</Text>
        <div>
          <Group justify="space-between">
            <Text size="xs" id={`conf-${candidate.code}`}>
              {t.hs.confidence}
            </Text>
            <Text size="xs" fw={500}>
              {percent}%{candidate.is_low_confidence ? ' (low)' : ''}
            </Text>
          </Group>
          <Progress
            value={percent}
            color={candidate.is_low_confidence ? 'yellow' : 'blue'}
            aria-labelledby={`conf-${candidate.code}`}
          />
        </div>
        <Text size="sm" c="dimmed">
          {candidate.reason}
        </Text>
        <Button variant="default" onClick={() => onChoose(candidate.code)} disabled={isBusy}>
          {t.hs.chooseThis} {formatHs(candidate.code)}
        </Button>
      </Stack>
    </Card>
  );
}
