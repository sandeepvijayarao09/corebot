/**
 * @fileoverview Light or dark theme for every page.
 *
 * Loaded as a plain script in each page's <head>, before anything is drawn,
 * so the page never flashes the wrong colours. The choice is 'system' (follow
 * the computer), 'light' or 'dark', kept in localStorage and shared by every
 * page on this server. The stylesheets read `data-theme` on <html>.
 */

'use strict';

(() => {
  /** Where the choice is kept. */
  const KEY = 'theme';
  /** The choices, in the order the settings menu shows them. */
  const CHOICES = ['system', 'light', 'dark'];
  const systemDark = window.matchMedia('(prefers-color-scheme: dark)');

  /**
   * The saved choice.
   * @return {string} 'system', 'light' or 'dark'.
   */
  function get() {
    const saved = localStorage.getItem(KEY);
    return CHOICES.includes(saved) ? saved : 'system';
  }

  /**
   * The colours to show for the saved choice.
   * @return {string} 'light' or 'dark'.
   */
  function resolve() {
    const choice = get();
    if (choice !== 'system') return choice;
    return systemDark.matches ? 'dark' : 'light';
  }

  /**
   * Shows the current theme in a document.
   * @param {!Document=} doc The page, or a pop-out window's document.
   */
  function apply(doc = document) {
    doc.documentElement.dataset.theme = resolve();
  }

  /**
   * Saves a choice and shows it.
   * @param {string} choice 'system', 'light' or 'dark'.
   */
  function set(choice) {
    localStorage.setItem(KEY, CHOICES.includes(choice) ? choice : 'system');
    apply();
  }

  apply();
  // Follow the computer when it switches, and other open pages when they do.
  systemDark.addEventListener('change', () => apply());
  window.addEventListener('storage', (e) => {
    if (e.key === KEY) apply();
  });

  window.corebotTheme = {get, set, apply};
})();
