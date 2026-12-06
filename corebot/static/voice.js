/**
 * @fileoverview The voice page: talk with Corebot hands-free (Personal), or
 * let it listen quietly to a meeting and write private notes (Meeting).
 *
 * Typing, attachments, screen snapshots, the Memory panel and a floating
 * picture-in-picture panel are all here too.
 */

/** The browser's speech recognizer, if it has one (Chrome does). */
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
/** Attachments per message. */
const MAX_FILES = 5;
/** The largest attachment, in bytes. */
const MAX_FILE_BYTES = 5e6;
/** The widest screen snapshot, in pixels. */
const MAX_SHOT_WIDTH = 1600;
/** How long a pause in a meeting is before Corebot looks at it, in ms. */
const MEETING_PAUSE_MS = 2500;
/** Novelty voices that make poor companions. */
const JOKE_VOICES = new RegExp(
    '^(Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Good News|Jester|' +
    'Organ|Superstar|Trinoids|Whisper|Wobble|Zarvox)');

/**
 * The floating window, when the panel is popped out.
 * @type {?Window}
 */
let pip = null;
/**
 * 'idle', 'listening', 'thinking', 'speaking', 'interrupted' or 'meeting'.
 * @type {string}
 */
let state = 'idle';
/** @type {?SpeechRecognition} The recognizer in use. */
let rec = null;
/** @type {?MediaStream} Held open while live, so the browser sees a call. */
let mic = null;
/** 'personal' or 'meeting'. */
let mode = localStorage.getItem('mode') === 'meeting' ? 'meeting' : 'personal';
/** The latest meeting's session; typing in Meeting mode asks about it. */
let lastMeeting = '';

/**
 * Finds an element by id, in the page or the floating window.
 * @param {string} id
 * @return {?HTMLElement}
 */
function $(id) {
  return document.getElementById(id) || pip?.document.getElementById(id);
}

/**
 * Makes an element with some properties set.
 * @param {string} tag
 * @param {!Object=} props
 * @return {!HTMLElement}
 */
function element(tag, props = {}) {
  return Object.assign(document.createElement(tag), props);
}

// ---------- the log ----------

/**
 * Makes a message for the log.
 * @param {string} kind 'me', 'bot', 'sys', 'heard' or 'note'.
 * @param {string} text
 * @param {!Array<{name: string}>=} files Attachments to list under it.
 * @return {!HTMLElement}
 */
function entry(kind, text, files = []) {
  const el = element('div', {className: 'msg ' + kind, textContent: text});
  if (files.length) {
    el.append(element('span', {
      className: 'files',
      textContent: '📎 ' + files.map((f) => f.name).join(', '),
    }));
  }
  return el;
}

/**
 * Adds a message to the end of the log.
 * @param {string} kind
 * @param {string} text
 * @param {!Array<{name: string}>=} files
 * @return {!HTMLElement}
 */
function add(kind, text, files = []) {
  const el = entry(kind, text, files);
  $('log').append(el);
  $('log').scrollTop = $('log').scrollHeight;
  return el;
}

/** The id of the oldest message shown, for "Show earlier". */
let oldest = 0;

/**
 * Loads the conversation: the newest page, or the page before a message.
 * @param {number=} before Load messages older than this id; 0 for the newest.
 */
async function loadHistory(before = 0) {
  const {session} = context();
  let page;
  try {
    const query = `session=${encodeURIComponent(session)}&before=${before}`;
    page = await (await fetch(`/history?${query}`)).json();
  } catch (err) {
    return;
  }
  if (!page.turns) return;
  const log = $('log');
  const fromBottom = log.scrollHeight - log.scrollTop;
  if (!before) log.replaceChildren();
  log.querySelector('.earlier')?.remove();
  const inMeeting = session.startsWith('meeting-');
  const kind = (role) => {
    if (role === 'meeting') return 'heard';
    if (role === 'user') return 'me';
    return inMeeting ? 'note' : 'bot';
  };
  log.prepend(...page.turns.map((t) => entry(kind(t.role), t.text)));
  if (page.turns.length) oldest = page.turns[0].id;
  if (page.more) {
    const more =
        element('button', {className: 'earlier', textContent: 'Show earlier'});
    more.onclick = () => loadHistory(oldest);
    log.prepend(more);
  }
  // Stay put when paging back.
  log.scrollTop = before ? log.scrollHeight - fromBottom : log.scrollHeight;
}

