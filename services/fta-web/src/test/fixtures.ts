import type { Assessment, BomUploadResult, ClassifyResponse, Product } from '@/api/types';

export const PRODUCT_ID = '6f1c2a9e-8d4b-4c1e-9a77-2b3c4d5e6f70';
export const ASSESSMENT_ID = '0b7e5f2a-1c3d-4e5f-8a9b-0c1d2e3f4a5b';
export const NOW = '2026-11-30T10:00:00Z';

export function makeProduct(overrides: Partial<Product> = {}): Product {
  return {
    product_id: PRODUCT_ID,
    name: 'Men’s cotton trousers',
    description: 'Men’s woven cotton trousers with zip and buttons',
    declared_hs6: null,
    confirmed_hs6: null,
    hs_source: null,
    hs_confirmed_by: null,
    hs_confirmed_at: null,
    fob_inr: '900.00',
    ex_works_inr: '850.00',
    currency: 'INR',
    destination: 'GB',
    agreement: 'uk-ceta',
    bom_line_count: 0,
    bom_updated_at: null,
    latest_verdict: null,
    latest_assessment_id: null,
    last_checked_at: null,
    created_at: NOW,
    updated_at: NOW,
    next_step: 'bom',
    ...overrides,
  };
}

export const READY_PRODUCT = makeProduct({
  confirmed_hs6: '620342',
  hs_source: 'manual',
  hs_confirmed_by: 'asha@example.com',
  hs_confirmed_at: NOW,
  bom_line_count: 3,
  bom_updated_at: NOW,
  next_step: 'check',
});

export const DRY_RUN_WITH_ERRORS: BomUploadResult = {
  is_saved: false,
  row_count: 2,
  rows: [
    {
      line_no: 1,
      material: 'Cotton fabric',
      hs6: '520942',
      quantity: '1.4',
      value_inr: '410.00',
      origin_country: 'IN',
      supplier: 'Asha Mills',
      origin_evidence: 'received',
      declaration_expiry: null,
    },
  ],
  errors: [
    { row: 2, column: 'hs_code', code: 'FORMAT', message: "Row 2: HS code '6203' must have 6 digits, for example 620342." },
  ],
};

export const SUGGESTION: ClassifyResponse = {
  suggestion_id: '11111111-2222-3333-4444-555555555555',
  candidates: [
    { code: '620342', description: 'Trousers; men’s, of cotton', confidence: 0.62, reason: 'Woven cotton trousers', is_low_confidence: true },
    { code: '610342', description: 'Trousers; men’s, knitted, of cotton', confidence: 0.3, reason: 'Knitted variant', is_low_confidence: true },
  ],
  threshold: 0.7,
  is_low_confidence: true,
  label: 'Suggested by AI, please check',
  model_id: 'fake',
  prompt_version: 'v1',
};

export const ASSESSMENT: Assessment = {
  assessment_id: ASSESSMENT_ID,
  exporter_id: 'dev-x',
  product_id: PRODUCT_ID,
  created_at: NOW,
  created_by: 'asha@example.com',
  as_of: '2026-11-30',
  verdict: 'QUALIFIES',
  explanation: 'The product meets the rule through: CTH; RVC >= 50%.',
  what_would_change: ['Nothing: the result holds on more than one criterion.'],
  product: {
    name: 'Men’s cotton trousers',
    description: 'Woven cotton trousers',
    hs6: '620342',
    fob_inr: '900.00',
    ex_works_inr: '850.00',
    destination: 'GB',
    agreement: 'uk-ceta',
  },
  rule: {
    rule_id: 'UKCETA-62-01',
    agreement: 'uk-ceta',
    hs_from: '6201',
    hs_to: '6217',
    text: 'Change to a heading of Chapter 62 from any other heading; or RVC of not less than 50 percent.',
    criteria_label: '(CTH) or (RVC >= 50%)',
    criteria: { type: 'ANY' },
    source: { document: 'India-UK CETA', annex: 'Annex 3B, Chapter 62', page: null, note: 'UNVERIFIED' },
    rules_version: '2026.11-draft',
    is_verified: false,
    verification_note: 'Illustrative',
  },
  materials: [
    { line_no: 1, material: 'Cotton fabric', hs6: '520942', quantity: '1.4', value_inr: '410.00', origin_country: 'IN', supplier: null, is_originating: true, origin_reason: 'IN, declaration on file', shift: null, shift_detail: null },
    { line_no: 2, material: 'Zip', hs6: '960711', quantity: '1', value_inr: '22.00', origin_country: 'CN', supplier: null, is_originating: false, origin_reason: 'CN is not a party', shift: 'PASS', shift_detail: 'shift satisfied' },
    { line_no: 3, material: 'Buttons', hs6: '960621', quantity: '6', value_inr: '8.00', origin_country: null, supplier: null, is_originating: false, origin_reason: 'origin unknown', shift: 'FAIL', shift_detail: 'no shift' },
  ],
  value_content: { fob_inr: '900.00', vnm_inr: '30.00', rvc_percent: '96.67', min_percent: '50', is_met: true, formula: 'RVC = (FOB - VNM) / FOB x 100' },
  criteria: { kind: 'ANY', label: 'x', outcome: 'PASS', lines: [], children: [] },
  trace: ['product HS 6203.42', 'verdict: QUALIFIES'],
  tolerance_percent: '10',
  rules_version: '2026.11-draft',
  rules_verified: false,
  engine_version: '1.0.0',
  disclaimer: 'Indicative result for expert review. This is not a certificate of origin.',
};

/** Mutable in-memory state for the mock API. */
export const db: { products: Product[] } = { products: [] };

export function resetDb(): void {
  db.products = [];
}
