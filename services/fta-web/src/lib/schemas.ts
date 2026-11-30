import { z } from 'zod';

/**
 * Client-side checks that mirror the backend's request models. The server
 * still validates everything; these only give faster, clearer feedback.
 * Messages follow the UX rules: an instruction for empty fields, a
 * description for wrong values.
 */
const money = (label: string) =>
  z
    .string()
    .trim()
    .min(1, `Enter the ${label}`)
    .regex(/^\d{1,12}(\.\d{1,2})?$/, `${label[0]?.toUpperCase() ?? ''}${label.slice(1)} must be a number with up to 2 decimal places, for example 900.00`)
    .refine((value) => Number(value) > 0, `${label[0]?.toUpperCase() ?? ''}${label.slice(1)} must be more than 0`);

export const hs6Schema = z
  .string()
  .trim()
  .transform((value) => value.replace(/[.\s]/g, ''))
  .pipe(z.string().regex(/^\d{6}$/, 'HS code must have 6 digits, for example 620342'));

export const productSchema = z
  .object({
    name: z.string().trim().min(1, 'Enter the product name').max(200, 'Product name must be 200 characters or fewer'),
    description: z
      .string()
      .trim()
      .min(3, 'Enter a description of at least 3 characters')
      .max(500, 'Description must be 500 characters or fewer'),
    declared_hs6: z.union([z.literal(''), hs6Schema]),
    fob_inr: money('FOB value'),
    ex_works_inr: money('ex-works value'),
  })
  .refine((value) => Number(value.ex_works_inr) <= Number(value.fob_inr), {
    path: ['ex_works_inr'],
    error: 'Ex-works value must not be more than the FOB value',
  });

export type ProductFormValues = z.input<typeof productSchema>;

export const profileSchema = z.object({
  name: z.string().trim().min(1, 'Enter your business name').max(200, 'Business name must be 200 characters or fewer'),
  iec: z.union([
    z.literal(''),
    z
      .string()
      .trim()
      .toUpperCase()
      .regex(/^[A-Z0-9]{10}$/, 'IEC must be 10 letters or digits, for example ABCDE1234F'),
  ]),
});

export type ProfileFormValues = z.input<typeof profileSchema>;

export const askSchema = z.object({
  question: z
    .string()
    .trim()
    .min(5, 'Enter a question of at least 5 characters')
    .max(1000, 'Question must be 1,000 characters or fewer'),
});

/** Adapt a Zod schema to Mantine's `validate` function contract. */
export function zodValidate<T>(schema: z.ZodType<unknown, T>) {
  return (values: T): Record<string, string> => {
    const result = schema.safeParse(values);
    if (result.success) return {};
    const errors: Record<string, string> = {};
    for (const issue of result.error.issues) {
      const key = issue.path.join('.');
      errors[key] ??= issue.message;
    }
    return errors;
  };
}
