import {expect, test} from '@playwright/test';

test('withdrawal persists and direct human handoff bypasses identity', async ({page}) => {
  await page.goto('/');
  await page.getByRole('button', {name: 'Ask your own question'}).click();
  async function send(text: string) {
    await page.getByRole('button', {name: 'Switch to chat'}).click();
    await page.getByRole('textbox', {name: 'Message', exact: true}).fill(text);
    await page.getByRole('button', {name: 'Send message'}).click();
    await expect(page.getByRole('button', {name: 'Stop response'})).toHaveCount(0);
  }
  await send('Refund please. maya@example.com 4242');
  await expect(page.getByRole('button', {name: 'Confirm refund', exact: true})).toBeVisible();
  await send('Withdraw the refund proposal. I changed my mind.');
  await expect(page.getByTestId('live-signal')).toHaveAttribute('data-state', 'cancelled');
  await expect(page.getByRole('button', {name: 'Confirm refund', exact: true})).toHaveCount(0);
  await page.reload();
  await expect(page.getByTestId('live-signal')).toHaveAttribute('data-state', 'cancelled');
  await send('confirm refund');
  await expect(page.locator('.receipt')).toHaveCount(0);
  await expect(page.getByTestId('live-signal')).toHaveAttribute('data-state', 'cancelled');
  await page.locator('.sidebar').getByRole('button', {name: 'Sessions', exact: true}).click();
  await page.getByRole('button', {name: 'Choose a demo account', exact: true}).click();
  await page.getByRole('button', {name: 'New session', exact: true}).click();
  await send('Please send this to a human billing specialist. I do not have a PIN.');
  await expect(page.locator('.ticket')).toBeVisible();
  await expect(page.getByTestId('live-signal')).toHaveAttribute('data-state', 'escalated');
  const sid = await page.evaluate(() => localStorage.getItem('swtchbrd_session'));
  const state = await (await page.request.get(`/api/sessions/${sid}`)).json();
  expect(state.session.verified).toBe(0);
  expect(state.refunds).toEqual([]);
});
