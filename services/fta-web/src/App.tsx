import { MantineProvider, createTheme } from '@mantine/core';
import { Notifications } from '@mantine/notifications';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { lazy, Suspense, type ComponentType, type ReactNode } from 'react';
import { createBrowserRouter, Navigate, RouterProvider, type RouteObject } from 'react-router-dom';

import { ApiError } from '@/api/errors';
import { AuthProvider } from '@/auth/AuthProvider';
import type { AuthBackend } from '@/auth/backend';
import { ProtectedRoute } from '@/auth/ProtectedRoute';
import { AppLayout } from '@/components/AppLayout';
import { LoadingState } from '@/components/states';
import { LoginPage } from '@/pages/LoginPage';
import { NotFoundPage } from '@/pages/NotFoundPage';

const RELOAD_FLAG = 'fta.chunkReload';

/** Lazy route that reloads once if a deploy replaced the hashed chunks. */
function lazyPage(load: () => Promise<{ default: ComponentType }>) {
  return lazy(() =>
    load()
      .then((module) => {
        sessionStorage.removeItem(RELOAD_FLAG);
        return module;
      })
      .catch((error: unknown) => {
        if (!sessionStorage.getItem(RELOAD_FLAG)) {
          sessionStorage.setItem(RELOAD_FLAG, '1');
          window.location.reload();
        }
        throw error;
      }),
  );
}

const ProductsPage = lazyPage(() => import('@/pages/ProductsPage').then((m) => ({ default: m.ProductsPage })));
const ProductFormPage = lazyPage(() => import('@/pages/ProductFormPage').then((m) => ({ default: m.ProductFormPage })));
const WorkspacePage = lazyPage(() => import('@/pages/workspace/WorkspacePage').then((m) => ({ default: m.WorkspacePage })));
const AssessmentPage = lazyPage(() => import('@/pages/AssessmentPage').then((m) => ({ default: m.AssessmentPage })));
const AskPage = lazyPage(() => import('@/pages/AskPage').then((m) => ({ default: m.AskPage })));
const ProfilePage = lazyPage(() => import('@/pages/ProfilePage').then((m) => ({ default: m.ProfilePage })));

function page(element: ReactNode) {
  return <Suspense fallback={<LoadingState label="Loading…" />}>{element}</Suspense>;
}

export const routes: RouteObject[] = [
  { path: '/login', element: <LoginPage /> },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <Navigate to="/products" replace /> },
          { path: '/products', element: page(<ProductsPage />) },
          { path: '/products/new', element: page(<ProductFormPage />) },
          { path: '/products/:productId/edit', element: page(<ProductFormPage />) },
          { path: '/products/:productId/:step?', element: page(<WorkspacePage />) },
          { path: '/assessments/:assessmentId', element: page(<AssessmentPage />) },
          { path: '/ask', element: page(<AskPage />) },
          { path: '/profile', element: page(<ProfilePage />) },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
];

export const theme = createTheme({
  primaryColor: 'blue',
  primaryShade: { light: 8, dark: 5 },
  defaultRadius: 'sm',
  focusRing: 'auto',
  fontSizes: { xs: '0.8125rem', sm: '0.875rem', md: '1rem' },
  // Optional fields say "(optional)"; required ones carry no asterisk (mark the minority).
  components: {
    TextInput: { defaultProps: { withAsterisk: false } },
    Textarea: { defaultProps: { withAsterisk: false } },
  },
});

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        refetchOnWindowFocus: false,
        // Retry only network failures and 5xx; a 4xx will not fix itself.
        retry: (count, error) => count < 2 && error instanceof ApiError && (error.isNetwork || error.status >= 500),
      },
      mutations: { retry: false },
    },
  });
}

interface ProvidersProps {
  children: ReactNode;
  queryClient: QueryClient;
  authBackend?: AuthBackend;
}

export function Providers({ children, queryClient, authBackend }: ProvidersProps) {
  return (
    <MantineProvider theme={theme} defaultColorScheme="light">
      <Notifications position="top-right" limit={3} />
      <QueryClientProvider client={queryClient}>
        <AuthProvider {...(authBackend ? { backend: authBackend } : {})}>{children}</AuthProvider>
      </QueryClientProvider>
    </MantineProvider>
  );
}

const router = createBrowserRouter(routes);
const queryClient = createQueryClient();

export function App() {
  return (
    <Providers queryClient={queryClient}>
      <RouterProvider router={router} />
    </Providers>
  );
}
