import { Anchor, Button, Group, Stack, Table, Text, Title } from '@mantine/core';
import { useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';

import { newIdempotencyKey, useAssessments, useAuditEvents, useRule, useRunAssessment } from '@/api/hooks';
import type { Product } from '@/api/types';
import { Disclaimer, UnverifiedRulesNotice, VerdictBadge } from '@/components/common';
import { ErrorState, LoadingState } from '@/components/states';
import { formatDateTime } from '@/lib/format';
import { t } from '@/strings/en';

/** S4c: run the origin check and show past checks (UI-7, UI-11). */
export function CheckStep({ product, onBack }: { product: Product; onBack: () => void }) {
  const navigate = useNavigate();
  const run = useRunAssessment(product.product_id);
  const history = useAssessments(product.product_id);
  const audit = useAuditEvents(product.product_id);
  const rule = useRule(product.confirmed_hs6);
  const keyRef = useRef<string | null>(null);

  const start = () => {
    keyRef.current ??= newIdempotencyKey(); // same key if this click is retried
    run.mutate(keyRef.current, {
      onSuccess: (assessment) => {
        keyRef.current = null;
        void navigate(`/assessments/${assessment.assessment_id}`);
      },
      onError: () => {
        keyRef.current = null;
      },
    });
  };

  const items = history.data?.items ?? [];
  return (
    <Stack gap="lg">
      <section aria-labelledby="check-title">
        <Title order={2} size="h3" id="check-title" mb="xs">
          {t.check.title}
        </Title>
        <Text mb="sm">{t.check.intro}</Text>
        {rule.data && (
          <Text size="sm" mb="sm">
            {t.assessment.rule}: <strong>{rule.data.criteria_label}</strong> ({rule.data.rule_id})
          </Text>
        )}
        {rule.data && !rule.data.is_verified && <UnverifiedRulesNotice />}
        {rule.isError && <ErrorState error={rule.error} title="No rule for this HS code" />}
        <Group mt="md">
          <Button onClick={start} loading={run.isPending} disabled={run.isPending} aria-busy={run.isPending}>
            {run.isPending ? t.check.running : t.check.run}
          </Button>
        </Group>
        <div role="status" aria-live="polite">
          {run.isPending && <Text size="sm">{t.check.running}</Text>}
        </div>
        {run.isError && <ErrorState error={run.error} title="The check did not run" />}
      </section>

      <section aria-labelledby="history-title">
        <Title order={2} size="h4" id="history-title" mb="xs">
          {t.check.history}
        </Title>
        {history.isPending && <LoadingState label="Loading past checks…" />}
        {history.isError && <ErrorState error={history.error} onRetry={() => void history.refetch()} />}
        {history.isSuccess && items.length === 0 && <Text>{t.check.noHistory}</Text>}
        {items.length > 0 && (
          <Table.ScrollContainer minWidth={560}>
            <Table>
              <Table.Caption>{t.check.historyCaption}</Table.Caption>
              <Table.Thead>
                <Table.Tr>
                  <Table.Th scope="col">{t.check.colWhen}</Table.Th>
                  <Table.Th scope="col">{t.check.colResult}</Table.Th>
                  <Table.Th scope="col">{t.check.colRule}</Table.Th>
                  <Table.Th scope="col">{t.check.colVersions}</Table.Th>
                </Table.Tr>
              </Table.Thead>
              <Table.Tbody>
                {items.map((item) => (
                  <Table.Tr key={item.assessment_id}>
                    <Table.Td>
                      <Anchor component={Link} to={`/assessments/${item.assessment_id}`}>
                        {formatDateTime(item.created_at)}
                      </Anchor>
                    </Table.Td>
                    <Table.Td>
                      <VerdictBadge verdict={item.verdict} />
                    </Table.Td>
                    <Table.Td>{item.rule_id}</Table.Td>
                    <Table.Td>{t.assessment.versions(item.rules_version, item.engine_version)}</Table.Td>
                  </Table.Tr>
                ))}
              </Table.Tbody>
            </Table>
          </Table.ScrollContainer>
        )}
      </section>

      {audit.data && audit.data.length > 0 && (
        <section aria-labelledby="audit-title">
          <Title order={2} size="h4" id="audit-title" mb="xs">
            Audit trail
          </Title>
          <Stack gap={4}>
            {audit.data.map((event) => (
              <Text key={event.event_id} size="sm">
                {formatDateTime(event.at)} · {event.actor} · {event.summary}
              </Text>
            ))}
          </Stack>
        </section>
      )}
      <Disclaimer compact />
      <Group>
        <Button variant="default" onClick={onBack}>
          {t.workspace.back}
        </Button>
      </Group>
    </Stack>
  );
}
