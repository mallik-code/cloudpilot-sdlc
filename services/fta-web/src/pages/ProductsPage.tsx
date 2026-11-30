import { Anchor, Button, Group, Stack, Table, Text } from '@mantine/core';
import { IconPlus } from '@tabler/icons-react';
import { Link } from 'react-router-dom';

import { useProducts } from '@/api/hooks';
import { Term, VerdictBadge } from '@/components/common';
import { PageTitle } from '@/components/PageTitle';
import { EmptyState, ErrorState, LoadingState } from '@/components/states';
import { formatDate, formatDateTime, formatHs } from '@/lib/format';
import { NEXT_STEP_LABELS } from '@/lib/labels';
import { t } from '@/strings/en';

export function ProductsPage() {
  const products = useProducts();
  const items = products.data?.pages.flatMap((page) => page.items) ?? [];
  const addButton = (
    <Button component={Link} to="/products/new" leftSection={<IconPlus size={16} aria-hidden />}>
      {t.products.newProduct}
    </Button>
  );

  return (
    <Stack>
      <Group justify="space-between" align="flex-start">
        <PageTitle>{t.products.title}</PageTitle>
        {items.length > 0 && addButton}
      </Group>
      {products.isPending && <LoadingState label="Loading your products…" />}
      {products.isError && <ErrorState error={products.error} onRetry={() => void products.refetch()} />}
      {products.isSuccess && items.length === 0 && (
        <EmptyState title={t.products.emptyTitle} body={t.products.emptyBody} action={addButton} />
      )}
      {items.length > 0 && (
        <Table.ScrollContainer minWidth={640}>
          <Table highlightOnHover>
            <Table.Caption>{t.products.caption}</Table.Caption>
            <Table.Thead>
              <Table.Tr>
                <Table.Th scope="col">{t.products.colName}</Table.Th>
                <Table.Th scope="col">
                  <Term term="hs">{t.products.colHs}</Term>
                </Table.Th>
                <Table.Th scope="col">{t.products.colVerdict}</Table.Th>
                <Table.Th scope="col">{t.products.colChecked}</Table.Th>
                <Table.Th scope="col">{t.products.colNext}</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {items.map((product) => (
                <Table.Tr key={product.product_id}>
                  <Table.Td>
                    <Anchor component={Link} to={`/products/${product.product_id}`} fw={500}>
                      {product.name}
                    </Anchor>
                  </Table.Td>
                  <Table.Td ff="monospace">{formatHs(product.confirmed_hs6)}</Table.Td>
                  <Table.Td>
                    <VerdictBadge verdict={product.latest_verdict} />
                  </Table.Td>
                  <Table.Td>
                    {product.last_checked_at ? (
                      <Text size="sm" title={formatDateTime(product.last_checked_at)}>
                        {formatDate(product.last_checked_at)}
                      </Text>
                    ) : (
                      <Text size="sm" c="dimmed">
                        {t.products.notChecked}
                      </Text>
                    )}
                  </Table.Td>
                  <Table.Td>{NEXT_STEP_LABELS[product.next_step]}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      )}
      {products.hasNextPage && (
        <Group>
          <Button variant="default" onClick={() => void products.fetchNextPage()} loading={products.isFetchingNextPage}>
            {t.products.loadMore}
          </Button>
        </Group>
      )}
    </Stack>
  );
}
