import { Alert, Button, Group, SimpleGrid, Stack, Text, TextInput, Title } from '@mantine/core';
import { IconAlertTriangle, IconCircleCheck } from '@tabler/icons-react';
import { useState, type FormEvent } from 'react';

import { userMessage } from '@/api/errors';
import { useClassify, useConfirmHs } from '@/api/hooks';
import type { Product } from '@/api/types';
import { Term } from '@/components/common';
import { HsSuggestionCard } from '@/components/HsSuggestionCard';
import { ErrorState } from '@/components/states';
import { formatDateTime, formatHs } from '@/lib/format';
import { hs6Schema } from '@/lib/schemas';
import { t } from '@/strings/en';

interface Props {
  product: Product;
  onBack: () => void;
  onContinue: () => void;
}

/** S4b: AI suggestions plus a typed code; nothing is used until the user confirms. */
export function HsStep({ product, onBack, onContinue }: Props) {
  const classify = useClassify();
  const confirm = useConfirmHs(product.product_id);
  const [typed, setTyped] = useState('');
  const [typedError, setTypedError] = useState<string | null>(null);
  const suggestion = classify.data;

  const choose = (code: string) => {
    if (!suggestion) return;
    confirm.mutate({ hs6: code, source: 'ai_suggestion', suggestion_id: suggestion.suggestion_id });
  };

  const confirmTyped = (event: FormEvent, code = typed) => {
    event.preventDefault();
    const parsed = hs6Schema.safeParse(code);
    if (!parsed.success) {
      setTypedError(code.trim() ? (parsed.error.issues[0]?.message ?? 'Check the code') : 'Enter the HS code');
      return;
    }
    setTypedError(null);
    confirm.mutate({ hs6: parsed.data, source: 'manual' });
  };

  return (
    <Stack gap="lg">
      <section aria-labelledby="hs-title">
        <Title order={2} size="h3" id="hs-title" mb="xs">
          <Term term="hs">{t.hs.title}</Term>
        </Title>
        <Text mb="md">{t.hs.intro}</Text>
        {product.confirmed_hs6 && (
          <Alert color="green" variant="light" icon={<IconCircleCheck aria-hidden />} mb="md" role="status">
            {t.hs.confirmed(formatHs(product.confirmed_hs6), product.hs_confirmed_by ?? '—', formatDateTime(product.hs_confirmed_at))}
          </Alert>
        )}
        <Button
          variant={suggestion ? 'default' : 'filled'}
          onClick={() => {
            classify.mutate({ description: product.description, product_id: product.product_id });
          }}
          loading={classify.isPending}
          aria-busy={classify.isPending}
        >
          {classify.isPending ? t.hs.suggesting : t.hs.getSuggestions}
        </Button>
      </section>

      {classify.isError && <ErrorState error={classify.error} onRetry={() => classify.reset()} />}
      {suggestion?.is_low_confidence && (
        <Alert color="yellow" variant="light" icon={<IconAlertTriangle aria-hidden />} role="alert">
          {t.hs.lowConfidence}
        </Alert>
      )}
      {suggestion && (
        <SimpleGrid cols={{ base: 1, sm: 3 }}>
          {suggestion.candidates.map((candidate) => (
            <HsSuggestionCard key={candidate.code} candidate={candidate} onChoose={choose} isBusy={confirm.isPending} />
          ))}
        </SimpleGrid>
      )}

      <form onSubmit={confirmTyped} noValidate>
        <Stack gap="xs" maw={360}>
          <TextInput
            label={t.hs.typeCode}
            description={t.hs.typeCodeHint}
            inputMode="numeric"
            spellCheck={false}
            value={typed}
            onChange={(event) => {
              setTyped(event.currentTarget.value);
            }}
            error={typedError}
          />
          <Group>
            <Button type="submit" variant="default" loading={confirm.isPending}>
              {t.hs.confirmTyped}
            </Button>
          </Group>
          {product.declared_hs6 && !product.confirmed_hs6 && (
            <Group gap="xs">
              <Text size="sm">{t.hs.declared(formatHs(product.declared_hs6))}</Text>
              <Button size="xs" variant="subtle" onClick={(event) => confirmTyped(event, product.declared_hs6 ?? '')}>
                {t.hs.useDeclared}
              </Button>
            </Group>
          )}
        </Stack>
      </form>
      {confirm.isError && (
        <Alert color="red" variant="light" role="alert">
          {userMessage(confirm.error)}
        </Alert>
      )}

      <Group>
        <Button variant="default" onClick={onBack}>
          {t.workspace.back}
        </Button>
        {product.confirmed_hs6 && <Button onClick={onContinue}>{t.workspace.continue}</Button>}
      </Group>
    </Stack>
  );
}
