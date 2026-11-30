import {expect, test} from '@playwright/test';

test('recorded prompts and unverified returned tools are inspectable', async ({page}) => {
  const events = [
    {id: 9001, trace: 'offline-test', created: 1806500000, kind: 'llm.request', data: {request_id: 'test-request', provider: 'openrouter', phase: 'tool_selection', redacted: true, system: 'Use the authoritative account state.', messages: [{role: 'user', content: 'Verify [REDACTED_EMAIL]'}]}},
    {id: 9002, trace: 'offline-test', created: 1806500001, kind: 'llm.response', data: {request_id: 'test-request', published: false, content: [{type: 'tool_use', name: 'verify_identity', input: {email: '[EMAIL]', pin: '[REDACTED]'}}]}},
  ];
  await page.route('**/api/sessions/*/events', route => route.fulfill({contentType: 'text/event-stream', body: events.map(e => `id: ${e.id}\ndata: ${JSON.stringify(e)}\n\n`).join('')}));
  await page.goto('/');
  await page.getByRole('button', {name: 'Ask your own question'}).click();
  await page.locator('.sidebar').getByRole('button', {name: 'Observability', exact: true}).click();
  const prompts = page.locator('.prompt-traces');
  await expect(prompts.getByRole('heading', {name: 'Model prompts'})).toBeVisible();
  await prompts.locator('summary').click();
  await expect(prompts).toContainText('Use the authoritative account state.');
  await expect(prompts).toContainText('Returned model output · unverified');
  await expect(prompts).toContainText('[REDACTED_EMAIL]');
  await expect(prompts).toContainText('verify_identity');
});

test('failed SDK voice startup restores chat without an unhandled rejection', async ({page}) => {
  const errors: string[] = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.route('https://**', route => route.abort());
  await page.routeWebSocket(/.*/, socket => socket.close());
  await page.route('**/api/health', async route => {
    const response = await route.fetch();
    await route.fulfill({json: {...await response.json(), voice_configured: true}});
  });
  await page.route('**/api/sessions/*/voice/token', route => route.fulfill({json: {token: 'invalid-offline-token', grant: 'offline-test', max_seconds: 1}}));
  await page.addInitScript(() => {
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {value: async () => ({getTracks: () => [{stop() {}}]})});
  });
  await page.goto('/');
  await page.getByRole('button', {name: 'Ask your own question'}).click();
  await page.getByRole('button', {name: 'Switch to voice', exact: true}).click();
  await expect(page.getByRole('button', {name: 'Switch to chat', exact: true})).toBeEnabled();
  await page.getByRole('button', {name: 'Switch to chat', exact: true}).click();
  await expect(page.getByRole('textbox', {name: 'Message', exact: true})).toBeEnabled();
  await expect(page.getByRole('alert')).toBeVisible();
  expect(errors).toEqual([]);
});
