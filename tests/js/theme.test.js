/**
 * @fileoverview Tests for the light and dark theme setting.
 */

import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {beforeEach, describe, it} from 'node:test';
import vm from 'node:vm';

const SOURCE = readFileSync(
    new URL('../../corebot/static/theme.js', import.meta.url), 'utf8');

/**
 * Loads theme.js into a fake page.
 * @param {boolean} systemDark Whether the computer is in dark mode.
 * @param {?string=} saved The saved choice, if any.
 * @return {!Object} The fake page: window, document, and helpers.
 */
function load(systemDark, saved = null) {
  const store = new Map(saved === null ? [] : [['theme', saved]]);
  const listeners = {media: [], storage: []};
  const media = {
    matches: systemDark,
    addEventListener: (type, fn) => listeners.media.push(fn),
  };
  const document = {documentElement: {dataset: {}}};
  const window = {
    matchMedia: () => media,
    addEventListener: (type, fn) => listeners.storage.push(fn),
  };
  const localStorage = {
    getItem: (key) => store.has(key) ? store.get(key) : null,
    setItem: (key, value) => store.set(key, String(value)),
  };
  vm.runInNewContext(SOURCE, {window, document, localStorage});
  return {
    window,
    document,
    store,
    theme: () => document.documentElement.dataset.theme,
    systemChanges: (dark) => {
      media.matches = dark;
      listeners.media.forEach((fn) => fn());
    },
    otherPageSets: (value) => {
      store.set('theme', value);
      listeners.storage.forEach((fn) => fn({key: 'theme'}));
    },
  };
}

describe('theme', () => {
  let page;

  beforeEach(() => {
    page = load(false);
  });

  it('follows the computer by default', () => {
    assert.equal(page.window.corebotTheme.get(), 'system');
    assert.equal(page.theme(), 'light');
    assert.equal(load(true).theme(), 'dark');
  });

  it('switches to dark and remembers it', () => {
    page.window.corebotTheme.set('dark');
    assert.equal(page.theme(), 'dark');
    assert.equal(page.store.get('theme'), 'dark');
    assert.equal(load(false, 'dark').theme(), 'dark');
  });

  it('keeps light even when the computer is dark', () => {
    assert.equal(load(true, 'light').theme(), 'light');
  });

  it('follows the computer when it switches', () => {
    page.systemChanges(true);
    assert.equal(page.theme(), 'dark');
  });

  it('ignores the computer once a theme is chosen', () => {
    page.window.corebotTheme.set('light');
    page.systemChanges(true);
    assert.equal(page.theme(), 'light');
  });

  it('follows a change made on another page', () => {
    page.otherPageSets('dark');
    assert.equal(page.theme(), 'dark');
  });

  it('treats an unknown value as system', () => {
    assert.equal(load(true, 'purple').window.corebotTheme.get(), 'system');
    page.window.corebotTheme.set('purple');
    assert.equal(page.store.get('theme'), 'system');
  });

  it('applies the theme to a pop-out window', () => {
    const popOut = {documentElement: {dataset: {}}};
    page.window.corebotTheme.set('dark');
    page.window.corebotTheme.apply(popOut);
    assert.equal(popOut.documentElement.dataset.theme, 'dark');
  });
});