/**
 * The conversation to use: Personal's ongoing one, or the latest meeting.
 * @return {{session: string, personal: (boolean|undefined)}}
 */
function context() {
  if (mode === 'meeting' && lastMeeting) return {session: lastMeeting};
  return {session: 'personal', personal: true};
}

/**
 * Posts JSON to the server, in the current conversation.
 * @param {string} path
 * @param {!Object} body
 * @return {!Promise<!Object>}
 */
async function post(path, body) {
  const response = await fetch(path, {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({...context(), ...body}),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error);
  return data;
}

/**
 * Sends a message, with any attachments and a snapshot of the shared screen.
 * @param {string} message
 * @param {!Object=} extra More request fields; `files` are attachments.
 * @return {!Promise<!Object>} The reply, and any drafts it was merged from.
 */
function chat(message, extra = {}) {
  const files = [...(extra.files || []).map((f) => f.data), snapshot()];
  return post('/chat', {
    message,
    parallel: $('parallel').checked,
    ...extra,
    files: files.filter(Boolean),
  });
}

/**
 * Adds a reply, with the parallel drafts it was merged from tucked under it.
 * @param {string} kind
 * @param {{reply: string, drafts: (!Array<string>|undefined)}} result
 * @return {!HTMLElement}
 */
function addReply(kind, result) {
  const el = add(kind, result.reply);
  if (result.drafts?.length) {
    const details = element('details', {className: 'drafts'});
    details.append(element('summary', {
      textContent: `merged from ${result.drafts.length} parallel drafts`,
    }));
    result.drafts.forEach((draft, i) => {
      details.append(element('p', {textContent: `${i + 1}. ${draft}`}));
    });
    el.append(details);
  }
  return el;
}

$('parallel').checked = localStorage.getItem('parallel') === 'on';
$('parallel').onchange = () => {
  localStorage.setItem('parallel', $('parallel').checked ? 'on' : 'off');
};

// ---------- typing, with attachments (images, PDFs, text files) ----------

/** @type {!Array<{name: string, data: string, isImage: boolean}>} */
let attached = [];

/**
 * Reads files into attachments, up to the limit.
 * @param {!FileList} list
 */
function attach(list) {
  for (const file of [...list].slice(0, MAX_FILES - attached.length)) {
    if (file.size > MAX_FILE_BYTES) {
      add('sys', `${file.name} is over 5 MB, skipped.`);
      continue;
    }
    const reader = new FileReader();
    reader.onload = () => {
      attached.push({
        name: file.name || 'pasted image',
        data: reader.result,
        isImage: file.type.startsWith('image/'),
      });
      showChips();
    };
    reader.readAsDataURL(file);
  }
}

/** Shows the attachments as chips above the text box. */
function showChips() {
  $('chips').replaceChildren(...attached.map((file, i) => {
    const chip = element('div', {className: 'chip'});
    if (file.isImage) chip.append(element('img', {src: file.data, alt: ''}));
    chip.append(file.name);
    const remove =
        element('button', {type: 'button', textContent: '×', title: 'Remove'});
    remove.onclick = () => {
      attached.splice(i, 1);
      showChips();
    };
    chip.append(remove);
    return chip;
  }));
}

/** Grows the text box to fit what's typed. */
function fitText() {
  $('text').style.height = 'auto';
  $('text').style.height = $('text').scrollHeight + 'px';
}

$('attach').onclick = () => $('file').click();
$('file').onchange = () => {
  attach($('file').files);
  $('file').value = '';
};
$('text').onpaste = (e) => {
  if (e.clipboardData.files.length) {
    e.preventDefault();
    attach(e.clipboardData.files);
  }
};
$('card').ondragover = (e) => {
  e.preventDefault();
  $('composer').classList.add('drop');
};
$('card').ondragleave = () => $('composer').classList.remove('drop');
$('card').ondrop = (e) => {
  e.preventDefault();
  $('composer').classList.remove('drop');
  attach(e.dataTransfer.files);
};
$('text').oninput = fitText;
$('text').onkeydown = (e) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    $('composer').requestSubmit();
  }
};

