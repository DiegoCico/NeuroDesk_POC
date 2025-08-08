
const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('electronAPI', {
  sendCommand: (cmd) => ipcRenderer.invoke('process-command', cmd)
});
