import { render } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';

import { createQueryClient, Providers, routes } from '@/App';
import type { AuthBackend } from '@/auth/backend';

/** Render the route tree with a caller-supplied auth backend. */
export function renderWithBackend(url: string, backend: AuthBackend) {
  const queryClient = createQueryClient();
  const router = createMemoryRouter(routes, { initialEntries: [url] });
  const user = userEvent.setup();
  const view = render(
    <Providers queryClient={queryClient} authBackend={backend}>
      <RouterProvider router={router} />
    </Providers>,
  );
  return { ...view, user, router };
}
