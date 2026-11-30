import { defineConfig, devices } from '@playwright/test';

/**
 * End-to-end smoke test. Runs against FTA_E2E_BASE_URL (default: the local
 * compose stack in infra/fta/compose.yaml, which uses dev sign-in).
 */
const isCi = Boolean(process.env.CI);

export default defineConfig({
  testDir: './e2e',
  forbidOnly: isCi,
  retries: isCi ? 2 : 0,
  workers: 1,
  timeout: 60_000,
  reporter: isCi ? [['github'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: process.env.FTA_E2E_BASE_URL ?? 'http://localhost:5174',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
});
