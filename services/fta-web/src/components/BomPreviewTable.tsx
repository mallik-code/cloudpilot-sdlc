import { List, Table, Text } from '@mantine/core';
import { IconAlertCircle } from '@tabler/icons-react';

import type { BomLine, BomRowError } from '@/api/types';
import { formatHs, formatInr } from '@/lib/format';
import { EVIDENCE_LABELS, labelFor } from '@/lib/labels';

interface Props {
  rows: BomLine[];
  errors?: BomRowError[];
  caption: string;
}

/** BOM rows; when errors exist, each is shown on its own row (UI-4). */
export function BomPreviewTable({ rows, errors = [], caption }: Props) {
  const fileErrors = errors.filter((error) => error.row === 0);
  const rowErrors = errors.filter((error) => error.row > 0);
  const errorRows = [...new Set(rowErrors.map((error) => error.row))];
  return (
    <>
      {fileErrors.length > 0 && (
        <List spacing={4} icon={<IconAlertCircle size={16} color="var(--mantine-color-red-7)" aria-hidden />}>
          {fileErrors.map((error) => (
            <List.Item key={`${error.column}-${error.code}`}>
              <Text c="red.8" size="sm">
                {error.message}
              </Text>
            </List.Item>
          ))}
        </List>
      )}
      {errorRows.length > 0 && (
        <Table.ScrollContainer minWidth={480}>
          <Table>
            <Table.Caption>Rows with problems</Table.Caption>
            <Table.Thead>
              <Table.Tr>
                <Table.Th scope="col">Row</Table.Th>
                <Table.Th scope="col">Problems</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {errorRows.map((row) => (
                <Table.Tr key={row} bg="var(--mantine-color-red-light)" data-testid={`error-row-${row}`}>
                  <Table.Td>{row}</Table.Td>
                  <Table.Td>
                    <List size="sm" spacing={2}>
                      {rowErrors
                        .filter((error) => error.row === row)
                        .map((error) => (
                          <List.Item key={error.column} icon={<IconAlertCircle size={14} aria-hidden />}>
                            <Text component="span" fw={500} size="sm">
                              {error.column}:{' '}
                            </Text>
                            {error.message.replace(/^Row \d+: /, '')}
                          </List.Item>
                        ))}
                    </List>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      )}
      {rows.length > 0 && (
        <Table.ScrollContainer minWidth={720}>
          <Table striped>
            <Table.Caption>{caption}</Table.Caption>
            <Table.Thead>
              <Table.Tr>
                <Table.Th scope="col">Row</Table.Th>
                <Table.Th scope="col">Material</Table.Th>
                <Table.Th scope="col">HS code</Table.Th>
                <Table.Th scope="col" ta="right">
                  Quantity
                </Table.Th>
                <Table.Th scope="col" ta="right">
                  Value
                </Table.Th>
                <Table.Th scope="col">Origin</Table.Th>
                <Table.Th scope="col">Supplier</Table.Th>
                <Table.Th scope="col">Evidence</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {rows.map((line) => (
                <Table.Tr key={line.line_no}>
                  <Table.Td>{line.line_no}</Table.Td>
                  <Table.Td>{line.material}</Table.Td>
                  <Table.Td ff="monospace">{formatHs(line.hs6)}</Table.Td>
                  <Table.Td ta="right">{line.quantity}</Table.Td>
                  <Table.Td ta="right" style={{ fontVariantNumeric: 'tabular-nums' }}>
                    {formatInr(line.value_inr)}
                  </Table.Td>
                  <Table.Td>{line.origin_country ?? 'Unknown'}</Table.Td>
                  <Table.Td>{line.supplier ?? '—'}</Table.Td>
                  <Table.Td>{labelFor(EVIDENCE_LABELS, line.origin_evidence)}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      )}
    </>
  );
}
