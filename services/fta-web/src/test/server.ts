import { http, HttpResponse, type JsonBodyType } from 'msw';
import { setupServer } from 'msw/node';

import { config } from '@/config';

import { ASSESSMENT, db, makeProduct, NOW, PRODUCT_ID, READY_PRODUCT } from './fixtures';

export const API = config.apiBaseUrl;

const meta = { message: 'OK', trace_id: 'trace-1', status: 'SUCCESS', timestamp: NOW };

export function ok(data: JsonBodyType, status = 200) {
  return HttpResponse.json({ data, meta } as JsonBodyType, { status });
}

export function fail(status: number, code: string, message: string, errors?: unknown[]) {
  return HttpResponse.json(
    {
      data: null,
      meta: { ...meta, status: 'FAILURE', message, error_code: code, errors: errors ?? null, trace_id: '7f3a9c2e-0000-4000-8000-000000000000' },
    } as JsonBodyType,
    { status },
  );
}

/** Default happy-path handlers; tests override with server.use(...). */
export const handlers = [
  http.get(`${API}/v1/products`, () => ok({ items: db.products, next_cursor: null, has_more: false })),
  http.post(`${API}/v1/products`, async ({ request }) => {
    const body = (await request.json()) as Record<string, string>;
    const product = makeProduct({ name: body.name ?? '', description: body.description ?? '' });
    db.products.push(product);
    return ok(product, 201);
  }),
  http.get(`${API}/v1/products/:id`, ({ params }) => {
    const found = db.products.find((p) => p.product_id === params.id);
    return found ? ok(found) : fail(404, 'NOT_FOUND', 'The requested product was not found.');
  }),
  http.get(`${API}/v1/products/:id/bom`, () => ok({ lines: [], updated_at: null, total_value_inr: '0.00' })),
  http.get(`${API}/v1/products/:id/assessments`, () => ok({ items: [], next_cursor: null, has_more: false })),
  http.get(`${API}/v1/products/:id/audit-events`, () => ok([])),
  http.get(`${API}/v1/rules/uk-ceta/:hs6`, () => ok(ASSESSMENT.rule)),
  http.get(`${API}/v1/assessments/:id`, () => ok(ASSESSMENT)),
  http.get(`${API}/v1/me`, () => ok({ exporter_id: 'dev-x', name: '', iec: null, email: 'asha@example.com' })),
];

export const server = setupServer(...handlers);

export function seedReadyProduct(): void {
  db.products = [READY_PRODUCT];
}

export { PRODUCT_ID };
