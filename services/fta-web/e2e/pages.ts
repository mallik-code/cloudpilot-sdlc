import { expect, type Page } from '@playwright/test';

/** Page objects for the six-step journey. */
export class LoginPage {
  constructor(private readonly page: Page) {}

  async signInAsTestExporter(email: string): Promise<void> {
    await this.page.goto('/login');
    await this.page.getByLabel('Email address').fill(email);
    await this.page.getByRole('button', { name: 'Continue as test exporter' }).click();
    await expect(this.page.getByRole('heading', { level: 1, name: 'Products' })).toBeVisible();
  }
}

export class ProductFormPage {
  constructor(private readonly page: Page) {}

  async create(name: string): Promise<void> {
    await this.page.getByRole('link', { name: 'Add a product' }).first().click();
    await this.page.getByLabel('Product name').fill(name);
    await this.page.getByLabel('Description').fill("Men's woven cotton trousers with zip and buttons");
    await this.page.getByLabel('FOB value per unit (INR)').fill('900');
    await this.page.getByLabel('Ex-works value per unit (INR)').fill('850');
    await this.page.getByRole('button', { name: 'Save product' }).click();
    await expect(this.page.getByText('Step 1 of 3: Bill of materials')).toBeVisible();
  }
}

export class WorkspacePage {
  constructor(private readonly page: Page) {}

  async uploadBom(csv: string): Promise<void> {
    const chooser = this.page.waitForEvent('filechooser');
    await this.page.getByRole('button', { name: 'Choose file', exact: true }).click();
    await (await chooser).setFiles({ name: 'bom.csv', mimeType: 'text/csv', buffer: Buffer.from(csv) });
    await expect(this.page.getByText(/rows look correct/)).toBeVisible();
    await this.page.getByRole('button', { name: 'Upload bill of materials' }).click();
    await this.page.getByRole('button', { name: 'Continue' }).click();
  }

  async confirmHs(code: string): Promise<void> {
    await this.page.getByLabel('Or type the code yourself').fill(code);
    await this.page.getByRole('button', { name: 'Confirm this code' }).click();
    await expect(this.page.getByText(/HS 6203\.42 confirmed by/)).toBeVisible();
    await this.page.getByRole('button', { name: 'Continue' }).click();
  }

  async runCheck(): Promise<void> {
    await this.page.getByRole('button', { name: 'Run origin check' }).click();
    await expect(this.page.getByRole('heading', { level: 1, name: 'Origin check result' })).toBeVisible();
  }
}
