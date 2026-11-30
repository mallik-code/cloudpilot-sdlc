import { expect, test } from '@playwright/test';

import { LoginPage, ProductFormPage, WorkspacePage } from './pages';

const BOM = [
  'material,hs_code,quantity,value_inr,origin_country,supplier,origin_evidence',
  'Cotton fabric,520942,1.4,410.00,IN,Asha Mills,yes',
  'Zip,960711,1,22.00,CN,ZipCo,no',
  'Buttons,960621,6,8.00,,,no',
].join('\n');

test('a first-time exporter completes the six steps and downloads the worksheet', async ({ page }) => {
  await new LoginPage(page).signInAsTestExporter(`e2e-${Date.now()}@example.com`);
  await new ProductFormPage(page).create("Men's cotton trousers");

  const workspace = new WorkspacePage(page);
  await workspace.uploadBom(BOM);
  await workspace.confirmHs('620342');
  await workspace.runCheck();

  await expect(page.getByRole('heading', { name: 'QUALIFIES (indicative)' })).toBeVisible();
  await expect(page.getByText('96.67%', { exact: true })).toBeVisible();
  await expect(page.getByText(/not a certificate of origin/).first()).toBeVisible();

  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download worksheet (PDF)' }).click();
  expect((await download).suggestedFilename()).toMatch(/^origin-worksheet-.*\.pdf$/);
});

test('the journey works with the keyboard only', async ({ page }) => {
  await page.goto('/login');
  // Each page moves focus to its heading first; Tab then reaches the form.
  await expect(page.getByRole('heading', { level: 1, name: 'Sign in' })).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByLabel('Email address')).toBeFocused();
  await page.keyboard.type('keyboard@example.com');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { level: 1, name: 'Products' })).toBeFocused();
});
