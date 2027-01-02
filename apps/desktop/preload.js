const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("desktop", {
  saveToken: (token) => ipcRenderer.invoke("save-token", token),
  setup: {
    state: () => ipcRenderer.invoke("setup-state"),
    chooseFolder: () => ipcRenderer.invoke("setup-folder"),
    licence: (id) => ipcRenderer.invoke("setup-licence", id),
    start: (ids, token) => ipcRenderer.invoke("setup-start", { ids, token }),
    cancel: () => ipcRenderer.invoke("setup-cancel"),
    onProgress: (listener) => ipcRenderer.on("setup-progress", (event, update) => listener(update)),
  },
});
