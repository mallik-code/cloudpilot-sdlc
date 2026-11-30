import { MantineProvider } from '@mantine/core';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactElement } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { axe } from 'vitest-axe';

import { ApiError } from '@/api/errors';
import type { Assessment } from '@/api/types';
import { theme } from '@/App';
import { ASSESSMENT, SUGGESTION } from '@/test/fixtures';

import { BomPreviewTable } from './BomPreviewTable';
import { VerdictBadge } from './common';
import { HsSuggestionCard } from './HsSuggestionCard';
import { MaterialsTable } from './MaterialsTable';
import { ErrorState } from './states';
import { VerdictBanner } from './VerdictBanner';

function wrap(ui: ReactElement) {
  return render(<MantineProvider theme={theme}>{ui}</MantineProvider>);
}

describe('VerdictBanner', () => {
  it.each([
    ['QUALIFIES', 'QUALIFIES (indicative)'],
    ['DOES_NOT_QUALIFY', 'DOES NOT QUALIFY (indicative)'],
    ['INSUFFICIENT_EVIDENCE', 'NEEDS EVIDENCE (indicative)'],
  ] as const)('shows %s with text, not colour alone', (verdict, heading) => {
    const assessment: Assessment = { ...ASSESSMENT, verdict };
    wrap(<VerdictBanner assessment={assessment} />);
    expect(screen.getByRole('heading', { name: heading })).toBeInTheDocument();
  });

  it('has no axe violations', async () => {
    const { container } = wrap(<VerdictBanner assessment={ASSESSMENT} />);
    const results = await axe(container);
    expect(results.violations).toEqual([]);
  });
});

describe('VerdictBadge', () => {
  it('labels unchecked products', () => {
    wrap(<VerdictBadge verdict={null} />);
    expect(screen.getByText('Not checked')).toBeInTheDocument();
  });
});

describe('MaterialsTable', () => {
  it('highlights problem rows and filters to problems only', async () => {
    const user = userEvent.setup();
    wrap(<MaterialsTable rows={ASSESSMENT.materials} />);
    const table = screen.getByRole('table');
    expect(within(table).getAllByRole('row')).toHaveLength(4);
    expect(table.querySelectorAll('[data-problem]')).toHaveLength(1);
    expect(screen.getByText('₹410.00')).toBeInTheDocument();
    await user.click(screen.getByRole('switch', { name: 'Show only problems' }));
    expect(within(table).getAllByRole('row')).toHaveLength(2);
    expect(within(table).getByText('Buttons')).toBeInTheDocument();
  });
});

describe('HsSuggestionCard', () => {
  it('is never pre-selected and confirms only on click', async () => {
    const user = userEvent.setup();
    const onChoose = vi.fn();
    const candidate = SUGGESTION.candidates[0]!;
    wrap(<HsSuggestionCard candidate={candidate} onChoose={onChoose} isBusy={false} />);
    expect(screen.getByText('Suggested by AI, please check')).toBeInTheDocument();
    expect(screen.getByText('62% (low)')).toBeInTheDocument();
    expect(onChoose).not.toHaveBeenCalled();
    await user.click(screen.getByRole('button', { name: 'Use this code 6203.42' }));
    expect(onChoose).toHaveBeenCalledWith('620342');
  });
});

describe('BomPreviewTable', () => {
  it('shows each error against its row and column', () => {
    wrap(
      <BomPreviewTable
        rows={[]}
        caption="Rows"
        errors={[
          { row: 0, column: 'hs_code', code: 'REQUIRED', message: "The file has no 'hs_code' column." },
          { row: 7, column: 'hs_code', code: 'FORMAT', message: "Row 7: HS code '6203' must have 6 digits, for example 620342." },
        ]}
      />,
    );
    expect(screen.getByText("The file has no 'hs_code' column.")).toBeInTheDocument();
    const row = screen.getByTestId('error-row-7');
    expect(within(row).getByText(/must have 6 digits/)).toBeInTheDocument();
    expect(within(row).getByText(/hs_code/)).toBeInTheDocument();
  });
});

describe('ErrorState', () => {
  it('shows the message, a reference and a retry action', async () => {
    const user = userEvent.setup();
    const retry = vi.fn();
    const error = new ApiError({ status: 500, code: 'INTERNAL_ERROR', message: 'An unexpected error occurred.', traceId: '7f3a9c2e-1111' });
    wrap(<ErrorState error={error} onRetry={retry} />);
    expect(screen.getByRole('alert')).toHaveTextContent('An unexpected error occurred.');
    expect(screen.getByText('Reference: 7F3A9C2E')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Try again' }));
    expect(retry).toHaveBeenCalled();
  });

  it('explains network failures', () => {
    wrap(<ErrorState error={new ApiError({ status: 0, code: 'NETWORK', message: '' })} />);
    expect(screen.getByRole('alert')).toHaveTextContent('We could not reach the service');
  });
});
