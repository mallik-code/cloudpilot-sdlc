import { Accordion, Anchor, Button, Card, Code, Group, List, Stack, Text, Title } from '@mantine/core';
import { IconDownload } from '@tabler/icons-react';
import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';

import { downloadFile, saveBlob } from '@/api/client';
import { useAssessment, useDgftPayload } from '@/api/hooks';
import type { Assessment } from '@/api/types';
import { Disclaimer, Term, UnverifiedRulesNotice } from '@/components/common';
import { MaterialsTable } from '@/components/MaterialsTable';
import { PageTitle } from '@/components/PageTitle';
import { ErrorState, LoadingState } from '@/components/states';
import { VerdictBanner } from '@/components/VerdictBanner';
import { formatDateTime, formatInr, formatPercent } from '@/lib/format';
import { t } from '@/strings/en';

/** S5: the full, immutable result of one origin check (UI-8, UI-9, UI-10). */
export function AssessmentPage() {
  const { assessmentId = '' } = useParams();
  const assessment = useAssessment(assessmentId);
  if (assessment.isPending) return <LoadingState label="Loading the result…" />;
  if (assessment.isError) return <ErrorState error={assessment.error} onRetry={() => void assessment.refetch()} />;
  return <Result assessment={assessment.data} />;
}

function Result({ assessment }: { assessment: Assessment }) {
  const source = assessment.rule.source;
  return (
    <Stack gap="lg">
      <PageTitle>{t.assessment.title}</PageTitle>
      <VerdictBanner assessment={assessment} />
      {!assessment.rules_verified && <UnverifiedRulesNotice />}

      <Card withBorder component="section" aria-labelledby="rule-title">
        <Title order={2} size="h4" id="rule-title" mb="xs">
          {t.assessment.rule}: {assessment.rule.criteria_label}
        </Title>
        <Text>{assessment.rule.text}</Text>
        <Text size="sm" c="dimmed" mt="xs">
          {t.assessment.source}: {source.document}, {source.annex}
          {source.page ? `, page ${source.page}` : ''} ({assessment.rule.rule_id})
        </Text>
      </Card>

      <section aria-labelledby="materials-title">
        <Title order={2} size="h4" id="materials-title" mb="xs">
          {t.assessment.materials}
        </Title>
        <MaterialsTable rows={assessment.materials} />
      </section>

      <ValueContent assessment={assessment} />

      <Card withBorder component="section" aria-labelledby="change-title">
        <Title order={2} size="h4" id="change-title" mb="xs">
          {t.assessment.whatWouldChange}
        </Title>
        <List spacing="xs">
          {assessment.what_would_change.map((item) => (
            <List.Item key={item}>{item}</List.Item>
          ))}
        </List>
      </Card>

      <Accordion variant="separated">
        <Accordion.Item value="trace">
          <Accordion.Control>{t.assessment.trace}</Accordion.Control>
          <Accordion.Panel>
            <Code block style={{ whiteSpace: 'pre-wrap' }}>
              {assessment.trace.join('\n')}
            </Code>
          </Accordion.Panel>
        </Accordion.Item>
      </Accordion>

      <Downloads assessment={assessment} />
      <Anchor component={Link} to={`/products/${assessment.product_id}/check`}>
        {t.assessment.backToProduct}
      </Anchor>
    </Stack>
  );
}

function ValueContent({ assessment }: { assessment: Assessment }) {
  const value = assessment.value_content;
  return (
    <Card withBorder component="section" aria-labelledby="rvc-title">
      <Title order={2} size="h4" id="rvc-title" mb="xs">
        <Term term="rvc">{t.assessment.valueContent}</Term>
      </Title>
      <Text style={{ fontVariantNumeric: 'tabular-nums' }}>
        (FOB {formatInr(value.fob_inr)} − <Term term="vnm">VNM</Term> {formatInr(value.vnm_inr)}) ÷ FOB × 100 ={' '}
        <strong>{formatPercent(value.rvc_percent)}</strong>
      </Text>
      {value.min_percent !== null && (
        <Text size="sm" mt={4}>
          Threshold {formatPercent(value.min_percent)}: {value.is_met ? 'met' : 'not met'}
        </Text>
      )}
      <Text size="xs" c="dimmed" mt={4}>
        {value.formula}
      </Text>
    </Card>
  );
}

function Downloads({ assessment }: { assessment: Assessment }) {
  const dgft = useDgftPayload();
  const [error, setError] = useState<unknown>(null);
  const base = `/v1/assessments/${assessment.assessment_id}/worksheet`;
  const download = (format: 'pdf' | 'json') => {
    setError(null);
    downloadFile(`${base}?format=${format}`, `origin-worksheet.${format}`).catch(setError);
  };
  const downloadDgft = () => {
    setError(null);
    dgft.mutate(assessment.assessment_id, {
      onSuccess: (payload) => {
        saveBlob(new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' }), `dgft-handoff-${assessment.assessment_id.slice(0, 8)}.json`);
      },
      onError: setError,
    });
  };
  return (
    <Card withBorder component="section" aria-labelledby="downloads-title">
      <Title order={2} size="h4" id="downloads-title" mb="sm">
        {t.assessment.downloads}
      </Title>
      <Group gap="sm">
        <Button leftSection={<IconDownload size={16} aria-hidden />} onClick={() => download('pdf')}>
          {t.assessment.pdf}
        </Button>
        <Button variant="default" leftSection={<IconDownload size={16} aria-hidden />} onClick={() => download('json')}>
          {t.assessment.json}
        </Button>
        <Button variant="default" leftSection={<IconDownload size={16} aria-hidden />} onClick={downloadDgft} loading={dgft.isPending}>
          {t.assessment.dgft}
        </Button>
      </Group>
      {error !== null && <ErrorState error={error} title="The download did not start" />}
      <Text size="xs" c="dimmed" mt="sm">
        {t.assessment.versions(assessment.rules_version, assessment.engine_version)} ·{' '}
        {t.assessment.checkedBy(assessment.created_by, formatDateTime(assessment.created_at))}
      </Text>
      <Disclaimer compact />
    </Card>
  );
}
