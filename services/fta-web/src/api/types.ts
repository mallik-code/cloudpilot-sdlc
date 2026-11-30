import type { components } from './schema';

type Schemas = components['schemas'];

export type Product = Schemas['ProductView'];
export type ProductPage = Schemas['Page_ProductView_'];
export type CreateProduct = Schemas['CreateProductRequest'];
export type UpdateProduct = Schemas['UpdateProductRequest'];
export type BomView = Schemas['BomView'];
export type BomLine = Schemas['BomLineView'];
export type BomLineInput = Schemas['BomLineInput'];
export type BomUploadResult = Schemas['BomUploadResult'];
export type BomRowError = Schemas['BomRowError'];
export type ClassifyResponse = Schemas['ClassifyResponse'];
export type HsCandidate = Schemas['HsCandidateView'];
export type ConfirmHs = Schemas['ConfirmHsRequest'];
export type Assessment = Schemas['Assessment'];
export type AssessmentSummary = Schemas['AssessmentSummary'];
export type AssessmentPage = Schemas['Page_AssessmentSummary_'];
export type MaterialRow = Schemas['MaterialRow'];
export type RuleView = Schemas['RuleView'];
export type DgftPayload = Schemas['DgftPayload'];
export type ExtractResponse = Schemas['ExtractResponse'];
export type ExtractedLine = Schemas['ExtractedLineView'];
export type AskResponse = Schemas['AskResponse'];
export type Exporter = Schemas['ExporterView'];
export type UpdateExporter = Schemas['UpdateExporterRequest'];
export type AuditEvent = Schemas['AuditEventView'];
export type Verdict = Schemas['Verdict'];
