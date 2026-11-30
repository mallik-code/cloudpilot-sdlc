import { Alert, Anchor, Button, Group, List, Stack, Text, TextInput, Textarea } from '@mantine/core';
import { useForm } from '@mantine/form';
import { notifications } from '@mantine/notifications';
import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';

import { fieldErrorMap } from '@/api/errors';
import { useCreateProduct, useProduct, useUpdateProduct } from '@/api/hooks';
import type { Product } from '@/api/types';
import { PageTitle } from '@/components/PageTitle';
import { ErrorState, LoadingState } from '@/components/states';
import { productSchema, zodValidate, type ProductFormValues } from '@/lib/schemas';
import { t } from '@/strings/en';

const FIELD_LABELS: Record<keyof ProductFormValues, string> = {
  name: t.productForm.name,
  description: t.productForm.description,
  declared_hs6: t.productForm.declaredHs,
  fob_inr: t.productForm.fob,
  ex_works_inr: t.productForm.exWorks,
};

function initialValues(product?: Product): ProductFormValues {
  return {
    name: product?.name ?? '',
    description: product?.description ?? '',
    declared_hs6: product?.declared_hs6 ?? '',
    fob_inr: product?.fob_inr ?? '',
    ex_works_inr: product?.ex_works_inr ?? '',
  };
}

/** S3: create or edit a product (UI-2). */
export function ProductFormPage() {
  const { productId } = useParams();
  const existing = useProduct(productId ?? '');
  if (productId && existing.isPending) return <LoadingState label="Loading the product…" />;
  if (productId && existing.isError) return <ErrorState error={existing.error} onRetry={() => void existing.refetch()} />;
  return <ProductForm product={productId ? existing.data : undefined} />;
}

function ProductForm({ product }: { product?: Product }) {
  const navigate = useNavigate();
  const create = useCreateProduct();
  const update = useUpdateProduct(product?.product_id ?? '');
  const mutation = product ? update : create;
  const summaryRef = useRef<HTMLDivElement>(null);
  // Counts failed submits; focus moves to the summary only when one happens,
  // never while the user is typing.
  const [failedSubmits, setFailedSubmits] = useState(0);
  const form = useForm<ProductFormValues>({
    mode: 'controlled',
    initialValues: initialValues(product),
    validate: zodValidate(productSchema),
    validateInputOnBlur: true,
  });
  const errors = Object.entries(form.errors).filter(([, message]) => Boolean(message));

  useEffect(() => {
    if (failedSubmits > 0) summaryRef.current?.focus();
  }, [failedSubmits]);

  const submit = form.onSubmit(
    (values) => {
      const parsed = productSchema.parse(values);
      const body = { ...parsed, declared_hs6: parsed.declared_hs6 || null };
      const callbacks = {
        onSuccess: (saved: Product) => {
          if (!product) notifications.show({ message: t.productForm.created, color: 'green' });
          void navigate(product ? `/products/${saved.product_id}` : `/products/${saved.product_id}/bom`);
        },
        onError: (error: unknown) => {
          const serverErrors = fieldErrorMap(error);
          if (Object.keys(serverErrors).length > 0) {
            form.setErrors(serverErrors);
            setFailedSubmits((count) => count + 1);
          }
        },
      };
      if (product) update.mutate(body, callbacks);
      else create.mutate(body, callbacks);
    },
    () => {
      setFailedSubmits((count) => count + 1);
    },
  );

  const title = product ? t.productForm.editTitle : t.productForm.createTitle;
  return (
    <Stack maw={640}>
      <PageTitle hasErrors={errors.length > 0}>{title}</PageTitle>
      {failedSubmits > 0 && errors.length > 0 && (
        <Alert ref={summaryRef} tabIndex={-1} color="red" variant="light" title={t.productForm.errorSummary} role="alert">
          <List size="sm">
            {errors.map(([field, message]) => (
              <List.Item key={field}>
                <Anchor href={`#field-${field}`} onClick={(event) => {
                  event.preventDefault();
                  document.getElementById(`field-${field}`)?.focus();
                }}>
                  {typeof message === 'string' ? message : ''}
                </Anchor>
              </List.Item>
            ))}
          </List>
        </Alert>
      )}
      {mutation.isError && Object.keys(fieldErrorMap(mutation.error)).length === 0 && <ErrorState error={mutation.error} />}
      <form onSubmit={submit} noValidate>
        <Stack gap="md">
          <TextInput id="field-name" label={FIELD_LABELS.name} description={t.productForm.nameHint} autoComplete="off" required {...form.getInputProps('name')} />
          <Textarea id="field-description" label={FIELD_LABELS.description} description={t.productForm.descriptionHint} autosize minRows={3} required {...form.getInputProps('description')} />
          <TextInput
            id="field-declared_hs6"
            label={FIELD_LABELS.declared_hs6}
            description={t.productForm.declaredHsHint}
            inputMode="numeric"
            spellCheck={false}
            maw={220}
            {...form.getInputProps('declared_hs6')}
          />
          <TextInput id="field-fob_inr" label={FIELD_LABELS.fob_inr} description={t.productForm.fobHint} inputMode="decimal" leftSection="₹" maw={260} required {...form.getInputProps('fob_inr')} />
          <TextInput id="field-ex_works_inr" label={FIELD_LABELS.ex_works_inr} description={t.productForm.exWorksHint} inputMode="decimal" leftSection="₹" maw={260} required {...form.getInputProps('ex_works_inr')} />
          <div>
            <Text size="sm" fw={500}>
              {t.productForm.destination}
            </Text>
            <Text>{t.productForm.destinationValue}</Text>
          </div>
          <Group>
            <Button type="submit" loading={mutation.isPending} aria-busy={mutation.isPending}>
              {mutation.isPending ? t.productForm.saving : product ? t.productForm.save : t.productForm.create}
            </Button>
            <Button component={Link} to={product ? `/products/${product.product_id}` : '/products'} variant="subtle">
              {t.productForm.cancel}
            </Button>
          </Group>
        </Stack>
      </form>
    </Stack>
  );
}
