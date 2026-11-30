import {expect, test} from '@playwright/test';

test('fresh visitor starts Maya refund, verifies, authorizes and inspects the same receipt', async ({page}) => {
  await page.setViewportSize({width: 1280, height: 720});
  await page.goto('/');
  await expect(page.getByRole('heading', {name: 'Try swtchbrd.'})).toBeInViewport();
  await expect(page.getByText('Pro subscriber · Duplicate billing issue · Simulated account')).toBeVisible();
  await expect(page.locator('.inspector')).toHaveCount(0);
  await expect(page.getByRole('textbox', {name: 'Message', exact: true})).toHaveCount(0);
  await page.screenshot({path: '../data/validation/onboarding-welcome.png', animations: 'disabled'});
  await page.getByRole('button', {name: 'Try the refund demo', exact: true}).click();
  await expect(page.locator('.message.user')).toHaveCount(1);
  await expect(page.locator('.message.user')).toContainText('I was charged twice this month. Can I get a refund?');
  await expect(page.getByRole('button', {name: 'Send demo verification'})).toBeVisible();
  const sid = await page.evaluate(() => localStorage.getItem('swtchbrd_session'));
  const before = await (await page.request.get(`/api/sessions/${sid}`)).json();
  expect(before.session.scenario).toBe('maya');
  expect(before.session.verified).toBe(0);
  expect(before.refunds).toEqual([]);
  await page.getByRole('button', {name: 'Send demo verification'}).click();
  await expect(page.getByRole('button', {name: 'Confirm refund', exact: true})).toBeVisible();
  await expect(page.locator('.receipt')).toHaveCount(0);
  await expect(page.locator('.conversation-scroll .tool-row.completed')).toHaveCount(3);
  await page.getByRole('button', {name: 'Confirm refund', exact: true}).click();
  await expect(page.locator('.receipt .refund-amount')).toHaveText('$29.00');
  await page.getByRole('button', {name: 'Open observability', exact: true}).click();
  await expect(page.locator('.execution-trace').getByText('execute_refund', {exact: true})).toHaveCount(1);
  await page.screenshot({path: '../data/validation/onboarding-result.png', animations: 'disabled'});
  const after = await (await page.request.get(`/api/sessions/${sid}`)).json();
  expect(after.refunds).toHaveLength(1);
  await page.reload();
  await expect(page.locator('.receipt')).toBeVisible();
  expect(await page.evaluate(() => localStorage.getItem('swtchbrd_session'))).toBe(sid);
});

test('session creation failure does not send the inquiry or fabricate a session', async ({page}) => {
  let chatCalls = 0;
  await page.route('**/api/sessions', route => route.fulfill({status: 503, contentType: 'application/json', body: JSON.stringify({detail: 'Please retry shortly.'})}));
  await page.route('**/api/sessions/*/chat', route => {chatCalls++; return route.abort();});
  await page.goto('/');
  await page.getByRole('button', {name: 'Try the refund demo', exact: true}).click();
  await expect(page.getByRole('alert')).toContainText('Please retry shortly.');
  expect(chatCalls).toBe(0);
  expect(await page.evaluate(() => localStorage.getItem('swtchbrd_session'))).toBeNull();
  await expect(page.getByRole('button', {name: 'Try the refund demo', exact: true})).toBeEnabled();
});

for (const width of [390, 1024]) {
  test(`fresh onboarding fits ${width}px viewport`, async ({page}) => {
    await page.setViewportSize({width, height: 844});
    await page.goto('/');
    await expect(page.getByRole('heading', {name: 'Try swtchbrd.'})).toBeInViewport();
    await expect(page.getByRole('button', {name: 'Try the refund demo', exact: true})).toBeInViewport();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.screenshot({path: `../data/validation/onboarding-${width}.png`, animations: 'disabled'});
  });
}


test('plain-language sessions and knowledge preserve the next demo step', async ({page}) => {
  await page.emulateMedia({reducedMotion: 'reduce'});
  await page.goto('/');
  await expect(page.getByRole('button', {name: 'Try the refund demo', exact: true})).toBeEnabled();
  expect(await page.locator('.next-action').evaluate(e => getComputedStyle(e).animationName)).toBe('none');
  await page.locator('.sidebar').getByRole('button', {name: 'Sessions', exact: true}).click();
  await expect(page.getByText('No conversation started yet')).toBeVisible();
  await page.getByRole('button', {name: 'Close Sessions'}).click();
  await page.locator('.sidebar').getByRole('button', {name: 'Knowledge', exact: true}).click();
  await expect(page.getByText('No policies consulted yet')).toBeVisible();
  await page.getByRole('button', {name: 'Close Knowledge'}).click();
  await page.getByRole('button', {name: 'Ask your own question'}).click();
  await expect(page.getByRole('textbox', {name: 'Message', exact: true})).toBeEnabled();
  const sid = await page.evaluate(() => localStorage.getItem('swtchbrd_session'));
  await page.locator('.sidebar').getByRole('button', {name: 'Sessions', exact: true}).click();
  await expect(page.getByText('Support for Maya Chen')).toBeVisible();
  await page.screenshot({path: '../data/validation/sessions-readable.png'});
  await page.getByRole('button', {name: 'Continue conversation', exact: true}).click();
  expect(await page.evaluate(() => localStorage.getItem('swtchbrd_session'))).toBe(sid);
  await expect(page.getByRole('textbox', {name: 'Message', exact: true})).toBeFocused();
});
