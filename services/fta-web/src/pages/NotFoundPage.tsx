import { Button, Stack, Text } from '@mantine/core';
import { Link } from 'react-router-dom';

import { PageTitle } from '@/components/PageTitle';
import { t } from '@/strings/en';

export function NotFoundPage() {
  return (
    <Stack align="flex-start">
      <PageTitle>Page not found</PageTitle>
      <Text>{t.errors.notFound}</Text>
      <Button component={Link} to="/products">
        {t.errors.goHome}
      </Button>
    </Stack>
  );
}
