import { Button, Group, Stack, Text, TextInput } from '@mantine/core';
import { useForm } from '@mantine/form';
import { notifications } from '@mantine/notifications';

import { fieldErrorMap } from '@/api/errors';
import { useMe, useUpdateMe } from '@/api/hooks';
import type { Exporter } from '@/api/types';
import { PageTitle } from '@/components/PageTitle';
import { ErrorState, LoadingState } from '@/components/states';
import { profileSchema, zodValidate, type ProfileFormValues } from '@/lib/schemas';
import { t } from '@/strings/en';

export function ProfilePage() {
  const me = useMe();
  if (me.isPending) return <LoadingState label="Loading your profile…" />;
  if (me.isError) return <ErrorState error={me.error} onRetry={() => void me.refetch()} />;
  return <ProfileForm exporter={me.data} />;
}

function ProfileForm({ exporter }: { exporter: Exporter }) {
  const update = useUpdateMe();
  const form = useForm<ProfileFormValues>({
    initialValues: { name: exporter.name, iec: exporter.iec ?? '' },
    validate: zodValidate(profileSchema),
    validateInputOnBlur: true,
  });
  const submit = form.onSubmit((values) => {
    const parsed = profileSchema.parse(values);
    update.mutate(
      { name: parsed.name, iec: parsed.iec || null },
      {
        onSuccess: () => notifications.show({ message: t.profile.saved, color: 'green' }),
        onError: (error) => form.setErrors(fieldErrorMap(error)),
      },
    );
  });
  return (
    <Stack maw={520}>
      <PageTitle hasErrors={Object.keys(form.errors).length > 0}>{t.profile.title}</PageTitle>
      <Text>{t.profile.intro}</Text>
      <Text size="sm" c="dimmed">
        {exporter.email}
      </Text>
      {update.isError && Object.keys(fieldErrorMap(update.error)).length === 0 && <ErrorState error={update.error} />}
      <form onSubmit={submit} noValidate>
        <Stack>
          <TextInput label={t.profile.name} autoComplete="organization" required {...form.getInputProps('name')} />
          <TextInput label={t.profile.iec} description={t.profile.iecHint} spellCheck={false} maw={240} {...form.getInputProps('iec')} />
          <Group>
            <Button type="submit" loading={update.isPending}>
              {t.profile.save}
            </Button>
          </Group>
        </Stack>
      </form>
    </Stack>
  );
}
