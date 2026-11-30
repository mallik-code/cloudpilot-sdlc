/** One label map per enum; unknown values fall back to a humanised code. */
export type VerdictCode = 'QUALIFIES' | 'DOES_NOT_QUALIFY' | 'INSUFFICIENT_EVIDENCE';
export type NextStep = 'bom' | 'hs' | 'check' | 'done';

export const VERDICT_LABELS: Record<VerdictCode, string> = {
  QUALIFIES: 'Qualifies',
  DOES_NOT_QUALIFY: 'Does not qualify',
  INSUFFICIENT_EVIDENCE: 'Needs evidence',
};

export const VERDICT_HEADLINES: Record<VerdictCode, string> = {
  QUALIFIES: 'Made in India by the agreement’s rules',
  DOES_NOT_QUALIFY: 'Does not meet the agreement’s rules',
  INSUFFICIENT_EVIDENCE: 'Evidence is missing to decide',
};

export const VERDICT_COLORS: Record<VerdictCode, string> = {
  QUALIFIES: 'green',
  DOES_NOT_QUALIFY: 'red',
  INSUFFICIENT_EVIDENCE: 'yellow',
};

export const NEXT_STEP_LABELS: Record<NextStep, string> = {
  bom: 'Upload materials',
  hs: 'Confirm HS code',
  check: 'Run check',
  done: 'Done',
};

export const EVIDENCE_LABELS: Record<string, string> = {
  none: 'No declaration',
  requested: 'Declaration requested',
  received: 'Declaration on file',
};

export const SHIFT_LABELS: Record<string, string> = {
  PASS: 'Pass',
  FAIL: 'Fail',
  UNKNOWN: 'Unknown',
};

export function humanise(code: string): string {
  const text = code.replace(/[_-]+/g, ' ').toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function labelFor(map: Record<string, string>, code: string | null | undefined): string {
  if (!code) return '—';
  const label = map[code];
  if (label === undefined) {
    console.warn('Unmapped label', code);
    return humanise(code);
  }
  return label;
}

/** Plain-English tooltips for the jargon (UX rule: every term explained). */
export const GLOSSARY = {
  hs: 'Harmonized System code: the 6-digit customs classification of a product.',
  fob: 'Free on board: the product’s value loaded on the ship, including transport to the port.',
  exWorks: 'Ex-works: the product’s value at your factory gate.',
  rvc: 'Regional value content: the share of the product’s value that does not come from non-originating materials.',
  vnm: 'Value of non-originating materials.',
  cth: 'Change of tariff heading: each non-originating material must have a different 4-digit heading from the product.',
  ctsh: 'Change of tariff subheading: a different 6-digit subheading.',
  cc: 'Change of chapter: a different 2-digit chapter.',
  originating: 'Counts as made in India or the UK, with a supplier declaration on file.',
} as const;
