import { Button, Group, Modal, Stack, Stepper, Text, VisuallyHidden } from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom';

import { useDeleteProduct, useProduct } from '@/api/hooks';
import type { Product } from '@/api/types';
import { VerdictBadge } from '@/components/common';
import { PageTitle } from '@/components/PageTitle';
import { ErrorState, LoadingState } from '@/components/states';
import { formatHs, formatInr } from '@/lib/format';
import { t } from '@/strings/en';

import { BomStep } from './BomStep';
import { CheckStep } from './CheckStep';
import { HsStep } from './HsStep';

const STEPS = ['bom', 'hs', 'check'] as const;
type Step = (typeof STEPS)[number];
const STEP_LABELS: Record<Step, string> = { bom: t.workspace.stepBom, hs: t.workspace.stepHs, check: t.workspace.stepCheck };

/** Highest step the product may open: a step unlocks when the previous is done. */
export function unlockedIndex(product: Product): number {
  if (product.bom_line_count === 0) return 0;
  if (!product.confirmed_hs6) return 1;
  return 2;
}

function isStep(value: string | undefined): value is Step {
  return STEPS.includes(value as Step);
}

/** S4: the product workspace with its three-step stepper. */
export function WorkspacePage() {
  const { productId = '', step } = useParams();
  const product = useProduct(productId);
  if (product.isPending) return <LoadingState label="Loading the product…" />;
  if (product.isError) return <ErrorState error={product.error} onRetry={() => void product.refetch()} />;
  const data = product.data;
  const maxIndex = unlockedIndex(data);
  if (!isStep(step)) return <Navigate to={`/products/${productId}/${STEPS[maxIndex] ?? 'bom'}`} replace />;
  const active = STEPS.indexOf(step);
  if (active > maxIndex) return <Navigate to={`/products/${productId}/${STEPS[maxIndex] ?? 'bom'}`} replace />;
  return <Workspace product={data} step={step} active={active} maxIndex={maxIndex} />;
}

interface WorkspaceProps {
  product: Product;
  step: Step;
  active: number;
  maxIndex: number;
}

function Workspace({ product, step, active, maxIndex }: WorkspaceProps) {
  const navigate = useNavigate();
  const go = (target: Step) => void navigate(`/products/${product.product_id}/${target}`);
  return (
    <Stack>
      <ProductHeader product={product} />
      <nav aria-label="Steps">
        <Text size="sm" c="dimmed" mb="xs">
          {t.workspace.stepOf(active + 1, STEPS.length)}: {STEP_LABELS[step]}
        </Text>
        <Stepper
          active={active}
          onStepClick={(index) => {
            const target = STEPS[index];
            if (target && index <= maxIndex) go(target);
          }}
          allowNextStepsSelect={false}
          size="sm"
        >
          {STEPS.map((key, index) => (
            <Stepper.Step
              key={key}
              label={STEP_LABELS[key]}
              aria-current={index === active ? 'step' : undefined}
              allowStepSelect={index <= maxIndex}
              description={
                <VisuallyHidden>{index < maxIndex || (index === 2 && product.next_step === 'done') ? t.workspace.completed : t.workspace.notCompleted}</VisuallyHidden>
              }
            />
          ))}
        </Stepper>
      </nav>
      {step === 'bom' && <BomStep product={product} onContinue={() => go('hs')} />}
      {step === 'hs' && <HsStep product={product} onBack={() => go('bom')} onContinue={() => go('check')} />}
      {step === 'check' && <CheckStep product={product} onBack={() => go('hs')} />}
    </Stack>
  );
}

function ProductHeader({ product }: { product: Product }) {
  const navigate = useNavigate();
  const [opened, { open, close }] = useDisclosure(false);
  const remove = useDeleteProduct(product.product_id);
  return (
    <Stack gap="xs">
      <PageTitle>{product.name}</PageTitle>
      <Group gap="md" wrap="wrap">
        <Text size="sm">HS {formatHs(product.confirmed_hs6)}</Text>
        <Text size="sm">FOB {formatInr(product.fob_inr)}</Text>
        <Text size="sm">Destination: United Kingdom</Text>
        <VerdictBadge verdict={product.latest_verdict} />
      </Group>
      <Group gap="sm">
        <Button component={Link} to={`/products/${product.product_id}/edit`} variant="default" size="xs">
          {t.workspace.edit}
        </Button>
        <Button color="red" variant="subtle" size="xs" onClick={open}>
          {t.productForm.delete}
        </Button>
      </Group>
      <Modal opened={opened} onClose={close} title={t.productForm.deleteConfirmTitle(product.name)} centered>
        <Stack>
          <Text size="sm">{t.productForm.deleteConfirmBody}</Text>
          {remove.isError && <ErrorState error={remove.error} />}
          <Group justify="flex-end">
            <Button variant="default" onClick={close} data-autofocus>
              {t.productForm.cancel}
            </Button>
            <Button
              color="red"
              loading={remove.isPending}
              onClick={() => {
                remove.mutate(undefined, { onSuccess: () => void navigate('/products') });
              }}
            >
              {t.productForm.deleteConfirm}
            </Button>
          </Group>
        </Stack>
      </Modal>
    </Stack>
  );
}