$('composer').onsubmit = async (e) => {
  e.preventDefault();
  const files = attached;
  const text = $('text').value.trim() || (files.length ? '(see attached)' : '');
  if (!text) return;
  $('text').value = '';
  fitText();
  attached = [];
  showChips();
  add('me', text, files);
  try {
    addReply('bot', await chat(text, {files}));  // Typed replies aren't spoken.
  } catch (err) {
    add('sys', 'Couldn\'t reach Corebot: ' + err.message);
  }
};

// ---------- speech ----------

/** Lists every English voice the browser offers, online ones included. */
function loadVoices() {
  const saved = localStorage.getItem('voiceName') || 'Google US English';
  $('voice').replaceChildren();
  const voices = speechSynthesis.getVoices().filter(
      (v) => v.lang.startsWith('en') && !JOKE_VOICES.test(v.name));
  for (const v of voices) {
    $('voice').add(
        new Option(`${v.name} (${v.lang})`, v.name, false, v.name === saved));
  }
}

/**
 * Makes an utterance in the chosen voice.
 * @param {string} text
 * @return {!SpeechSynthesisUtterance}
 */
function utterance(text) {
  const result = new SpeechSynthesisUtterance(text);
  const chosen = $('voice').value;
  result.voice =
      speechSynthesis.getVoices().find((v) => v.name === chosen) || null;
  return result;
}

/**
 * Makes a recognizer that uses Chrome's regular (online) speech service.
 * @return {!SpeechRecognition}
 */
function recognizer() {
  const result = new Recognition();
  result.lang = 'en-US';
  result.interimResults = true;
  result.onerror = (e) => {
    if (e.error === 'not-allowed') {
      setState('idle', 'Allow microphone access, then tap again.');
    }
  };
  return result;
}

speechSynthesis.onvoiceschanged = loadVoices;
loadVoices();
$('voice').onchange = () => {
  localStorage.setItem('voiceName', $('voice').value);
  if (state === 'idle') {
    speechSynthesis.speak(utterance('Hi, this is how I sound.'));
  }
};

// ---------- mode: Personal or Meeting ----------

/**
 * What the status says while idle.
 * @return {string}
 */
function idleLabel() {
  return mode === 'meeting' ? 'Tap to start listening to a meeting' :
                              'Tap to talk';
}

/**
 * Switches between Personal and Meeting.
 * @param {string} value 'personal' or 'meeting'.
 */
function setMode(value) {
  mode = value;
  localStorage.setItem('mode', value);
  for (const button of $('modes').querySelectorAll('button')) {
    button.setAttribute('aria-pressed', String(button.dataset.mode === value));
  }
  $('text').placeholder = value === 'meeting' ?
      'Ask about this meeting, or paste / drop a file…' :
      'Message Corebot, or paste / drop an image…';
  $('savenotes').hidden = !(value === 'meeting' && lastMeeting);
  if (state === 'idle') {
    setState('idle', idleLabel());
    loadHistory();
  }
}

// The theme: System, Light or Dark, shared with the other pages.
$('theme').value = window.corebotTheme.get();
$('theme').onchange = () => {
  window.corebotTheme.set($('theme').value);
  if (pip) window.corebotTheme.apply(pip.document);
};
window.matchMedia('(prefers-color-scheme: dark)')
    .addEventListener('change', () => {
      if (pip) window.corebotTheme.apply(pip.document);
    });

