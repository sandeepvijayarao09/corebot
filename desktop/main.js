// Corebot Bubble: a round avatar that floats over every app, like a chat head.
// Click it to show the conversation below it; drag it anywhere.
// The page itself is served by the Corebot server at /bubble.
const { app, BrowserWindow, desktopCapturer, ipcMain, screen, shell, systemPreferences } = require("electron");
const { spawn } = require("node:child_process");
const path = require("node:path");

const BASE = process.env.COREBOT_URL || "http://127.0.0.1:8787";
const SMALL = { width: 96, height: 96 };
const BIG = { width: 360, height: 560 };
let win;

function create() {
  const area = screen.getPrimaryDisplay().workArea;
  win = new BrowserWindow({
    ...SMALL,
    x: area.x + area.width - SMALL.width - 24,
    y: area.y + 80,
    frame: false,
    transparent: true,
    backgroundColor: "#00000000",
    hasShadow: false,
    resizable: false,
    maximizable: false,
    fullscreenable: false,
    skipTaskbar: true,
    alwaysOnTop: true,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      sandbox: true,
    },
  });
  // Above other apps, including full-screen ones, on every desktop.
  win.setAlwaysOnTop(true, "screen-saver");
  win.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  // Only the Corebot server may load in this window.
  win.webContents.on("will-navigate", (e, url) => { if (!url.startsWith(BASE)) e.preventDefault(); });
  win.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  // If Corebot isn't running yet, show a grey bubble and keep retrying.
  win.webContents.on("did-fail-load", (_e, _code, _desc, url) => {
    if (url.startsWith(BASE)) win.loadFile(path.join(__dirname, "offline.html"));
  });
  win.loadURL(BASE + "/bubble");
}

ipcMain.on("move", (_e, dx, dy) => {
  const [x, y] = win.getPosition();
  win.setPosition(Math.round(x + dx), Math.round(y + dy));
});

// Grow or shrink around the avatar, staying on screen.
ipcMain.on("expand", (_e, open) => {
  const b = win.getBounds();
  const size = open ? BIG : SMALL;
  const area = screen.getDisplayMatching(b).workArea;
  const x = Math.round(b.x + b.width / 2 - size.width / 2);
  win.setBounds({
    x: Math.min(Math.max(x, area.x), area.x + area.width - size.width),
    y: Math.min(Math.max(b.y, area.y), area.y + area.height - size.height),
    ...size,
  });
});

// Listening for calls: corebot-listen hears one sentence with Apple's speech
// recognition and exits. Each line it prints goes to the page.
const LISTEN = process.env.COREBOT_LISTEN || path.join(__dirname, "listen", "corebot-listen");
let listener = null;
function stopListening() {
  listener?.kill();
  listener = null;
}
ipcMain.on("listen", () => {
  stopListening();
  const child = spawn(LISTEN, [], { stdio: ["ignore", "pipe", "ignore"] });
  listener = child;
  let buffered = "";
  child.stdout.on("data", (chunk) => {
    buffered += chunk;
    const lines = buffered.split("\n");
    buffered = lines.pop();
    for (const line of lines) {
      try { win?.webContents.send("heard", JSON.parse(line)); } catch {}
    }
  });
  child.on("error", () => win?.webContents.send("heard", { error: "The listening helper is missing. Run desktop/listen/build.sh." }));
  child.on("exit", () => { if (listener === child) listener = null; });
});
ipcMain.on("stop-listening", stopListening);
app.on("will-quit", stopListening);

// Screen: a picture of the display the bubble is on, without the bubble.
const NO_SCREEN = "Corebot Bubble isn't allowed to see your screen. Turn it on in System Settings → " +
  "Privacy & Security → Screen & System Audio Recording, then close and reopen the bubble.";
ipcMain.handle("snapshot", async () => {
  if (process.platform === "darwin" && systemPreferences.getMediaAccessStatus("screen") === "denied") {
    return { error: NO_SCREEN };
  }
  const display = screen.getDisplayMatching(win.getBounds());
  const scale = Math.min(1, 1600 / display.size.width);
  const size = { width: Math.round(display.size.width * scale), height: Math.round(display.size.height * scale) };
  win.setContentProtection(true);  // leave the bubble itself out of the picture
  try {
    const sources = await desktopCapturer.getSources({ types: ["screen"], thumbnailSize: size });
    const source = sources.find((s) => s.display_id === String(display.id)) || sources[0];
    if (!source || source.thumbnail.isEmpty()) return { error: NO_SCREEN };
    return { image: "data:image/jpeg;base64," + source.thumbnail.toJPEG(75).toString("base64") };
  } catch {
    return { error: NO_SCREEN };
  } finally {
    win.setContentProtection(false);
  }
});

ipcMain.on("retry", () => win.loadURL(BASE + "/bubble"));
ipcMain.on("open-full", () => shell.openExternal(BASE + "/voice"));
ipcMain.on("quit", () => app.quit());

// One bubble at a time: opening the app again just opens the bubble.
if (!app.requestSingleInstanceLock()) app.quit();
function openBubble() {
  win?.show();
  win?.webContents.executeJavaScript("typeof setOpen === 'function' && setOpen(true)").catch(() => {});
}
app.on("second-instance", openBubble);
// macOS sends "activate" when you open the app again from Spotlight or Finder.
app.on("activate", openBubble);

app.whenReady().then(() => {
  if (process.platform === "darwin") app.dock.hide();
  create();
});
app.on("window-all-closed", () => app.quit());
