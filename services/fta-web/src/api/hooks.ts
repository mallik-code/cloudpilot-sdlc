import {
  keepPreviousData,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query';

import { api, newTraceId, unwrap } from './client';
import type {
  AskResponse,
  BomLineInput,
  ClassifyResponse,
  ConfirmHs,
  CreateProduct,
  UpdateExporter,
  UpdateProduct,
} from './types';

/** Query keys in one place so invalidation stays consistent. */
export const keys = {
  me: ['me'] as const,
  products: ['products'] as const,
  product: (id: string) => ['products', id] as const,
  bom: (id: string) => ['products', id, 'bom'] as const,
  assessments: (id: string) => ['products', id, 'assessments'] as const,
  audit: (id: string) => ['products', id, 'audit'] as const,
  assessment: (id: string) => ['assessments', id] as const,
  rule: (hs6: string) => ['rules', 'uk-ceta', hs6] as const,
};

const PAGE_SIZE = 20;

export function useMe() {
  return useQuery({ queryKey: keys.me, queryFn: () => unwrap(api.GET('/v1/me')) });
}

export function useUpdateMe() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: UpdateExporter) => unwrap(api.PATCH('/v1/me', { body })),
    onSuccess: (data) => client.setQueryData(keys.me, data),
  });
}

export function useProducts() {
  return useInfiniteQuery({
    queryKey: keys.products,
    initialPageParam: null as string | null,
    queryFn: ({ pageParam }) =>
      unwrap(
        api.GET('/v1/products', {
          params: { query: { limit: PAGE_SIZE, ...(pageParam ? { cursor: pageParam } : {}) } },
        }),
      ),
    getNextPageParam: (page) => page.next_cursor ?? null,
  });
}

export function useProduct(productId: string) {
  return useQuery({
    queryKey: keys.product(productId),
    queryFn: () => unwrap(api.GET('/v1/products/{product_id}', { params: { path: { product_id: productId } } })),
  });
}

export function useCreateProduct() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateProduct) => unwrap(api.POST('/v1/products', { body })),
    onSuccess: (product) => {
      client.setQueryData(keys.product(product.product_id), product);
      return client.invalidateQueries({ queryKey: keys.products, exact: true });
    },
  });
}

export function useUpdateProduct(productId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: UpdateProduct) =>
      unwrap(api.PATCH('/v1/products/{product_id}', { params: { path: { product_id: productId } }, body })),
    onSuccess: (product) => {
      client.setQueryData(keys.product(productId), product);
      return client.invalidateQueries({ queryKey: keys.products, exact: true });
    },
  });
}

export function useDeleteProduct(productId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const result = await api.DELETE('/v1/products/{product_id}', {
        params: { path: { product_id: productId } },
      });
      if (!result.response.ok) await unwrap(Promise.resolve({ ...result, data: undefined }));
    },
    onSuccess: () => {
      client.removeQueries({ queryKey: keys.product(productId) });
      return client.invalidateQueries({ queryKey: keys.products, exact: true });
    },
  });
}

export function useBom(productId: string) {
  return useQuery({
    queryKey: keys.bom(productId),
    queryFn: () => unwrap(api.GET('/v1/products/{product_id}/bom', { params: { path: { product_id: productId } } })),
  });
}

function bomForm(file: File): FormData {
  const form = new FormData();
  form.append('file', file);
  return form;
}

/** Validate (dry run) or save a BOM file. */
export function useUploadBom(productId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ file, dryRun }: { file: File; dryRun: boolean }) =>
      unwrap(
        api.POST('/v1/products/{product_id}/bom', {
          params: { path: { product_id: productId }, query: { dry_run: dryRun } },
          // openapi-fetch sends FormData as-is; the browser sets the multipart boundary.
          body: bomForm(file) as unknown as { file: string },
          bodySerializer: (body) => body as unknown as FormData,
        }),
      ),
    onSuccess: (result) => {
      if (!result.is_saved) return;
      return Promise.all([
        client.invalidateQueries({ queryKey: keys.bom(productId) }),
        client.invalidateQueries({ queryKey: keys.product(productId), exact: true }),
        client.invalidateQueries({ queryKey: keys.products, exact: true }),
      ]);
    },
  });
}

