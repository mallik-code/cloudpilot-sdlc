import { render } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';

import { createQueryClient, Providers, routes } from '@/App';
import { createDevBackend } from '@/auth/backend';

interface Options {
  signedIn?: boolean;
}

/** Render the real route tree at a URL, with a dev auth backend and fresh cache. */
export function renderApp(url: string, { signedIn = true }: Options = {}) {
  const backend = createDevBackend(null);
  if (signedIn) void backend.signInDev('asha@example.com');
  const queryClient = createQueryClient();
  queryClient.setDefaultOptions({ queries: { retry: false, staleTime: 0 } });
  const router = createMemoryRouter(routes, { initialEntries: [url] });
  const user = userEvent.setup();
  const view = render(
    <Providers queryClient={queryClient} authBackend={backend}>
      <RouterProvider router={router} />
    </Providers>,
  );
  return { ...view, user, router, backend, queryClient };
}
