'use strict';
const { contextBridge, ipcRenderer } = require('electron');
/* API mínima e segura exposta à página (sem acesso ao Node). */
contextBridge.exposeInMainWorld('desktop', {
  isDesktop: true,
  platform: process.platform,
  getConfig: () => ipcRenderer.invoke('cfg:get'),
  setServer: (url) => ipcRenderer.invoke('cfg:set', url),
  retry: () => ipcRenderer.invoke('app:retry')
});
