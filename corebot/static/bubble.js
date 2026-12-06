/**
 * @fileoverview The floating bubble: a round avatar that opens the Personal
 * conversation below it, with hands-free calls and an optional picture of the
 * screen with every message.
 *
 * In the desktop app, `window.bubble` (from desktop/preload.js) moves and
 * resizes the window, listens with Apple's speech recognition and takes
 * screenshots. In a plain browser tab it is missing, and the page just stays
 * open without calls or screenshots.
 */

import {isEcho, withoutEcho} from './echo.js';

/** The conversation the bubble shows: the same one as Personal mode. */
const SESSION = 'personal';

/**
 * The desktop app's bridge, if any.
 * @const {?Object}
 */
const app = window.bubble || null;

/**
 * Finds an element by id.
 * @param {string} id
 * @return {?HTMLElement}
 */
function byId(id) {
  return document.getElementById(id);
}

let open = false;
let lastId = 0;
let seenId = 0;
let busy = false;

/**
 * Opens or shuts the panel below the avatar.
 * @param {boolean} value True to open.
 */
function setOpen(value) {
  open = value;
  document.body.classList.toggle('small', !open);
  if (open) {
    seenId = lastId;
    byId('dot').hidden = true;
  }
  if (app) app.expand(open);
  if (open) {
    byId('log').scrollTop = byId('log').scrollHeight;
    byId('text').focus();
  }
}

// ---------- the avatar: click to open or shut, drag to move ----------

/** @type {?{x: number, y: number, moved: boolean}} */
let drag = null;
byId('head').onpointerdown = (e) => {
  drag = {x: e.screenX, y: e.screenY, moved: false};
  byId('head').setPointerCapture(e.pointerId);
};
byId('head').onpointermove = (e) => {
  if (!drag) return;
  const dx = e.screenX - drag.x;
  const dy = e.screenY - drag.y;
  if (!drag.moved && Math.hypot(dx, dy) < 4) return;
  drag.moved = true;
  if (app) app.move(dx, dy);
  drag.x = e.screenX;
  drag.y = e.screenY;
};
byId('head').onpointerup = () => {
  if (drag && !drag.moved) setOpen(!open);
  drag = null;
};

// ---------- the conversation ----------

/**
 * Shows a message in the chat log and mirrors it into the call view.
 * @param {string} kind 'me', 'bot' or 'sys'.
 * @param {string} text
 */
function add(kind, text) {
  // The server saves "[n file(s) attached]" after messages with files.
  text = text.replace(/ \[\d+ file\(s\) attached\]$/, ' 📎');
  if (kind === 'me') {
    byId('cv-me').textContent = text;
    byId('cv-me').classList.remove('live');
  } else {
    byId('cv-reply').textContent = text;
    byId('cv-reply').classList.toggle('waiting', kind === 'sys');
  }
  const el = document.createElement('div');
  el.className = 'msg ' + kind;
  el.textContent = text;
  byId('log').append(el);
  byId('log').scrollTop = byId('log').scrollHeight;
}

/**
 * Reloads the conversation if it changed, for example from the voice page.
 * Shows a red dot on the avatar when a reply arrives while it's shut.
 */
async function refresh() {
  if (busy) return;
  let page;
  try {
    page = await (await fetch(`/history?session=${SESSION}&limit=100`)).json();
  } catch (err) {
    byId('status').textContent = 'offline';
    return;
  }
  if (byId('status').textContent === 'offline') byId('status').textContent = '';
  const turns = page.turns || [];
  const newest = turns.length ? turns[turns.length - 1].id : 0;
  if (newest === lastId) return;
  if (lastId === 0) seenId = newest;
  lastId = newest;
  byId('log').replaceChildren();
  for (const turn of turns) add(turn.role === 'user' ? 'me' : 'bot', turn.text);
  if (!turns.length) {
    add('sys', 'Say hi. This is the same conversation as Personal mode.');
  }
  const last = turns[turns.length - 1];
  if (!open && newest > seenId && last.role === 'assistant') {
    byId('dot').hidden = false;
  }
  if (open) seenId = newest;
}

/**
 * Sends one message and returns Corebot's reply.
 * @param {string} message
 * @param {!Object=} extra More request fields, such as voice or greet.
 * @return {!Promise<string>}
 */
