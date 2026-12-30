const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("desktop", {
  saveToken: (token) => ipcRenderer.invoke("save-token", token),
});
