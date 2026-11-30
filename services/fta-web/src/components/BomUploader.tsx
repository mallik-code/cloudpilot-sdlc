import { Alert, Button, Group, Stack, Text } from '@mantine/core';
import { Dropzone } from '@mantine/dropzone';
import { notifications } from '@mantine/notifications';
import { IconCircleCheck, IconFileSpreadsheet, IconUpload } from '@tabler/icons-react';
import { useRef, useState } from 'react';

import { useUploadBom } from '@/api/hooks';
import type { BomUploadResult } from '@/api/types';
import { t } from '@/strings/en';

import { BomPreviewTable } from './BomPreviewTable';
import { ErrorState } from './states';

const ACCEPT = {
  'text/csv': ['.csv'],
  'application/vnd.ms-excel': ['.csv'],
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'],
};
const MAX_BYTES = 10 * 1024 * 1024;

/** Choose a file, preview it with the backend's row errors, then upload (S4a). */
export function BomUploader({ productId, onSaved }: { productId: string; onSaved: () => void }) {
  const openRef = useRef<() => void>(null);
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<BomUploadResult | null>(null);
  const check = useUploadBom(productId);
  const save = useUploadBom(productId);

  const choose = (files: File[]) => {
    const chosen = files[0];
    if (!chosen) return;
    setFile(chosen);
    setPreview(null);
    save.reset();
    check.mutate(
      { file: chosen, dryRun: true },
      {
        onSuccess: setPreview,
      },
    );
  };

  const upload = () => {
    if (!file) return;
    save.mutate(
      { file, dryRun: false },
      {
        onSuccess: () => {
          notifications.show({ message: t.bom.saved, color: 'green' });
          setFile(null);
          setPreview(null);
          onSaved();
        },
      },
    );
  };

  const errorCount = preview?.errors.length ?? 0;
  const canUpload = preview !== null && errorCount === 0 && preview.rows.length > 0;

  return (
    <Stack gap="md">
      <Dropzone
        openRef={openRef}
        onDrop={choose}
        accept={ACCEPT}
        maxSize={MAX_BYTES}
        multiple={false}
        activateOnClick={false}
        // Classic <input type="file"> picker: works in every browser and with automation.
        useFsAccessApi={false}
        loading={check.isPending}
        aria-label={t.bom.drop}
      >
        <Group justify="center" gap="md" mih={96} style={{ pointerEvents: 'none' }}>
          <IconFileSpreadsheet size={36} aria-hidden />
          <Stack gap={4}>
            <Text>{t.bom.drop}</Text>
            <Text size="sm" c="dimmed">
              {file ? file.name : '.csv or .xlsx, up to 10 MB'}
            </Text>
          </Stack>
        </Group>
      </Dropzone>
      <Group>
        <Button variant="default" leftSection={<IconUpload size={16} aria-hidden />} onClick={() => openRef.current?.()}>
          {t.bom.choose}
        </Button>
        <Button component="a" variant="subtle" href="/bom-template.csv" download>
          {t.bom.template}
        </Button>
      </Group>

      <div role="status" aria-live="polite">
        {check.isPending && <Text>{t.bom.checking}</Text>}
        {preview && errorCount === 0 && (
          <Alert color="green" variant="light" icon={<IconCircleCheck aria-hidden />} role="note">
            {t.bom.allGood(preview.rows.length)}
          </Alert>
        )}
      </div>
      {check.isError && <ErrorState error={check.error} />}
      {preview && errorCount > 0 && (
        <Alert color="red" variant="light" role="alert" title={t.bom.rowsWithErrors(errorCount)}>
          {t.bom.uploadDisabledReason}
        </Alert>
      )}
      {preview && <BomPreviewTable rows={preview.rows} errors={preview.errors} caption={t.bom.previewCaption} />}

      {save.isError && <ErrorState error={save.error} />}
      {preview && (
        <Group>
          <Button onClick={upload} disabled={!canUpload} loading={save.isPending} aria-busy={save.isPending}>
            {save.isPending ? t.bom.uploading : t.bom.upload}
          </Button>
        </Group>
      )}
    </Stack>
  );
}
