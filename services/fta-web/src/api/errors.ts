import { t } from '@/strings/en';

export interface FieldError {
  field: string;
  code: string;
  message: string;
}

/** A failed API call, carrying the backend's `meta` (never raw exception text). */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly traceId: string | null;
  readonly fieldErrors: FieldError[];
  readonly retryAfterSeconds: number | null;

  constructor(options: {
    status: number;
    code: string;
    message: string;
    traceId?: string | null;
    fieldErrors?: FieldError[];
    retryAfterSeconds?: number | null;
  }) {
    super(options.message);
    this.name = 'ApiError';
    this.status = options.status;
    this.code = options.code;
    this.traceId = options.traceId ?? null;
    this.fieldErrors = options.fieldErrors ?? [];
    this.retryAfterSeconds = options.retryAfterSeconds ?? null;
  }

  get isNetwork(): boolean {
    return this.status === 0;
  }
}

/** Text to show the user: the backend's fixed message, or a network/limit message. */
export function userMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.isNetwork) return t.errors.network;
    if (error.status === 429) return t.errors.rateLimited(error.retryAfterSeconds ?? 30);
    return error.message || t.errors.generic;
  }
  return t.errors.generic;
}

/** Map `meta.errors` onto form field names (`ex_works_inr`, `rows.4.hs_code`, …). */
export function fieldErrorMap(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError)) return {};
  const map: Record<string, string> = {};
  for (const item of error.fieldErrors) {
    map[item.field] ??= item.message;
  }
  return map;
}
