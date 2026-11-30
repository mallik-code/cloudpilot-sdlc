import createClient, { type Middleware } from 'openapi-fetch';

import { config } from '@/config';

import { ApiError, type FieldError } from './errors';
import type { paths } from './schema';

/** Supplies the current ID token (or null when signed out). Set by the auth provider. */
type TokenSource = () => Promise<string | null>;
type UnauthorizedHandler = () => void;

let tokenSource: TokenSource = () => Promise.resolve(null);
let onUnauthorized: UnauthorizedHandler = () => undefined;

export function setTokenSource(source: TokenSource): void {
  tokenSource = source;
}

export function setUnauthorizedHandler(handler: UnauthorizedHandler): void {
  onUnauthorized = handler;
}

export function newTraceId(): string {
  return crypto.randomUUID();
}

const authMiddleware: Middleware = {
  async onRequest({ request }) {
    const token = await tokenSource();
    if (token) request.headers.set('Authorization', `Bearer ${token}`);
    if (!request.headers.has('trace-id')) request.headers.set('trace-id', newTraceId());
    return request;
  },
  onResponse({ response }) {
    if (response.status === 401) onUnauthorized();
    return response;
  },
};

// Look fetch up per call (not once at import) so test interceptors and polyfills apply.
export const api = createClient<paths>({
  baseUrl: config.apiBaseUrl,
  fetch: (request) => globalThis.fetch(request),
});
api.use(authMiddleware);

interface ErrorBody {
  meta?: { message?: string; error_code?: string | null; trace_id?: string; errors?: FieldError[] | null };
}

export function toApiError(response: Response | undefined, body: unknown): ApiError {
  if (!response) {
    return new ApiError({ status: 0, code: 'NETWORK', message: '' });
  }
  const meta = (body as ErrorBody | undefined)?.meta;
  const retryAfter = Number(response.headers.get('Retry-After'));
  return new ApiError({
    status: response.status,
    code: meta?.error_code ?? `HTTP_${response.status}`,
    message: meta?.message ?? '',
    traceId: meta?.trace_id ?? response.headers.get('trace-id'),
    fieldErrors: meta?.errors ?? [],
    retryAfterSeconds: Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter : null,
  });
}

interface FetchResult<T> {
  data?: { data: T } | undefined;
  error?: unknown;
  response: Response;
}

/**
 * Await an openapi-fetch call and unwrap the `{data, meta}` envelope.
 * Throws ApiError for any failure, including network errors.
 */
export async function unwrap<T>(call: Promise<FetchResult<T>>): Promise<T> {
  let result: FetchResult<T>;
  try {
    result = await call;
  } catch {
    throw toApiError(undefined, undefined);
  }
  if (result.error !== undefined || !result.data) {
    throw toApiError(result.response, result.error);
  }
  return result.data.data;
}

/** Fetch a file (worksheet PDF/JSON) with the auth header and save it. */
export async function downloadFile(path: string, fallbackName: string): Promise<void> {
  const token = await tokenSource();
  let response: Response;
  try {
    response = await fetch(`${config.apiBaseUrl}${path}`, {
      headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), 'trace-id': newTraceId() },
    });
  } catch {
    throw toApiError(undefined, undefined);
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => undefined);
    throw toApiError(response, body);
  }
  const blob = await response.blob();
  const disposition = response.headers.get('Content-Disposition') ?? '';
  const name = /filename="([^"]+)"/.exec(disposition)?.[1] ?? fallbackName;
  saveBlob(blob, name);
}

export function saveBlob(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.rel = 'noopener';
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