$('autosave').checked = localStorage.getItem('autosave') !== 'off';
$('autosave').onchange = () => {
  localStorage.setItem('autosave', $('autosave').checked ? 'on' : 'off');
};
for (const button of $('modes').querySelectorAll('button')) {
  button.onclick = () => {
    if (state === 'idle') setMode(button.dataset.mode);
  };
}

// ---------- the screen: share once, a snapshot goes with every message
// ----------

/** @type {?MediaStream} */
let stream = null;
const video = element('video', {muted: true});

$('screen').onchange = async () => {
  if (!$('screen').checked) {
    stream?.getTracks().forEach((t) => t.stop());
    stream = null;
    return;
  }
  try {
    stream = await navigator.mediaDevices.getDisplayMedia({video: true});
    video.srcObject = stream;
    await video.play();
    stream.getVideoTracks()[0].onended = () => {
      stream = null;
      $('screen').checked = false;
    };
  } catch (err) {
    $('screen').checked = false;
  }
};

/**
 * A JPEG of the shared screen, or '' if none is shared.
 * @return {string}
 */
function snapshot() {
  if (!stream) return '';
  const scale = Math.min(1, MAX_SHOT_WIDTH / video.videoWidth);
  const canvas = element('canvas', {
    width: video.videoWidth * scale,
    height: video.videoHeight * scale,
  });
  canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL('image/jpeg', 0.8);
}

/**
 * Moves to a new state and shows it.
 * @param {string} value
 * @param {string} label The status text.
 */
function setState(value, label) {
  state = value;
  document.body.className = value;
  $('status').textContent = label;
  $('hangup').textContent =
      value === 'meeting' ? 'Stop listening' : 'Disconnect';
  // Modes switch only between sessions.
  for (const button of $('modes').querySelectorAll('button')) {
    button.disabled = value !== 'idle';
  }
  if (pip) pip.document.body.className = value;
}

/** Holds the microphone open while live, so the browser treats it as a call. */
function holdMic() {
  if (mic) return;
  navigator.mediaDevices.getUserMedia({audio: true})
      .then((granted) => {
        if (state === 'idle') {
          granted.getTracks().forEach((t) => t.stop());
        } else {
          mic = granted;
        }
      })
      .catch(() => {});
}

// ---------- picture-in-picture: the whole panel floats over every app
// ----------

/** Moves the panel into a floating window. */
async function popOut() {
  if (pip || !window.documentPictureInPicture) return;
  pip = await window.documentPictureInPicture.requestWindow(
      {width: 360, height: 580});
  pip.document.documentElement.className = 'pip';
  window.corebotTheme.apply(pip.document);
  // Absolute URLs, so they still load in the new window.
  for (const link of document.querySelectorAll('link[rel="stylesheet"]')) {
    const copy = pip.document.createElement('link');
    copy.rel = 'stylesheet';
    copy.href = link.href;
    pip.document.head.append(copy);
  }
  const img = $('orb').querySelector('img');
  img.setAttribute('src', img.src);
  pip.document.body.className = state;
  pip.document.body.append($('card'));
  pip.document.onkeydown = document.onkeydown;
  $('log').scrollTop = $('log').scrollHeight;
  // Closed: the panel comes home.
  pip.onpagehide = () => {
    document.getElementById('home').append($('card'));
    pip = null;
  };
}

if (window.documentPictureInPicture) {
  $('popout').hidden = false;
  $('popout').onclick = popOut;
  try {
    navigator.mediaSession.setActionHandler('enterpictureinpicture', popOut);
  } catch (err) {
    // Not supported in this browser.
  }
}

// ---------- calls: listen, think, speak, listen... until disconnected
// ----------

/** Starts a call: Corebot greets the user, then listens. */
async function startCall() {
  if (!Recognition) {
    setState('idle', 'Voice needs Chrome. You can still type below.');
    return;
  }
  setState('thinking', 'Personal · connecting');
  let hello = 'Hey, I\'m here.';
  try {
    hello = (await chat('', {greet: true, voice: true})).reply;
  } catch (err) {
    // Keep the default greeting.
  }
  if (state === 'thinking') {
    add('bot', hello);
    speak(hello);
  }
}

