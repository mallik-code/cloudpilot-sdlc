import { Anchor, AppShell, Badge, Burger, Button, Container, Group, Stack, Text } from '@mantine/core';
import { useDisclosure } from '@mantine/hooks';
import { ErrorBoundary } from 'react-error-boundary';
import { NavLink, Outlet, useLocation } from 'react-router-dom';

import { useAuth } from '@/auth/AuthProvider';
import { config } from '@/config';
import { t } from '@/strings/en';

import { ErrorState } from './states';

const LINKS = [
  { to: '/products', label: t.nav.products },
  { to: '/ask', label: t.nav.ask },
  { to: '/profile', label: t.nav.profile },
];

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <>
      {LINKS.map((link) => (
        <Anchor
          key={link.to}
          component={NavLink}
          to={link.to}
          onClick={onNavigate}
          fw={500}
          style={({ isActive }: { isActive: boolean }) => ({ textDecoration: isActive ? 'underline' : 'none' })}
        >
          {link.label}
        </Anchor>
      ))}
    </>
  );
}

export function AppLayout() {
  const [opened, { toggle, close }] = useDisclosure(false);
  const { user, signOut } = useAuth();
  const location = useLocation();
  return (
    <AppShell header={{ height: 60 }} navbar={{ width: 240, breakpoint: 'sm', collapsed: { desktop: true, mobile: !opened } }} padding="md">
      <a href="#main" className="skip-link">
        {t.skipToContent}
      </a>
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between" wrap="nowrap">
          <Group gap="sm" wrap="nowrap">
            <Burger opened={opened} onClick={toggle} hiddenFrom="sm" size="sm" aria-label="Open navigation" />
            <Anchor component={NavLink} to="/products" fw={700} c="inherit" underline="never">
              {t.appName}
            </Anchor>
            {config.environment !== 'prod' && (
              <Badge variant="outline" color="gray" size="sm" visibleFrom="xs">
                {config.environment}
              </Badge>
            )}
          </Group>
          <Group component="nav" aria-label="Main" gap="lg" visibleFrom="sm">
            <NavLinks />
          </Group>
          <Group gap="sm" wrap="nowrap" visibleFrom="sm">
            <Text size="sm" c="dimmed" truncate maw={200}>
              {user?.email}
            </Text>
            <Button variant="default" size="xs" onClick={() => void signOut()}>
              {t.nav.signOut}
            </Button>
          </Group>
        </Group>
      </AppShell.Header>
      <AppShell.Navbar p="md" component="nav" aria-label="Menu">
        {/* Rendered only while open, so hidden links never take keyboard focus. */}
        {opened && (
          <Stack>
            <NavLinks onNavigate={close} />
            <Button variant="default" onClick={() => void signOut()}>
              {t.nav.signOut}
            </Button>
          </Stack>
        )}
      </AppShell.Navbar>
      <AppShell.Main id="main">
        <Container size="lg" px={0}>
          <ErrorBoundary FallbackComponent={({ error, resetErrorBoundary }) => <ErrorState error={error} onRetry={resetErrorBoundary} />} resetKeys={[location.pathname]}>
            <Outlet />
          </ErrorBoundary>
        </Container>
      </AppShell.Main>
    </AppShell>
  );
}
