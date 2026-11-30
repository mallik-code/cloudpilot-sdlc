import { Badge, Group, Switch, Table, Text } from '@mantine/core';
import { IconCheck, IconQuestionMark, IconX } from '@tabler/icons-react';
import { useState } from 'react';

import type { MaterialRow } from '@/api/types';
import { formatHs, formatInr } from '@/lib/format';
import { SHIFT_LABELS, labelFor } from '@/lib/labels';
import { t } from '@/strings/en';

import { Term } from './common';

export function isProblem(row: MaterialRow): boolean {
  return !row.is_originating && row.shift !== 'PASS';
}

function ShiftCell({ shift }: { shift: MaterialRow['shift'] }) {
  if (!shift) return <Text c="dimmed">—</Text>;
  const icon = shift === 'PASS' ? <IconCheck size={14} aria-hidden /> : shift === 'FAIL' ? <IconX size={14} aria-hidden /> : <IconQuestionMark size={14} aria-hidden />;
  const color = shift === 'PASS' ? 'green' : shift === 'FAIL' ? 'red' : 'yellow';
  return (
    <Badge variant="light" color={color} leftSection={icon} styles={{ label: { color: 'var(--mantine-color-text)' } }}>
      {labelFor(SHIFT_LABELS, shift)}
    </Badge>
  );
}

/** Materials with originating status and tariff-shift result; problems highlighted (UI-12). */
export function MaterialsTable({ rows }: { rows: MaterialRow[] }) {
  const [problemsOnly, setProblemsOnly] = useState(false);
  const visible = problemsOnly ? rows.filter(isProblem) : rows;
  return (
    <>
      <Group justify="flex-end" mb="xs">
        <Switch
          label={t.assessment.problemsOnly}
          checked={problemsOnly}
          onChange={(event) => {
            setProblemsOnly(event.currentTarget.checked);
          }}
        />
      </Group>
      <Table.ScrollContainer minWidth={640}>
        <Table striped highlightOnHover>
          <Table.Caption>{t.assessment.materialsCaption}</Table.Caption>
          <Table.Thead>
            <Table.Tr>
              <Table.Th scope="col">{t.assessment.colMaterial}</Table.Th>
              <Table.Th scope="col">
                <Term term="hs">{t.assessment.colHs}</Term>
              </Table.Th>
              <Table.Th scope="col">{t.assessment.colOrigin}</Table.Th>
              <Table.Th scope="col" ta="right">
                {t.assessment.colValue}
              </Table.Th>
              <Table.Th scope="col">
                <Term term="originating">{t.assessment.colOriginating}</Term>
              </Table.Th>
              <Table.Th scope="col">
                <Term term="cth">{t.assessment.colShift}</Term>
              </Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {visible.map((row) => (
              <Table.Tr key={row.line_no} data-problem={isProblem(row) || undefined} bg={isProblem(row) ? 'var(--mantine-color-red-light)' : undefined}>
                <Table.Td>{row.material}</Table.Td>
                <Table.Td ff="monospace">{formatHs(row.hs6)}</Table.Td>
                <Table.Td>{row.origin_country ?? 'Unknown'}</Table.Td>
                <Table.Td ta="right" style={{ fontVariantNumeric: 'tabular-nums' }}>
                  {formatInr(row.value_inr)}
                </Table.Td>
                <Table.Td>
                  <Group gap={4} wrap="nowrap">
                    {row.is_originating ? <IconCheck size={14} aria-hidden /> : <IconX size={14} aria-hidden />}
                    <Text size="sm">{row.is_originating ? 'Yes' : `No (${row.origin_reason})`}</Text>
                  </Group>
                </Table.Td>
                <Table.Td>
                  <ShiftCell shift={row.shift} />
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Table.ScrollContainer>
    </>
  );
}
