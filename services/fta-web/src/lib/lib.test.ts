import { describe, expect, it, vi } from 'vitest';

import { loadConfig } from '@/config';

import { formatDate, formatHs, formatInr, formatPercent, shortRef } from './format';
import { humanise, labelFor, VERDICT_LABELS } from './labels';
import { askSchema, hs6Schema, productSchema, profileSchema, zodValidate } from './schemas';

describe('format', () => {
  it('formats rupees with Indian grouping and two decimals', () => {
    expect(formatInr('125000')).toBe('₹1,25,000.00');
    expect(formatInr('0.5')).toBe('₹0.50');
    expect(formatInr(null)).toBe('—');
    expect(formatInr('abc')).toBe('—');
  });

  it('formats HS codes, dates, percentages and references', () => {
    expect(formatHs('620342')).toBe('6203.42');
    expect(formatHs('6203')).toBe('62.03');
    expect(formatHs(null)).toBe('—');
    expect(formatDate('2026-11-30T10:00:00Z')).toBe('30 Nov 2026');
    expect(formatDate('nope')).toBe('—');
    expect(formatPercent('96.666')).toBe('96.67%');
    expect(shortRef('7f3a9c2e-0000')).toBe('7F3A9C2E');
  });
});

describe('labels', () => {
  it('maps known codes and humanises unknown ones with a warning', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => undefined);
    expect(labelFor(VERDICT_LABELS, 'QUALIFIES')).toBe('Qualifies');
    expect(labelFor(VERDICT_LABELS, 'NEW_STATE')).toBe('New state');
    expect(warn).toHaveBeenCalledOnce();
    expect(humanise('some-code')).toBe('Some code');
    expect(labelFor(VERDICT_LABELS, null)).toBe('—');
  });
});

describe('schemas', () => {
  const valid = { name: 'Trousers', description: 'Cotton trousers', declared_hs6: '', fob_inr: '900', ex_works_inr: '850' };
  const validate = zodValidate(productSchema);

  it('accepts a valid product and normalises a dotted HS code', () => {
    expect(validate(valid)).toEqual({});
    expect(hs6Schema.parse('6203.42')).toBe('620342');
  });

  it('gives an instruction for empty fields and a description for wrong ones', () => {
    const errors = validate({ ...valid, name: '', fob_inr: '-5', ex_works_inr: '1.234', declared_hs6: '6203' });
    expect(errors.name).toBe('Enter the product name');
    expect(errors.fob_inr).toMatch(/must be a number/);
    expect(errors.ex_works_inr).toMatch(/up to 2 decimal places/);
    expect(errors.declared_hs6).toBe('HS code must have 6 digits, for example 620342');
  });

  it('rejects ex-works above FOB on the ex-works field', () => {
    expect(validate({ ...valid, ex_works_inr: '1000' }).ex_works_inr).toBe('Ex-works value must not be more than the FOB value');
  });

  it('validates the profile and question forms', () => {
    expect(zodValidate(profileSchema)({ name: 'Asha', iec: 'abc' }).iec).toMatch(/10 letters or digits/);
    expect(zodValidate(profileSchema)({ name: 'Asha', iec: 'abcde1234f' })).toEqual({});
    expect(askSchema.safeParse({ question: 'hi' }).success).toBe(false);
  });
});

describe('config', () => {
  it('fills defaults, trims the API URL and reads string booleans', () => {
    const loaded = loadConfig({ apiBaseUrl: 'https://api.example/', authMode: 'identity_platform', googleSignIn: 'true' as unknown as boolean });
    expect(loaded.apiBaseUrl).toBe('https://api.example');
    expect(loaded.authMode).toBe('identity_platform');
    expect(loaded.googleSignIn).toBe(true);
    expect(loadConfig({ authMode: 'other' as 'dev' }).authMode).toBe('dev');
  });
});
