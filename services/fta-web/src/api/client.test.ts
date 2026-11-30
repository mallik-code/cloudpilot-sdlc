import { http, HttpResponse } from 'msw';
import { describe, expect, it, vi } from 'vitest';

import { API, fail, server } from '@/test/server';

import { api, downloadFile, setTokenSource, setUnauthorizedHandler, toApiError, unwrap } from './client';
import { ApiError, fieldErrorMap, userMessage } from './errors';

describe('api client', () => {
  it('sends the bearer token and a trace id, and unwraps the envelope', async () => {
    let headers: Headers | null = null;
    server.use(
      http.get(`${API}/v1/me`, ({ request }) => {
        headers = request.headers;
        return HttpResponse.json({ data: { exporter_id: 'x', name: '', iec: null, email: null }, meta: {} });
      }),
    );
    setTokenSource(() => Promise.resolve('dev:a@b.co'));
    const me = await unwrap(api.GET('/v1/me'));
    expect(me.exporter_id).toBe('x');
    expect(headers!.get('Authorization')).toBe('Bearer dev:a@b.co');
    expect(headers!.get('trace-id')).toMatch(/^[0-9a-f-]{36}$/);
    setTokenSource(() => Promise.resolve(null));
  });

  it('turns failures into ApiError with field errors and calls the 401 handler', async () => {
    const onUnauthorized = vi.fn();
    setUnauthorizedHandler(onUnauthorized);
    server.use(http.get(`${API}/v1/me`, () => fail(401, 'UNAUTHENTICATED', 'Authentication required.')));
    const error = await unwrap(api.GET('/v1/me')).catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).code).toBe('UNAUTHENTICATED');
    expect(onUnauthorized).toHaveBeenCalled();
    setUnauthorizedHandler(() => undefined);
  });

  it('reports network failures distinctly', async () => {
    server.use(http.get(`${API}/v1/me`, () => HttpResponse.error()));
    const error = (await unwrap(api.GET('/v1/me')).catch((caught: unknown) => caught)) as ApiError;
    expect(error.isNetwork).toBe(true);
    expect(userMessage(error)).toMatch(/could not reach the service/);
  });

  it('reads Retry-After and maps field errors', () => {
    const response = new Response(null, { status: 429, headers: { 'Retry-After': '12' } });
    const error = toApiError(response, { meta: { message: 'Too many', error_code: 'RATE_LIMITED', errors: [{ field: 'a', code: 'X', message: 'm' }] } });
    expect(error.retryAfterSeconds).toBe(12);
    expect(userMessage(error)).toBe('Too many requests. Wait 12 seconds and try again.');
    expect(fieldErrorMap(error)).toEqual({ a: 'm' });
    expect(fieldErrorMap(new Error('x'))).toEqual({});
    expect(userMessage(new Error('x'))).toMatch(/Something did not work/);
  });

  it('downloads a file using the server-given name', async () => {
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    server.use(
      http.get(`${API}/v1/assessments/:id/worksheet`, () =>
        new HttpResponse('%PDF', { headers: { 'Content-Type': 'application/pdf', 'Content-Disposition': 'attachment; filename="origin-worksheet-0b7e5f2a.pdf"' } }),
      ),
    );
    await downloadFile('/v1/assessments/abc/worksheet?format=pdf', 'fallback.pdf');
    expect(click).toHaveBeenCalledOnce();
    server.use(http.get(`${API}/v1/assessments/:id/worksheet`, () => fail(404, 'NOT_FOUND', 'The requested assessment was not found.')));
    await expect(downloadFile('/v1/assessments/abc/worksheet', 'x.pdf')).rejects.toMatchObject({ status: 404 });
    server.use(http.get(`${API}/v1/assessments/:id/worksheet`, () => HttpResponse.error()));
    await expect(downloadFile('/v1/assessments/abc/worksheet', 'x.pdf')).rejects.toMatchObject({ status: 0 });
    click.mockRestore();
  });
});
