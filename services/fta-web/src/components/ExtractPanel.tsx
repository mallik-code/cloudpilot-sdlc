import { Alert, Button, Checkbox, FileButton, Group, Stack, Table, Text, Title } from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { IconFileText } from '@tabler/icons-react';
import { useState } from 'react';

import { useExtract, useReplaceBom } from '@/api/hooks';
import type { BomLine, BomLineInput, ExtractedLine } from '@/api/types';
import { t } from '@/strings/en';

import { ErrorState } from './states';

const FIELDS = ['material', 'hs_code', 'quantity', 'value_inr', 'origin_country', 'supplier'] as const;

function toInput(line: ExtractedLine): BomLineInput | null {
  const material = line.material.value;
  const value = line.value_inr.value?.replace(/[^\d.]/g, '');
  if (!material || !value) return null;
  return {
    material,
    hs_code: line.hs_code.value?.replace(/\D/g, '') || null,
    quantity: line.quantity.value?.replace(/[^\d.]/g, '') || '1',
    value_inr: value,
    origin_country: line.origin_country.value?.toUpperCase() ?? null,
    supplier: line.supplier.value,
  };
}

function existingInputs(lines: BomLine[]): BomLineInput[] {
  return lines.map((line) => ({
    material: line.material,
    hs_code: line.hs6,
    quantity: line.quantity,
    value_inr: line.value_inr,
    origin_country: line.origin_country,
    supplier: line.supplier,
    origin_evidence: line.origin_evidence,
    declaration_expiry: line.declaration_expiry,
  }));
}

/** Read a supplier document; each row must be ticked before it is added (UI-13). */
export function ExtractPanel({ productId, currentLines }: { productId: string; currentLines: BomLine[] }) {
  const extract = useExtract();
  const replace = useReplaceBom(productId);
  const [confirmed, setConfirmed] = useState<Set<number>>(new Set());
  const lines = extract.data?.lines ?? [];

  const add = () => {
    const additions = lines.filter((_, index) => confirmed.has(index)).map(toInput).filter((line): line is BomLineInput => line !== null);
    replace.mutate([...existingInputs(currentLines), ...additions], {
      onSuccess: () => {
        notifications.show({ message: t.bom.saved, color: 'green' });
        setConfirmed(new Set());
        extract.reset();
      },
    });
  };

  return (
    <Stack gap="sm">
      <Title order={3} size="h4">
        {t.extract.title}
      </Title>
      <Text size="sm">{t.extract.intro}</Text>
      <FileButton
        onChange={(file) => {
          if (file) {
            setConfirmed(new Set());
            extract.mutate(file);
          }
        }}
        accept="application/pdf,image/png,image/jpeg,image/webp"
      >
        {(props) => (
          <Button {...props} variant="default" leftSection={<IconFileText size={16} aria-hidden />} loading={extract.isPending} w="fit-content">
            {extract.isPending ? t.extract.reading : t.extract.choose}
          </Button>
        )}
      </FileButton>
      {extract.isError && <ErrorState error={extract.error} />}
      {extract.data?.notes.map((note) => (
        <Alert key={note} variant="light" color="gray" role="note">
          {note}
        </Alert>
      ))}
      {extract.isSuccess && lines.length === 0 && <Text>{t.extract.none}</Text>}
      {lines.length > 0 && (
        <Table.ScrollContainer minWidth={720}>
          <Table>
            <Table.Caption>{t.aiLabel}</Table.Caption>
            <Table.Thead>
              <Table.Tr>
                <Table.Th scope="col">Checked</Table.Th>
                {FIELDS.map((field) => (
                  <Table.Th key={field} scope="col">
                    {field.replace('_', ' ')}
                  </Table.Th>
                ))}
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {lines.map((line, index) => (
                <Table.Tr key={index}>
                  <Table.Td>
                    <Checkbox
                      aria-label={`${t.extract.confirmRow} ${index + 1}`}
                      checked={confirmed.has(index)}
                      onChange={(event) => {
                        const next = new Set(confirmed);
                        if (event.currentTarget.checked) next.add(index);
                        else next.delete(index);
                        setConfirmed(next);
                      }}
                    />
                  </Table.Td>
                  {FIELDS.map((field) => (
                    <Table.Td key={field}>
                      {line[field].value ?? '—'}
                      {line[field].page ? (
                        <Text span size="xs" c="dimmed">
                          {' '}
                          ({t.extract.page(line[field].page)})
                        </Text>
                      ) : null}
                    </Table.Td>
                  ))}
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      )}
      {replace.isError && <ErrorState error={replace.error} />}
      {lines.length > 0 && (
        <Group>
          <Button onClick={add} disabled={confirmed.size === 0} loading={replace.isPending}>
            {t.extract.add}
          </Button>
        </Group>
      )}
    </Stack>
  );
}