export function useReplaceBom(productId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (lines: BomLineInput[]) =>
      unwrap(api.PUT('/v1/products/{product_id}/bom', { params: { path: { product_id: productId } }, body: { lines } })),
    onSuccess: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: keys.bom(productId) }),
        client.invalidateQueries({ queryKey: keys.product(productId), exact: true }),
      ]),
  });
}

export function useClassify() {
  return useMutation({
    mutationFn: (body: { description: string; product_id?: string }): Promise<ClassifyResponse> =>
      unwrap(api.POST('/v1/classify', { body })),
  });
}

export function useConfirmHs(productId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: ConfirmHs) =>
      unwrap(api.PUT('/v1/products/{product_id}/hs', { params: { path: { product_id: productId } }, body })),
    onSuccess: (product) => {
      client.setQueryData(keys.product(productId), product);
      return client.invalidateQueries({ queryKey: keys.products, exact: true });
    },
  });
}

export function useRule(hs6: string | null | undefined) {
  return useQuery({
    queryKey: keys.rule(hs6 ?? ''),
    enabled: Boolean(hs6),
    staleTime: Infinity,
    retry: false,
    queryFn: () =>
      unwrap(api.GET('/v1/rules/{agreement}/{hs6}', { params: { path: { agreement: 'uk-ceta', hs6: hs6 ?? '' } } })),
  });
}

export function useAssessments(productId: string) {
  return useQuery({
    queryKey: keys.assessments(productId),
    placeholderData: keepPreviousData,
    queryFn: () =>
      unwrap(
        api.GET('/v1/products/{product_id}/assessments', {
          params: { path: { product_id: productId }, query: { limit: 50 } },
        }),
      ),
  });
}

/** Run the origin check. One Idempotency-Key per click, reused on automatic retries. */
export function useRunAssessment(productId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (idempotencyKey: string) =>
      unwrap(
        api.POST('/v1/products/{product_id}/assessments', {
          params: { path: { product_id: productId }, header: { 'Idempotency-Key': idempotencyKey } },
        }),
      ),
    retry: (count, error) => count < 2 && error instanceof Error && error.name === 'ApiError' && (error as { status?: number }).status === 0,
    onSuccess: (assessment) => {
      client.setQueryData(keys.assessment(assessment.assessment_id), assessment);
      return Promise.all([
        client.invalidateQueries({ queryKey: keys.assessments(productId) }),
        client.invalidateQueries({ queryKey: keys.product(productId), exact: true }),
        client.invalidateQueries({ queryKey: keys.products, exact: true }),
        client.invalidateQueries({ queryKey: keys.audit(productId) }),
      ]);
    },
  });
}

export function newIdempotencyKey(): string {
  return newTraceId();
}

export function useAssessment(assessmentId: string) {
  return useQuery({
    queryKey: keys.assessment(assessmentId),
    staleTime: Infinity, // assessments are immutable
    queryFn: () =>
      unwrap(api.GET('/v1/assessments/{assessment_id}', { params: { path: { assessment_id: assessmentId } } })),
  });
}

export function useDgftPayload() {
  return useMutation({
    mutationFn: (assessmentId: string) =>
      unwrap(
        api.GET('/v1/assessments/{assessment_id}/dgft-payload', {
          params: { path: { assessment_id: assessmentId } },
        }),
      ),
  });
}

export function useAuditEvents(productId: string) {
  return useQuery({
    queryKey: keys.audit(productId),
    queryFn: () =>
      unwrap(api.GET('/v1/products/{product_id}/audit-events', { params: { path: { product_id: productId } } })),
  });
}

export function useExtract() {
  return useMutation({
    mutationFn: (file: File) =>
      unwrap(
        api.POST('/v1/extract', {
          body: bomForm(file) as unknown as { file: string },
          bodySerializer: (body) => body as unknown as FormData,
        }),
      ),
  });
}

export function useAsk() {
  return useMutation({
    mutationFn: (question: string): Promise<AskResponse> => unwrap(api.POST('/v1/ask', { body: { question } })),
  });
}
