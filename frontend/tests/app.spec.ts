import { expect, test } from '@playwright/test';

test('refund recovery, trace evidence, reload continuity, and unknown policy', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('/');
  await expect(page.getByText('Fixture mode · no LLM spend')).toBeVisible();
  await expect(page.getByRole('button', {name: 'Switch to voice'})).toBeDisabled();
  await page.screenshot({path: 'test-results/desktop.png', fullPage: true});
  await page.getByRole('button', {name: 'Start a conversation'}).click();
  await page.getByRole('textbox', {name: 'Message', exact: true}).fill('Refund please. maya@example.com 4242');
  await page.getByRole('button', {name: 'Send message'}).click();
  await expect(page.getByRole('button', {name: 'Confirm refund', exact: true})).toBeVisible();
  await expect(page.locator('.evidence summary').filter({hasText: 'Duplicate charge refunds'})).toBeVisible();
  await page.getByText('Recovery controls', {exact: false}).click();
  await page.getByRole('button', {name: 'Lose next refund acknowledgement'}).click();
  await expect(page.getByText('Armed: refund after commit')).toBeVisible();
  await page.getByRole('button', {name: 'Confirm refund', exact: true}).click();
  await expect(page.getByText('Simulated refund confirmed · $29.00', {exact: true})).toBeVisible();
  await expect(page.getByText(/The retry recovered the existing refund/)).toBeVisible();
  await page.reload();
  await expect(page.getByText('Simulated refund confirmed · $29.00', {exact: true})).toBeVisible();
  await page.screenshot({path: 'test-results/refund-recovery.png', fullPage: true});
  await page.getByRole('button', {name: 'New session'}).click();
  await page.getByRole('button', {name: 'Ask an unknown policy question'}).click();
  await expect(page.locator('.ticket')).toBeVisible();
  await expect(page.getByText(/cannot support that answer/)).toBeVisible();
  expect(errors).toEqual([]);
});

test('out-of-policy and contract-review scenarios deny automatic refunds', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Choose a customer').selectOption('jordan');
  await page.getByRole('button', {name: 'Start a conversation'}).click();
  await page.getByRole('textbox', {name: 'Message', exact: true}).fill('Refund please. jordan@example.com 1818');
  await page.getByRole('button', {name: 'Send message'}).click();
  await expect(page.locator('.message-bubble').filter({hasText: 'Charge is 45 days old; policy limit is 30 days'})).toBeVisible();
  await expect(page.locator('.receipt')).toHaveCount(0);
  await expect(page.getByRole('textbox', {name: 'Message', exact: true})).toBeEnabled();
  await page.getByLabel('Choose a customer').selectOption('alex');
  await expect(page.getByRole('textbox', {name: 'Message', exact: true})).toBeEnabled();
  await page.getByRole('textbox', {name: 'Message', exact: true}).fill('Refund please. alex@example.com 9090');
  await page.getByRole('button', {name: 'Send message'}).click();
  await expect(page.locator('.ticket')).toBeVisible();
  await expect(page.locator('.receipt')).toHaveCount(0);
});

test('mobile layout fits the viewport and supports chat', async ({ page }) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto('/');
  await page.getByRole('button', {name: 'Start a conversation'}).click();
  await expect(page.getByRole('textbox', {name: 'Message', exact: true})).toBeEnabled();
  await page.getByRole('textbox', {name: 'Message', exact: true}).fill('I was charged twice');
  await page.getByRole('button', {name: 'Send message'}).click();
  await expect(page.locator('.message-bubble').filter({hasText: 'Please provide the demo account email'})).toBeVisible();
  await expect(page.getByRole('textbox', {name: 'Message', exact: true})).toBeEnabled();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await page.screenshot({path: 'test-results/mobile.png', fullPage: true});
});
