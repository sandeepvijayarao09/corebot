/**
 * @fileoverview Corebot Bubble: a round avatar that floats over every app,
 * like a chat head. Click it to show the conversation below it; drag it
 * anywhere. The page itself is served by the Corebot server at /bubble.
 */

'use strict';

const {
  app,
  BrowserWindow,
  desktopCapturer,
  ipcMain,
  screen,
  shell,
  systemPreferences,
} = require('electron');
const {spawn} = require('node:child_process');
const path = require('node:path');

const {fitBounds} = require('./bounds.js');

/** Where the Corebot server runs. */
const BASE = process.env.COREBOT_URL || 'http://127.0.0.1:8787';
/** The window's size with the panel shut. */
const SMALL = {
  width: 96,
  height: 96
};
/** The window's size with the panel open. */
const BIG = {
  width: 360,
  height: 560
};
/** The widest screen picture sent to Corebot, in pixels. */
const MAX_SHOT_WIDTH = 1600;
/** The helper that listens with Apple's speech recognition. */
const LISTEN = process.env.COREBOT_LISTEN ||
    path.join(__dirname, 'listen', 'corebot-listen');
/** What to tell the user when the bubble can't see the screen. */
const NO_SCREEN = 'Corebot Bubble isn\'t allowed to see your screen. ' +
    'Turn it on in System Settings → Privacy & Security → ' +
    'Screen & System Audio Recording, then close and reopen the bubble.';

/** @type {?BrowserWindow} */
let win = null;
/** @type {?ChildProcess} */
let listener = null;

/** Creates the bubble window in the top-right corner of the main screen. */
function create() {
  const area = screen.getPrimaryDisplay().workArea;
  win = new BrowserWindow({
    ...SMALL,
    x: area.x + area.width - SMALL.width - 24,
    y: area.y + 80,
    frame: false,
    transparent: true,
    backgroundColor: '#00000000',
    hasShadow: false,
    resizable: false,
    maximizable: false,
    fullscreenable: false,
    skipTaskbar: true,
    alwaysOnTop: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      sandbox: true,
    },
  });
  // Above other apps, including full-screen ones, on every desktop.
  win.setAlwaysOnTop(true, 'screen-saver');
  win.setVisibleOnAllWorkspaces(true, {visibleOnFullScreen: true});
  // Only the Corebot server may load in this window.
  win.webContents.on('will-navigate', (e, url) => {
    if (!url.startsWith(BASE)) e.preventDefault();
  });
  win.webContents.setWindowOpenHandler(() => ({action: 'deny'}));
  // If Corebot isn't running yet, show a grey bubble and keep retrying.
  win.webContents.on('did-fail-load', (e, code, description, url) => {
    if (url.startsWith(BASE)) {
      win.loadFile(path.join(__dirname, 'offline.html'));
    }
  });
  win.loadURL(`${BASE}/bubble`);
}

/** Stops the listening helper, if it's running. */
function stopListening() {
  if (listener) listener.kill();
  listener = null;
}

/**
 * Starts the listening helper. It hears one sentence and exits; each JSON
 * line it prints goes to the page as {partial}, {final} or {error}.
 */
function listen() {
  stopListening();
  const child = spawn(LISTEN, [], {stdio: ['ignore', 'pipe', 'ignore']});
  listener = child;
  let buffered = '';
  child.stdout.on('data', (chunk) => {
    buffered += chunk;
    const lines = buffered.split('\n');
    buffered = lines.pop();
    for (const line of lines) {
      try {
        win?.webContents.send('heard', JSON.parse(line));
      } catch (err) {
        // Not a JSON line: ignore it.
      }
    }
  });
  child.on('error', () => {
    win?.webContents.send('heard', {
      error: 'The listening helper is missing. Run desktop/listen/build.sh.'
    });
  });
  child.on('exit', () => {
    if (listener === child) listener = null;
  });
}

/**
 * Takes a picture of the display the bubble is on, leaving the bubble out.
 * @return {!Promise<{image: (string|undefined), error: (string|undefined)}>}
 */
async function snapshot() {
  if (process.platform === 'darwin' &&
      systemPreferences.getMediaAccessStatus('screen') === 'denied') {
    return {error: NO_SCREEN};
  }
  const display = screen.getDisplayMatching(win.getBounds());
  const scale = Math.min(1, MAX_SHOT_WIDTH / display.size.width);
  const size = {
    width: Math.round(display.size.width * scale),
    height: Math.round(display.size.height * scale),
  };
  win.setContentProtection(true);  // Leaves the bubble out of the picture.
  try {
    const sources = await desktopCapturer.getSources(
        {types: ['screen'], thumbnailSize: size});
    const source =
        sources.find((s) => s.display_id === String(display.id)) || sources[0];
    if (!source || source.thumbnail.isEmpty()) return {error: NO_SCREEN};
    const jpeg = source.thumbnail.toJPEG(75).toString('base64');
    return {image: `data:image/jpeg;base64,${jpeg}`};
  } catch (err) {
    return {error: NO_SCREEN};
  } finally {
    win.setContentProtection(false);
  }
}

/** Shows the bubble and opens its panel, when the app is opened again. */
function openBubble() {
  if (!win) return;
  win.show();
  win.webContents.executeJavaScript('window.corebotBubble?.open()')
      .catch(() => {});
}

ipcMain.on('move', (e, dx, dy) => {
  const [x, y] = win.getPosition();
  win.setPosition(Math.round(x + dx), Math.round(y + dy));
});
ipcMain.on('expand', (e, open) => {
  const bounds = win.getBounds();
  const area = screen.getDisplayMatching(bounds).workArea;
  win.setBounds(fitBounds(bounds, open ? BIG : SMALL, area));
});
ipcMain.on('listen', listen);
ipcMain.on('stop-listening', stopListening);
ipcMain.handle('snapshot', snapshot);
ipcMain.on('retry', () => win.loadURL(`${BASE}/bubble`));
ipcMain.on('open-full', () => shell.openExternal(`${BASE}/voice`));
ipcMain.on('quit', () => app.quit());

// One bubble at a time: opening the app again just opens the bubble.
if (!app.requestSingleInstanceLock()) app.quit();
app.on('second-instance', openBubble);
// macOS sends "activate" when the app is opened again from Spotlight or Finder.
app.on('activate', openBubble);
app.on('will-quit', stopListening);
app.on('window-all-closed', () => app.quit());

app.whenReady().then(() => {
  if (process.platform === 'darwin') app.dock.hide();
  create();
});
