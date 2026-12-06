/**
 * @fileoverview The plain chat page: a text conversation with Corebot, with
 * an option to merge parallel drafts.
 */

/** The conversation this page uses. */
const SESSION = 'web';

const log = document.getElementById('log');

/**
 * Makes an element with some text.
 * @param {string} tag
 * @param {string} text
 * @return {!HTMLElement}
 */
function element(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}

/**
 * Shows a message, with the tools it used and the drafts it merged.
 * @param {string} kind 'me' or 'bot'.
 * @param {string} text
 * @param {!Array<string>=} tools
 * @param {!Array<string>=} drafts
 */
function add(kind, text, tools = [], drafts = []) {
  const el = element('div', text);
  el.className = 'msg ' + kind;
  if (tools.length) {
    const used = element('span', 'tools: ' + tools.join(', '));
    used.className = 'tools';
    el.append(used);
  }
  if (drafts.length) {
    const details = document.createElement('details');
    details.append(
        element('summary', `merged from ${drafts.length} parallel drafts`));
    drafts.forEach((draft, i) => {
      details.append(element('p', `${i + 1}. ${draft}`));
    });
    el.append(details);
  }
  log.append(el);
  el.scrollIntoView();
}

/** Shows the conversation so far. */
async function showHistory() {
  try {
    const response = await fetch(`/history?session=${SESSION}&limit=100`);
    const page = await response.json();
    for (const turn of page.turns || []) {
      add(turn.role === 'user' ? 'me' : 'bot', turn.text);
    }
  } catch (err) {
    // No history to show.
  }
}

document.getElementById('form').onsubmit = async (e) => {
  e.preventDefault();
  const input = document.getElementById('text');
  const text = input.value.trim();
  if (!text) return;
  input.value = '';
  add('me', text);
  try {
    const response = await fetch('/chat', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({
        message: text,
        session: SESSION,
        parallel: document.getElementById('parallel').checked,
      }),
    });
    const data = await response.json();
    add('bot', data.reply || 'Error: ' + data.error, data.tools || [],
        data.drafts || []);
  } catch (err) {
    add('bot', 'Couldn\'t reach Corebot. Is it running?');
  }
};

showHistory();