/** Listens for one thing the user says, then asks Corebot. */
function listen() {
  holdMic();
  rec = recognizer();
  let heard = '';
  rec.onresult = (e) => {
    heard = [...e.results].map((r) => r[0].transcript).join('');
    $('live').textContent = heard;
  };
  rec.onend = () => {
    if (state !== 'listening') return;
    $('live').textContent = '';
    if (heard.trim()) {
      ask(heard.trim());
    } else {
      listen();  // Silence: keep listening.
    }
  };
  setState('listening', 'Personal · listening');
  rec.start();
}

/**
 * Sends what the user said and speaks the reply.
 * @param {string} text
 */
async function ask(text) {
  add('me', text);
  setState('thinking', 'Personal · thinking');
  let result;
  try {
    result = await chat(text, {voice: true});
  } catch (err) {
    result = {reply: 'I couldn\'t reach Corebot. Is it running?'};
  }
  if (state === 'thinking') {
    addReply('bot', result);
    speak(result.reply);
  }
}

/**
 * Speaks a reply, then listens again.
 * @param {string} text
 */
function speak(text) {
  const spoken = utterance(text);
  spoken.onend = () => {
    if (state === 'speaking') listen();
  };
  setState('speaking', 'Personal · speaking (tap to interrupt)');
  speechSynthesis.speak(spoken);
}

// ---------- meetings: listen quietly, note only when it helps ----------

/** What was said since Corebot last looked. */
let buffer = '';
let reviewing = false;
/** @type {?number} */
let pause = null;

/** Starts listening to a meeting. */
function startMeeting() {
  if (!Recognition) {
    setState('idle', 'Voice needs Chrome. You can still type below.');
    return;
  }
  const stamp = new Date().toISOString().slice(0, 19).replace(/:/g, '');
  lastMeeting = 'meeting-' + stamp;
  $('log').replaceChildren();
  $('savenotes').hidden = false;
  holdMic();
  setState('meeting', 'In meeting · listening quietly');
  add('sys',
      'Meeting mode on. I won\'t speak. I\'ll write here only when I can ' +
          'help, or when you say “Corebot”.');
  hearMeeting();
}

/** Listens continuously, restarting whenever the browser stops. */
function hearMeeting() {
  rec = recognizer();
  rec.continuous = true;
  rec.onresult = (e) => {
    let live = '';
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const text = e.results[i][0].transcript.trim();
      if (!e.results[i].isFinal) {
        live += text + ' ';
      } else if (text) {
        buffer += text + '. ';
        add('heard', text);
      }
    }
    $('live').textContent = live;
    // A pause in the talk: let Corebot look at what was just said.
    clearTimeout(pause);
    pause = setTimeout(review, MEETING_PAUSE_MS);
  };
  rec.onend = () => {
    if (state === 'meeting') hearMeeting();
  };
  rec.start();
}

/** Lets Corebot look at what was said, and shows its note if it has one. */
async function review() {
  if (reviewing || !buffer.trim()) return;
  const text = buffer;
  buffer = '';
  reviewing = true;
  try {
    const {reply} = await chat(text, {meeting: true});
    if (reply) add('note', reply);
  } catch (err) {
    // Skip this note.
  }
  reviewing = false;
  if (buffer.trim()) review();
}

/**
 * Saves meeting notes (summary, decisions, action items and the transcript)
 * on this computer, in data/meetings/.
 */
