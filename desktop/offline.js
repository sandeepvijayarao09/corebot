/**
 * @fileoverview The grey offline bubble: retries every 5 seconds until the
 * Corebot server answers. Click to retry now; right-click to quit.
 */

'use strict';

/** How often to retry, in milliseconds. */
const RETRY_MS = 5000;

const button = document.getElementById('b');
button.onclick = () => window.bubble.retry();
button.oncontextmenu = () => window.bubble.quit();
setInterval(() => window.bubble.retry(), RETRY_MS);
