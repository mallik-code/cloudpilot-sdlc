/**
 * Display formatting. The UI never recomputes the backend's numbers; it only
 * formats the decimal strings the API returns.
 */
const inr = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

/** "125000.00" -> "₹1,25,000.00" (Indian digit grouping). */
export function formatInr(amount: string | number | null | undefined): string {
  if (amount === null || amount === undefined || amount === '') return '—';
  const value = typeof amount === 'number' ? amount : Number(amount);
  return Number.isFinite(value) ? inr.format(value) : '—';
}

/** "620342" -> "6203.42"; leaves other lengths as they are. */
export function formatHs(code: string | null | undefined): string {
  if (!code) return '—';
  if (code.length === 6) return `${code.slice(0, 4)}.${code.slice(4)}`;
  if (code.length === 4) return `${code.slice(0, 2)}.${code.slice(2)}`;
  return code;
}

const dateFormat = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
const dateTimeFormat = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
  timeZoneName: 'short',
});

/** "2026-11-30T10:00:00Z" -> "30 Nov 2026". */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—';
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? '—' : dateFormat.format(date);
}

/** Date and 24-hour time with the time zone, e.g. "30 Nov 2026, 15:30 IST". */
export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? '—' : dateTimeFormat.format(date);
}

export function formatPercent(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return '—';
  return `${Number(value).toFixed(2)}%`;
}

/** A short, quotable reference from a UUID. */
export function shortRef(id: string | null | undefined): string {
  return id ? id.slice(0, 8).toUpperCase() : '—';
}