async function saveNotes() {
  if (!lastMeeting) return;
  clearTimeout(pause);
  await review();  // Include the last thing said.
  const el = add('sys', 'Writing meeting notes…');
  try {
    const {markdown, name, path} = await post('/notes', {session: lastMeeting});
    el.textContent = 'Notes saved to ' + path + ' · ';
    const blob = new Blob([markdown], {type: 'text/markdown'});
    el.append(element('a', {
      textContent: 'download',
      download: name,
      href: URL.createObjectURL(blob),
    }));
    const summary = markdown.split('## Transcript')[0];
    add('note', summary.replace(/^# .*\n+/, '').trim());
  } catch (err) {
    el.textContent = 'Couldn\'t save notes: ' + err.message;
  }
}

$('savenotes').onclick = saveNotes;

// ---------- controls ----------

/** Ends the call or meeting. */
function hangUp() {
  const wasMeeting = state === 'meeting';
  setState('idle', idleLabel());
  rec?.abort();
  speechSynthesis.cancel();
  mic?.getTracks().forEach((t) => t.stop());
  mic = null;
  $('live').textContent = '';
  if (wasMeeting) {
    add('sys', 'Stopped listening. You can still ask about the meeting below.');
    if ($('autosave').checked) saveNotes();
    add('sys',
        'Switch to Personal any time: your companion will know what was ' +
            'decided.');
  }
}

$('orb').onclick = () => {
  if (state === 'idle') {
    if (mode === 'meeting') {
      startMeeting();
    } else {
      startCall();
    }
  } else if (state === 'speaking') {
    // The user's turn.
    state = 'interrupted';
    speechSynthesis.cancel();
    listen();
  }
};
$('hangup').onclick = hangUp;
document.onkeydown = (e) => {
  if (e.key === 'Escape' && state !== 'idle') hangUp();
};

// ---------- the Memory panel: see and manage what Corebot remembers ----------

/**
 * Changes memory, then shows the panel again.
 * @param {!Object} body
 */
async function memoryAction(body) {
  await post('/memory', body);
  await openMemory();
}

/** Shows what Corebot remembers. */
async function openMemory() {
  let memory;
  try {
    const session = encodeURIComponent(context().session);
    memory = await (await fetch(`/memory?session=${session}`)).json();
  } catch (err) {
    add('sys', 'Couldn\'t load memory.');
    return;
  }
  const stats = memory.stats;
  const since = stats.since ? ' since ' + stats.since.slice(0, 10) : '';
  $('memstats').textContent = `${stats.turns} messages${since}` +
      ` · ${stats.facts} facts · ${stats.meetings} saved meetings`;
  const facts = memory.facts.map((fact) => {
    const item = element('li');
    item.append(fact.text);
    const forget = element('button', {
      className: 'textbtn',
      textContent: 'Forget',
      title: 'Delete this fact',
    });
    forget.onclick = () => memoryAction({action: 'forget_fact', id: fact.id});
    item.append(forget);
    return item;
  });
  const noFacts =
      element('li', {textContent: 'Nothing yet. Tell Corebot about yourself.'});
  $('memfacts').replaceChildren(...(facts.length ? facts : [noFacts]));
  $('forgetall').hidden = !memory.facts.length;
  $('memsummarybox').hidden = !memory.summary;
  $('memsummary').textContent = memory.summary;
  const notes = memory.notes.map((note) => {
    const details = element('details');
    details.append(
        element('summary', {textContent: note.time.slice(0, 16)}),
        element('pre', {textContent: note.text}));
    return details;
  });
  const noNotes = element('p', {textContent: 'No saved meetings yet.'});
  $('memnotes').replaceChildren(...(notes.length ? notes : [noNotes]));
  if (!$('memorybox').open) $('memorybox').showModal();
}

$('memory').onclick = openMemory;
$('memclose').onclick = () => $('memorybox').close();
$('forgetall').onclick = () => {
  if (confirm('Forget everything Corebot knows about you?')) {
    memoryAction({action: 'forget_all_facts'});
  }
};
$('clearconv').onclick = async () => {
  if (!confirm('Delete this whole conversation? This can\'t be undone.')) {
    return;
  }
  await memoryAction({action: 'clear_conversation'});
  loadHistory();
};

setMode(mode);
setState('idle', idleLabel());
