import { Button, Divider, Group, Stack, Text, Title } from '@mantine/core';

import { useBom } from '@/api/hooks';
import type { Product } from '@/api/types';
import { BomPreviewTable } from '@/components/BomPreviewTable';
import { BomUploader } from '@/components/BomUploader';
import { ExtractPanel } from '@/components/ExtractPanel';
import { ErrorState, LoadingState } from '@/components/states';
import { formatDateTime, formatInr } from '@/lib/format';
import { t } from '@/strings/en';

/** S4a: upload, preview and replace the bill of materials. */
export function BomStep({ product, onContinue }: { product: Product; onContinue: () => void }) {
  const bom = useBom(product.product_id);
  const lines = bom.data?.lines ?? [];
  return (
    <Stack gap="lg">
      <section aria-labelledby="bom-upload">
        <Title order={2} size="h3" id="bom-upload" mb="xs">
          {t.bom.title}
        </Title>
        <Text mb="md">{t.bom.intro}</Text>
        <BomUploader productId={product.product_id} onSaved={() => void bom.refetch()} />
      </section>
      <Divider />
      <section aria-labelledby="bom-current">
        <Title order={2} size="h4" id="bom-current" mb="xs">
          {t.bom.current}
        </Title>
        {bom.isPending && <LoadingState label="Loading materials…" />}
        {bom.isError && <ErrorState error={bom.error} onRetry={() => void bom.refetch()} />}
        {bom.isSuccess && lines.length === 0 && <Text>{t.bom.none}</Text>}
        {lines.length > 0 && (
          <Stack gap="xs">
            <Text size="sm">
              {t.bom.total}: {formatInr(bom.data?.total_value_inr)} · updated {formatDateTime(product.bom_updated_at)}
            </Text>
            <BomPreviewTable rows={lines} caption={t.bom.current} />
          </Stack>
        )}
      </section>
      <Divider />
      <ExtractPanel productId={product.product_id} currentLines={lines} />
      {product.bom_line_count > 0 && (
        <Group>
          <Button onClick={onContinue}>{t.workspace.continue}</Button>
        </Group>
      )}
    </Stack>
  );
}
