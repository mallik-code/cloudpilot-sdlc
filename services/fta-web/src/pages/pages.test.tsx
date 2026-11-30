import { screen, waitFor, within } from '@testing-library/react';
import { http } from 'msw';
import { describe, expect, it } from 'vitest';

import { ASSESSMENT, ASSESSMENT_ID, db, DRY_RUN_WITH_ERRORS, makeProduct, PRODUCT_ID, READY_PRODUCT, SUGGESTION } from '@/test/fixtures';
import { renderApp } from '@/test/render';
import { API, fail, ok, seedReadyProduct, server } from '@/test/server';

describe('sign-in and routing', () => {
  it('sends signed-out visitors to sign in, then back where they were going', async () => {
    const { user, router } = renderApp('/ask', { signedIn: false });
    expect(await screen.findByRole('heading', { level: 1, name: 'Sign in' })).toBeInTheDocument();
    expect(screen.getByText(/not a certificate of origin/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Continue as test exporter' }));
    expect(await screen.findByText('Enter your email address')).toBeInTheDocument();
    await user.type(screen.getByLabelText(/Email address/), 'asha@example.com');
    await user.click(screen.getByRole('button', { name: 'Continue as test exporter' }));
    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/ask');
    });
  });

  it('returns to sign-in with a message when the API says the session ended', async () => {
    server.use(http.get(`${API}/v1/products`, () => fail(401, 'UNAUTHENTICATED', 'Authentication required.')));
    renderApp('/products');
    expect(await screen.findByText('Your session ended. Sign in again to continue.')).toBeInTheDocument();
  });

  it('shows a not-found page with a way back', async () => {
    renderApp('/nowhere');
    expect(await screen.findByRole('heading', { name: 'Page not found' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Go to your products' })).toBeInTheDocument();
  });
});

describe('products', () => {
  it('explains the first step when there are no products', async () => {
    renderApp('/products');
    expect(await screen.findByText('No products yet')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Add a product' })).toBeInTheDocument();
  });

  it('lists products with verdict and next step', async () => {
    db.products = [makeProduct({ latest_verdict: 'DOES_NOT_QUALIFY', confirmed_hs6: '620342', next_step: 'done', last_checked_at: '2026-11-30T10:00:00Z' })];
    renderApp('/products');
    const table = await screen.findByRole('table', { name: /latest origin check/ });
    expect(within(table).getByText('Does not qualify')).toBeInTheDocument();
    expect(within(table).getByText('6203.42')).toBeInTheDocument();
    expect(within(table).getByText('Done')).toBeInTheDocument();
  });

  it('shows an error with a reference and retry', async () => {
    server.use(http.get(`${API}/v1/products`, () => fail(500, 'INTERNAL_ERROR', 'An unexpected error occurred. Please contact support if this issue persists.')));
    renderApp('/products');
    expect(await screen.findByRole('alert')).toHaveTextContent('Reference: 7F3A9C2E');
  });

  it('blocks an invalid form with a summary, then creates the product', async () => {
    const { user, router } = renderApp('/products/new');
    await user.click(await screen.findByRole('button', { name: 'Save product' }));
    const summary = await screen.findByRole('alert');
    expect(within(summary).getByText('There is a problem')).toBeInTheDocument();
    expect(within(summary).getByText('Enter the product name')).toBeInTheDocument();
    expect(document.title).toMatch(/^Error: /);

    await user.type(screen.getByLabelText(/Product name/), 'Trousers');
    await user.type(screen.getByLabelText(/^Description/), 'Woven cotton trousers');
    await user.type(screen.getByLabelText(/FOB value/), '900');
    await user.type(screen.getByLabelText(/Ex-works value/), '850');
    await user.click(screen.getByRole('button', { name: 'Save product' }));
    await waitFor(() => {
      expect(router.state.location.pathname).toBe(`/products/${PRODUCT_ID}/bom`);
    });
  });

  it('puts server field errors on the right field', async () => {
    server.use(
      http.post(`${API}/v1/products`, () =>
        fail(422, 'VALIDATION_ERROR', 'The request has invalid fields.', [{ field: 'fob_inr', code: 'RANGE', message: 'Invalid fob_inr: the value is out of range.' }]),
      ),
    );
    const { user } = renderApp('/products/new');
    await user.type(await screen.findByLabelText(/Product name/), 'Trousers');
    await user.type(screen.getByLabelText(/^Description/), 'Woven cotton trousers');
    await user.type(screen.getByLabelText(/FOB value/), '900');
    await user.type(screen.getByLabelText(/Ex-works value/), '850');
    await user.click(screen.getByRole('button', { name: 'Save product' }));
    expect(await screen.findAllByText('Invalid fob_inr: the value is out of range.')).not.toHaveLength(0);
  });
});

describe('workspace', () => {
  it('previews a BOM with row errors and keeps upload disabled', async () => {
    db.products = [makeProduct()];
    server.use(http.post(`${API}/v1/products/:id/bom`, () => ok(DRY_RUN_WITH_ERRORS)));
    const { user } = renderApp(`/products/${PRODUCT_ID}`);
    expect(await screen.findByText('Step 1 of 3: Bill of materials')).toBeInTheDocument();
    const input = document.querySelector('input[type="file"]') as HTMLInputElement;
    await user.upload(input, new File(['material\n'], 'bom.csv', { type: 'text/csv' }));
    expect(await screen.findByText('1 problem to fix before you can upload')).toBeInTheDocument();
    expect(within(screen.getByTestId('error-row-2')).getByText(/must have 6 digits/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Upload bill of materials' })).toBeDisabled();
  });

  it('does not open later steps before earlier ones are done', async () => {
    db.products = [makeProduct()];
    const { router } = renderApp(`/products/${PRODUCT_ID}/check`);
    await waitFor(() => {
      expect(router.state.location.pathname).toBe(`/products/${PRODUCT_ID}/bom`);
    });
  });

  it('warns on low confidence and confirms a chosen suggestion', async () => {
    db.products = [makeProduct({ bom_line_count: 3, next_step: 'hs' })];
    let confirmed: unknown = null;
    server.use(
      http.post(`${API}/v1/classify`, () => ok(SUGGESTION)),
      http.put(`${API}/v1/products/:id/hs`, async ({ request }) => {
        confirmed = await request.json();
        return ok(READY_PRODUCT);
      }),
    );
    const { user } = renderApp(`/products/${PRODUCT_ID}/hs`);
    await user.click(await screen.findByRole('button', { name: 'Suggest HS codes' }));
    expect(await screen.findByText(/None of the suggestions is confident/)).toBeInTheDocument();
    expect(confirmed).toBeNull();
    await user.click(screen.getByRole('button', { name: 'Use this code 6203.42' }));
    await waitFor(() => {
      expect(confirmed).toEqual({ hs6: '620342', source: 'ai_suggestion', suggestion_id: SUGGESTION.suggestion_id });
    });
  });

  it('validates a typed HS code before sending it', async () => {
    db.products = [makeProduct({ bom_line_count: 3, next_step: 'hs' })];
    const { user } = renderApp(`/products/${PRODUCT_ID}/hs`);
    await user.type(await screen.findByLabelText('Or type the code yourself'), '6203');
    await user.click(screen.getByRole('button', { name: 'Confirm this code' }));
    expect(await screen.findByText('HS code must have 6 digits, for example 620342')).toBeInTheDocument();
  });

  it('runs the check with an Idempotency-Key and opens the result', async () => {
    seedReadyProduct();
    let key: string | null = null;
    server.use(
      http.post(`${API}/v1/products/:id/assessments`, ({ request }) => {
        key = request.headers.get('Idempotency-Key');
        return ok(ASSESSMENT, 201);
      }),
    );
    const { user, router } = renderApp(`/products/${PRODUCT_ID}/check`);
    expect(await screen.findByText(/illustrative and has not been checked/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Run origin check' }));
    await waitFor(() => {
      expect(router.state.location.pathname).toBe(`/assessments/${ASSESSMENT_ID}`);
    });
    expect(key).toMatch(/^[0-9a-f-]{36}$/);
  });

  it('explains why a check cannot run', async () => {
    seedReadyProduct();
    server.use(http.post(`${API}/v1/products/:id/assessments`, () => fail(400, 'BOM_MISSING', 'Upload the bill of materials before running the origin check.')));
    const { user } = renderApp(`/products/${PRODUCT_ID}/check`);
    await user.click(await screen.findByRole('button', { name: 'Run origin check' }));
    expect(await screen.findByText('Upload the bill of materials before running the origin check.')).toBeInTheDocument();
  });
});

describe('result, Q&A and profile', () => {
  it('shows the full result with working, actions, downloads and disclaimer', async () => {
    renderApp(`/assessments/${ASSESSMENT_ID}`);
    expect(await screen.findByRole('heading', { name: 'QUALIFIES (indicative)' })).toBeInTheDocument();
    expect(screen.getByText(/96\.67%/)).toBeInTheDocument();
    expect(screen.getByText('Nothing: the result holds on more than one criterion.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Download worksheet (PDF)' })).toBeInTheDocument();
    expect(screen.getByText('Rules 2026.11-draft · Engine 1.0.0', { exact: false })).toBeInTheDocument();
    expect(screen.getAllByText(/not a certificate of origin/).length).toBeGreaterThan(0);
  });

  it('answers with numbered sources, or says when nothing was found', async () => {
    server.use(
      http.post(`${API}/v1/ask`, () =>
        ok({ answer: 'RVC is (FOB - VNM) / FOB.', is_found: true, citations: [{ number: 1, passage_id: 'ROO-05', title: 'Regional value content', citation: 'Chapter 3', text: 'Text' }], model_id: 'm', prompt_version: 'p' }),
      ),
    );
    const { user } = renderApp('/ask');
    await user.type(await screen.findByLabelText('Your question'), 'How is RVC calculated?');
    await user.click(screen.getByRole('button', { name: 'Ask' }));
    expect(await screen.findByRole('link', { name: 'Source 1' })).toHaveAttribute('href', '#source-1');
    server.use(http.post(`${API}/v1/ask`, () => ok({ answer: 'Not found in the agreement.', is_found: false, citations: [], model_id: 'm', prompt_version: 'p' })));
    await user.click(screen.getByRole('button', { name: 'Ask' }));
    expect(await screen.findByText(/Not found in the agreement. Try other words/)).toBeInTheDocument();
  });

  it('validates and saves the exporter profile', async () => {
    let saved: unknown = null;
    server.use(
      http.patch(`${API}/v1/me`, async ({ request }) => {
        saved = await request.json();
        return ok({ exporter_id: 'dev-x', name: 'Asha Garments', iec: 'ABCDE1234F', email: 'asha@example.com' });
      }),
    );
    const { user } = renderApp('/profile');
    await user.type(await screen.findByLabelText('Business name'), 'Asha Garments');
    await user.type(screen.getByLabelText(/IEC/), 'abcde1234f');
    await user.click(screen.getByRole('button', { name: 'Save profile' }));
    await waitFor(() => {
      expect(saved).toEqual({ name: 'Asha Garments', iec: 'ABCDE1234F' });
    });
  });
});
