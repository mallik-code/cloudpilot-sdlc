import { screen, waitFor, within } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it, vi } from 'vitest';

import { ASSESSMENT_ID, db, makeProduct, PRODUCT_ID, READY_PRODUCT } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { API, ok, server } from '@/test/server';

const GOOD_PREVIEW = {
  is_saved: false,
  row_count: 1,
  rows: [{ line_no: 1, material: 'Zip', hs6: '960711', quantity: '1', value_inr: '22.00', origin_country: 'CN', supplier: null, origin_evidence: 'none', declaration_expiry: null }],
  errors: [],
};

describe('BOM upload and document reading', () => {
  it('uploads a clean file after the preview and continues', async () => {
    db.products = [makeProduct()];
    const dryRuns: string[] = [];
    server.use(
      http.post(`${API}/v1/products/:id/bom`, ({ request }) => {
        const dryRun = new URL(request.url).searchParams.get('dry_run') ?? 'false';
        dryRuns.push(dryRun);
        if (dryRun === 'false') db.products = [makeProduct({ bom_line_count: 1, next_step: 'hs' })];
        return ok({ ...GOOD_PREVIEW, is_saved: dryRun === 'false' });
      }),
    );
    const { user } = renderApp(`/products/${PRODUCT_ID}/bom`);
    const input = (await screen.findByText('Choose file')).closest('div')?.parentElement?.querySelector('input[type="file"]') ?? document.querySelector('input[type="file"]');
    await user.upload(input as HTMLInputElement, new File(['x'], 'bom.csv', { type: 'text/csv' }));
    expect(await screen.findByText('1 rows look correct.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Upload bill of materials' }));
    await waitFor(() => {
      expect(dryRuns).toEqual(['true', 'false']);
    });
    expect(await screen.findByRole('button', { name: 'Continue' })).toBeInTheDocument();
  });

  it('adds only the extracted rows the user ticked', async () => {
    db.products = [makeProduct()];
    let replaced: unknown = null;
    const value = (text: string | null, page: number | null = 1) => ({ value: text, page });
    server.use(
      http.post(`${API}/v1/extract`, () =>
        ok({
          document_type: 'invoice',
          lines: [
            { material: value('Zip'), hs_code: value('9607.11'), quantity: value('2'), value_inr: value('₹44.00'), origin_country: value('cn'), supplier: value('ZipCo') },
            { material: value('Thread'), hs_code: value(null, null), quantity: value(null, null), value_inr: value('5'), origin_country: value(null, null), supplier: value(null, null) },
          ],
          notes: [],
          requires_confirmation: true,
          model_id: 'm',
          prompt_version: 'p',
        }),
      ),
      http.put(`${API}/v1/products/:id/bom`, async ({ request }) => {
        replaced = await request.json();
        return ok({ lines: [], updated_at: null, total_value_inr: '44.00' });
      }),
    );
    const { user } = renderApp(`/products/${PRODUCT_ID}/bom`);
    const inputs = await screen.findAllByText('Choose document');
    const fileInput = document.querySelectorAll('input[type="file"]')[1] as HTMLInputElement;
    expect(inputs).toHaveLength(1);
    await user.upload(fileInput, new File(['%PDF'], 'invoice.pdf', { type: 'application/pdf' }));
    const table = await screen.findByRole('table', { name: 'Suggested by AI, please check' });
    expect(within(table).getAllByText('(page 1)').length).toBeGreaterThan(0);
    const add = screen.getByRole('button', { name: 'Add confirmed rows to the bill of materials' });
    expect(add).toBeDisabled();
    await user.click(screen.getByRole('checkbox', { name: 'I have checked this row 1' }));
    await user.click(add);
    await waitFor(() => {
      expect(replaced).toEqual({
        lines: [{ material: 'Zip', hs_code: '960711', quantity: '2', value_inr: '44.00', origin_country: 'CN', supplier: 'ZipCo' }],
      });
    });
  });
});

describe('result downloads and product deletion', () => {
  it('downloads the worksheet and the DGFT hand-off', async () => {
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    server.use(
      http.get(`${API}/v1/assessments/:id/worksheet`, () => new HttpResponse('%PDF', { headers: { 'Content-Type': 'application/pdf' } })),
      http.get(`${API}/v1/assessments/:id/dgft-payload`, () => ok({ status: 'DRAFT_NOT_SUBMITTED' })),
    );
    const { user } = renderApp(`/assessments/${ASSESSMENT_ID}`);
    await user.click(await screen.findByRole('button', { name: 'Download worksheet (PDF)' }));
    await user.click(screen.getByRole('button', { name: 'Download worksheet (JSON)' }));
    await user.click(screen.getByRole('button', { name: 'Download DGFT hand-off (JSON)' }));
    await waitFor(() => {
      expect(click).toHaveBeenCalledTimes(3);
    });
    click.mockRestore();
  });

  it('asks before deleting, with cancel first, then returns to the list', async () => {
    db.products = [READY_PRODUCT];
    server.use(
      http.delete(`${API}/v1/products/:id`, () => {
        db.products = [];
        return new HttpResponse(null, { status: 204 });
      }),
    );
    const { user, router } = renderApp(`/products/${PRODUCT_ID}/check`);
    await user.click(await screen.findByRole('button', { name: 'Delete product' }));
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText(/Past checks stay in the audit trail/)).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: 'Delete product' }));
    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/products');
    });
  });

  it('signs out from the header', async () => {
    const { user, router } = renderApp('/products');
    await user.click((await screen.findAllByRole('button', { name: 'Sign out' }))[0]!);
    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/login');
    });
  });
});
