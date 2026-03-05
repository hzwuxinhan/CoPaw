import { contextBridge, ipcRenderer } from "electron";

contextBridge.exposeInMainWorld("electronAPI", {
  platform: process.platform,
  getVersion: () => ipcRenderer.invoke("get-version"),
  openExternal: (url: string) => ipcRenderer.invoke("open-external", url),
  arenaLogin: () => ipcRenderer.invoke("arena:login"),
  selectFolder: () => ipcRenderer.invoke("select-folder"),
  onDocumentDetected: (
    cb: (_event: unknown, data: { type: string; filePath?: string; url?: string }) => void,
  ) => {
    ipcRenderer.on("document:detected", cb);
    return () => ipcRenderer.removeListener("document:detected", cb);
  },
});
