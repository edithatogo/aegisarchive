'use strict';

const assert = require('node:assert/strict');
const { test } = require('node:test');
const { capture } = require('../../optional/browser_capture/capture.js');

const url = 'https://portal.example.test/';

test('selects the requested Playwright browser and opens an isolated context', async t => {
  const close = t.mock.fn(async () => {});
  const newContext = t.mock.fn(async () => ({
    route: async () => {},
    on() {},
    newPage: async () => ({
      goto: async () => {},
      content: async () => '<p>Example result</p>',
    }),
  }));
  const launch = t.mock.fn(async () => ({ close, newContext }));
  const playwright = { chromium: { launch } };

  const storageState = { cookies: [], origins: [] };
  const bundled = await capture(playwright, { url });
  const explicitBundled = await capture(playwright, { url, browser: 'chromium' });
  const chrome = await capture(playwright, { url, browser: 'chrome', headless: false });
  const edge = await capture(playwright, { url, browser: 'msedge', storageState });

  assert.deepEqual(launch.mock.calls.map(call => call.arguments[0]), [
    { headless: true },
    { headless: true },
    { headless: false, channel: 'chrome' },
    { headless: true, channel: 'msedge' },
  ]);
  assert.deepEqual(newContext.mock.calls.map(call => call.arguments[0]), [
    {}, {}, {}, { storageState },
  ]);
  assert.deepEqual([bundled, explicitBundled, chrome, edge].map(result => result.recipe.browser),
    ['chromium', 'chromium', 'chrome', 'msedge']);
  assert.equal(chrome.recipe.headless, false);
  assert.equal(edge.renderedHtml, '<p>Example result</p>');
  assert.equal(close.mock.callCount(), 4);
});

test('rejects unsupported channels and surfaces launch failure without fallback', async t => {
  const launchError = new Error('Installed browser unavailable');
  const launch = t.mock.fn(async () => { throw launchError; });
  const playwright = { chromium: { launch } };

  await assert.rejects(capture(playwright, { url, browser: 'other' }), /recipe\.browser/);
  assert.equal(launch.mock.callCount(), 0);
  await assert.rejects(capture(playwright, { url, browser: 'msedge' }), launchError);
  assert.equal(launch.mock.callCount(), 1);
});

test('closes a launched browser if capture fails', async t => {
  const contextError = new Error('Browser context unavailable');
  const close = t.mock.fn(async () => {});
  const launch = async () => ({
    close,
    newContext: async () => { throw contextError; },
  });
  const playwright = { chromium: { launch } };

  await assert.rejects(capture(playwright, { url, browser: 'chrome' }), contextError);
  assert.equal(close.mock.callCount(), 1);
});