async function send(message, extra = {}) {
  const files = extra.greet ? [] : await screenshot();
  const response = await fetch('/chat', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(
        {message, session: SESSION, personal: true, files, ...extra}),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data.reply;
}

byId('form').onsubmit = async (e) => {
  e.preventDefault();
  const text = byId('text').value.trim();
  if (!text || busy) return;
  byId('text').value = '';
  add('me', text);
  busy = true;
  document.body.classList.add('thinking');
  byId('status').textContent = 'thinking…';
  try {
    add('bot', await send(text));
  } catch (err) {
    add('sys', `Couldn't reach Corebot: ${err.message}`);
  }
  busy = false;
  document.body.classList.remove('thinking');
  byId('status').textContent = '';
  refresh();
};
byId('text').onkeydown = (e) => {
  if (e.key === 'Escape') setOpen(false);
};

// ---------- screen: a fresh picture of the screen with every message
// ----------

let seeScreen = false;

/**
 * Turns screen pictures on or off, remembering the choice.
 * @param {boolean} on
 */
function setScreen(on) {
  seeScreen = on;
  localStorage.setItem('bubbleScreen', on ? 'on' : 'off');
  byId('screen').textContent = on ? 'Screen: on' : 'Screen: off';
  byId('screen').setAttribute('aria-pressed', String(on));
  byId('cv-screen').setAttribute('aria-pressed', String(on));
}

/**
 * Takes a picture of the screen if that's switched on.
 * @return {!Promise<!Array<string>>} Zero or one `data:` URLs.
 */
async function screenshot() {
  if (!seeScreen) return [];
  const shot = await app.snapshot();
  if (shot.error) {
    add('sys', shot.error);
    setScreen(false);
    return [];
  }
  return [shot.image];
}

/** Switches screen pictures on (checking permission first) or off. */
async function toggleScreen() {
  if (seeScreen) {
    setScreen(false);
    return;
  }
  const shot = await app.snapshot();  // The first time, macOS asks.
  if (shot.error) {
    add('sys', shot.error);
    return;
  }
  setScreen(true);
  add('sys', 'Corebot now sees your screen with every message.');
}

if (app && app.snapshot) {
  byId('screen').hidden = false;
  byId('cv-screen').hidden = false;
  setScreen(localStorage.getItem('bubbleScreen') === 'on');
}
byId('screen').onclick = toggleScreen;
byId('cv-screen').onclick = toggleScreen;

// ---------- calls: tap Call, talk hands-free, hang up any time ----------

/**
 * Where the call is: 'off', 'thinking', 'listening', 'speaking' or 'muted'.
 * @type {string}
 */
let call = 'off';
/** What Corebot is saying, or just said, to tell its echo from the user. */
let spoken = '';
let micOn = true;
let speakerOn = localStorage.getItem('bubbleSpeaker') !== 'off';

/**
 * Moves the call to a new state and shows it.
 * @param {string} state
 * @param {string=} status Short text for the header.
 */
function setCall(state, status = '') {
  call = state;
  document.body.classList.toggle('incall', state !== 'off');
  for (const name of ['thinking', 'listening', 'speaking', 'muted']) {
    document.body.classList.toggle(name, state === name);
  }
  if (state === 'off') document.body.classList.remove('chatview');
  byId('status').textContent = status;
  byId('call').textContent = state === 'off' ? 'Call' : 'Hang up';
}

/**
 * The voice to speak with: the one picked on the voice page, or Samantha.
 * @return {?SpeechSynthesisVoice}
 */
function voice() {
  const voices =
      speechSynthesis.getVoices().filter((v) => v.lang.startsWith('en'));
  const saved = localStorage.getItem('voiceName') || 'Samantha';
  return voices.find((v) => v.name === saved) ||
      voices.find((v) => v.lang === 'en-US') || null;
}

/** Starts a call: Corebot greets the user, then listens. */
async function startCall() {
  setOpen(true);
  byId('cv-me').textContent = '';
  byId('cv-reply').textContent = 'Connecting…';
  byId('cv-reply').classList.add('waiting');
  setCall('thinking', 'connecting…');
  busy = true;
  let hello = 'Hey, I\'m here.';
  try {
    hello = await send('', {greet: true, voice: true});
  } catch (err) {
    // Keep the default greeting.
  }
  busy = false;
  if (call !== 'off') {
    add('bot', hello);
    speak(hello);
  }
}

/** Listens for the user, unless the microphone is muted. */
function listen() {
  spoken = '';
  if (!micOn) {
    setCall('muted', 'mic off');
    return;
  }
  setCall('listening', 'listening');
  app.listen();
}

/**
 * Sends what the user said and speaks the reply.
 * @param {string} text
 */
async function ask(text) {
  add('me', text);
  setCall('thinking', 'thinking…');
  busy = true;
  let reply;
  try {
    reply = await send(text, {voice: true});
  } catch (err) {
    reply = 'I couldn\'t reach Corebot. Is it running?';
  }
  busy = false;
  if (call !== 'off') {
    add('bot', reply);
    speak(reply);
  }
}

/** After Corebot finishes speaking: listen, or wait while muted. */
function afterSpeaking() {
  if (micOn) {
    setCall('listening', 'listening');
  } else {
    setCall('muted', 'mic off');
  }
}

/**
 * Speaks a reply, listening the whole time so the user can talk over it.
 * @param {string} text
 */
function speak(text) {
  spoken = text;
  if (!speakerOn) {
    afterSpeaking();
    if (micOn) app.listen();
    return;
  }
  setCall('speaking', micOn ? 'speaking · talk over to stop' : 'speaking');
  if (micOn) app.listen();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.voice = voice();
  // The same listener carries on once it's done.
  utterance.onend = () => {
    if (call === 'speaking') afterSpeaking();
  };
  speechSynthesis.speak(utterance);
}

/** Ends the call. */
function hangUp() {
  setCall('off');
  if (app) app.stopListening();
  speechSynthesis.cancel();
  byId('live').textContent = '';
  refresh();
}

/**
 * Handles what the listener heard: {partial}, {final} or {error}.
 * @param {{partial: (string|undefined), final: (string|undefined),
 *     error: (string|undefined)}} message
 */
function heard(message) {
  if (call !== 'listening' && call !== 'speaking') return;
  if (message.error) {
    add('sys', message.error);
    hangUp();
    return;
  }
  const text = message.partial ?? message.final ?? '';
  if (call === 'speaking') {
    if (isEcho(text, spoken)) {
      // Only its own voice: keep listening.
      if (message.final !== undefined) app.listen();
      return;
    }
    setCall('listening', 'listening');  // The user talked over it.
    speechSynthesis.cancel();
  }
  if (message.partial !== undefined) {
    const live = withoutEcho(message.partial, spoken);
    byId('live').textContent = live;
    if (live) {
      byId('cv-me').textContent = live;
      byId('cv-me').classList.add('live');
    }
  }
  if (message.final !== undefined) {
    byId('live').textContent = '';
    const said = withoutEcho(message.final, spoken);
    if (said) {
      ask(said);
    } else {
      listen();  // Nothing said: keep listening.
    }
  }
}

/** Shows whether Corebot's voice is on. */
function showSpeaker() {
  byId('cv-speaker').setAttribute('aria-pressed', String(speakerOn));
  byId('cv-waves').style.display = speakerOn ? '' : 'none';
  byId('cv-x').style.display = speakerOn ? 'none' : '';
}

if (app && app.listen) {
  byId('call').hidden = false;
  app.onHeard(heard);
}
showSpeaker();

byId('cv-mic').onclick = () => {
  micOn = !micOn;
  byId('cv-mic').setAttribute('aria-pressed', String(micOn));
  byId('cv-mic').title =
      micOn ? 'Mute your microphone' : 'Unmute your microphone';
  if (!micOn) {
    app.stopListening();
    if (call === 'listening') setCall('muted', 'mic off');
  } else if (call === 'muted') {
    listen();
  } else if (call === 'speaking') {
    app.listen();
  }
};
byId('cv-speaker').onclick = () => {
  speakerOn = !speakerOn;
  localStorage.setItem('bubbleSpeaker', speakerOn ? 'on' : 'off');
  showSpeaker();
  if (!speakerOn && call === 'speaking') speechSynthesis.cancel();
};
byId('cv-chat').onclick = () => document.body.classList.add('chatview');
byId('back').onclick = () => document.body.classList.remove('chatview');
byId('cv-end').onclick = hangUp;
byId('hang').onclick = hangUp;
byId('call').onclick = () => {
  if (call === 'off') {
    startCall();
  } else {
    hangUp();
  }
};
byId('full').onclick = () => {
  if (app) {
    app.openFull();
  } else {
    location.href = '/voice';
  }
};
if (app) {
  byId('quit').hidden = false;
  byId('quit').onclick = () => app.quit();
}

// Lets the desktop app open the bubble when the app is opened again.
window.corebotBubble = {
  open: () => setOpen(true)
};

refresh();
setInterval(refresh, 4000);
if (!app) setOpen(true);  // A browser tab has no window to shrink.
