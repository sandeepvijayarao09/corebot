/**
 * @fileoverview Tells the user's voice apart from Corebot's own.
 *
 * During a call the bubble keeps listening while Corebot speaks, so the user
 * can talk over it. The microphone also picks up Corebot's voice from the
 * speakers. These functions decide whether what was heard is that echo or
 * the user interrupting, and strip the echo from the start of a transcript.
 */

/**
 * Words that always count as an interruption when the user says them.
 * @const {!Set<string>}
 */
export const STOP_WORDS =
    new Set(['stop', 'wait', 'hold', 'pause', 'corebot', 'sorry', 'no']);

/**
 * Splits text into lowercase words, ignoring punctuation.
 * @param {string} text
 * @return {!Array<string>}
 */
export function words(text) {
  return text.toLowerCase().match(/[a-z0-9']+/g) || [];
}

/**
 * Drops the start of a transcript while it repeats Corebot's own words.
 * @param {string} heard What the microphone heard.
 * @param {string} spoken What Corebot is saying, or just said.
 * @return {string} The rest of the transcript.
 */
export function withoutEcho(heard, spoken) {
  const said = new Set(words(spoken));
  const parts = heard.trim().split(/\s+/).filter(Boolean);
  while (parts.length && words(parts[0]).every((w) => said.has(w))) {
    parts.shift();
  }
  return parts.join(' ');
}

/**
 * Decides whether a transcript is only Corebot's echo.
 *
 * Only the words after any echo at the start are judged. A stop word means
 * the user is interrupting. Words whose letters run together into something
 * Corebot said ("a way" for "away") are a misheard echo. Otherwise it takes
 * at least two new words, making up at least half of the rest, to count as
 * the user talking.
 *
 * @param {string} heard What the microphone heard.
 * @param {string} spoken What Corebot is saying, or just said.
 * @return {boolean} True if it's only the echo.
 */
export function isEcho(heard, spoken) {
  const said = new Set(words(spoken));
  const rest = words(withoutEcho(heard, spoken));
  const fresh = rest.filter((w) => !said.has(w));
  if (fresh.some((w) => STOP_WORDS.has(w))) return false;
  if (rest.length && words(spoken).join('').includes(rest.join(''))) {
    return true;
  }
  return !(fresh.length >= 2 && fresh.length >= rest.length / 2);
}
