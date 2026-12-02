// The few things the bubble page may ask the desktop app to do.
const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("bubble", {
  move: (dx, dy) => ipcRenderer.send("move", dx, dy),
  expand: (open) => ipcRenderer.send("expand", Boolean(open)),
  retry: () => ipcRenderer.send("retry"),
  openFull: () => ipcRenderer.send("open-full"),
  quit: () => ipcRenderer.send("quit"),
  // Calls: hear one sentence; onHeard gets {partial}, {final} or {error}.
  listen: () => ipcRenderer.send("listen"),
  stopListening: () => ipcRenderer.send("stop-listening"),
  // A picture of the screen: {image} as a data: URL, or {error}.
  snapshot: () => ipcRenderer.invoke("snapshot"),
  onHeard: (callback) => ipcRenderer.on("heard", (_e, message) => callback(message)),
});
