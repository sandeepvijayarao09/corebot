/**
 * @fileoverview The few things the bubble page may ask the desktop app to do,
 * exposed to the page as `window.bubble`.
 */

'use strict';

const {contextBridge, ipcRenderer} = require('electron');

contextBridge.exposeInMainWorld('bubble', {
  /** Moves the window by (dx, dy) pixels. */
  move: (dx, dy) => ipcRenderer.send('move', dx, dy),
  /** Grows the window to show the panel, or shrinks it to the avatar. */
  expand: (open) => ipcRenderer.send('expand', Boolean(open)),
  /** Loads the bubble page again. */
  retry: () => ipcRenderer.send('retry'),
  /** Opens the full voice page in the browser. */
  openFull: () => ipcRenderer.send('open-full'),
  /** Quits the app. */
  quit: () => ipcRenderer.send('quit'),
  /** Hears one sentence; onHeard gets {partial}, {final} or {error}. */
  listen: () => ipcRenderer.send('listen'),
  /** Stops listening. */
  stopListening: () => ipcRenderer.send('stop-listening'),
  /** A picture of the screen: {image} as a data: URL, or {error}. */
  snapshot: () => ipcRenderer.invoke('snapshot'),
  /** Calls back with each thing the listener hears. */
  onHeard: (callback) => {
    ipcRenderer.on('heard', (e, message) => callback(message));
  },
});
