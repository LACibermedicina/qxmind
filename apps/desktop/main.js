'use strict';
const { app, BrowserWindow, Menu, shell, session, ipcMain } = require('electron');
const path = require('path');
const fs = require('fs');
const { spawn } = require('child_process');
const L = require('./lib');

let win = null, serverProc = null, cfg = null;
const userCfgPath = () => path.join(app.getPath('userData'), 'config.json');
function loadCfg() {
  let bundled = {}, user = {};
  try { bundled = JSON.parse(fs.readFileSync(path.join(__dirname, 'config.json'), 'utf8')); } catch (e) { /* usa padrões */ }
  try { user = JSON.parse(fs.readFileSync(userCfgPath(), 'utf8')); } catch (e) { /* primeira execução */ }
  cfg = L.mergeConfig(bundled, user);
  return cfg;
}
function saveUserCfg(patch) { const cur = (() => { try { return JSON.parse(fs.readFileSync(userCfgPath(), 'utf8')); } catch (e) { return {}; } })(); fs.mkdirSync(path.dirname(userCfgPath()), { recursive: true }); fs.writeFileSync(userCfgPath(), JSON.stringify({ ...cur, ...patch }, null, 2)); }

async function maybeStartLocalServer() {
  if (!cfg.startLocalServer) return;
  const dir = path.resolve(__dirname, cfg.serverDir), script = path.join(dir, 'vsi_server.py');
  if (!fs.existsSync(script)) throw new Error('vsi_server.py não encontrado em ' + dir);
  serverProc = spawn(cfg.python, [script, '--host', '127.0.0.1', '--port', String(cfg.port), '--data', path.join(app.getPath('userData'), 'data')], { cwd: dir, stdio: 'ignore' });
  serverProc.on('exit', () => { serverProc = null; });
  await L.waitPort(cfg.port);
}

function guardNavigation(contents) {
  contents.setWindowOpenHandler(({ url }) => { if (L.isSafeExternal(url)) shell.openExternal(url); return { action: 'deny' }; });
  contents.on('will-navigate', (e, url) => {
    if (url.startsWith('file:')) return;                       // páginas locais (conectar)
    if (!L.sameOrigin(url, cfg.url)) { e.preventDefault(); if (L.isSafeExternal(url)) shell.openExternal(url); }
  });
}
function showConnect(err) {
  const q = err ? `?erro=${encodeURIComponent(err)}&url=${encodeURIComponent(cfg.url)}` : '';
  win.loadFile(path.join(__dirname, 'connect.html'), { search: q.slice(1) });
}
function open(url) { win.loadURL(url).catch(() => { /* did-fail-load trata */ }); }

function createWindow() {
  win = new BrowserWindow({
    width: 1280, height: 820, minWidth: 360, minHeight: 600, backgroundColor: '#0d1a19', title: 'QXMind', icon: path.join(__dirname, 'build', 'icon.png'),
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true, spellcheck: false, webSecurity: true }
  });
  guardNavigation(win.webContents);
  win.webContents.on('did-fail-load', (e, code, desc, url, isMain) => { if (isMain && code !== -3) showConnect(desc); });
  win.on('closed', () => { win = null; });
  open(cfg.url);
}

function buildMenu() {
  const T = [
    { label: 'Aplicativo', submenu: [
      { label: 'Galeria QXMind', accelerator: 'CmdOrCtrl+1', click: () => open(cfg.url) },
      { label: 'Painel de selos (administração)', accelerator: 'CmdOrCtrl+2', click: () => open(cfg.adminUrl) },
      { type: 'separator' }, { label: 'Trocar servidor…', click: () => showConnect() }, { type: 'separator' }, { role: 'quit', label: 'Sair' } ] },
    { label: 'Exibir', submenu: [{ role: 'reload', label: 'Recarregar' }, { role: 'togglefullscreen', label: 'Tela cheia' }, { type: 'separator' }, { role: 'zoomIn', label: 'Aumentar' }, { role: 'zoomOut', label: 'Diminuir' }, { role: 'resetZoom', label: 'Tamanho normal' }] },
    { label: 'Ajuda', submenu: [{ label: 'Atalhos do teclado (?)', click: () => win && win.webContents.executeJavaScript("document.dispatchEvent(new KeyboardEvent('keydown',{key:'?'}))") }] }
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate(T));
}

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.focus(); } });
  ipcMain.handle('cfg:get', () => cfg);
  ipcMain.handle('cfg:set', (e, input) => { const base = L.serverBase(input); saveUserCfg({ url: base + '/static/learn.html', adminUrl: base + '/' }); loadCfg(); open(cfg.url); return true; });
  ipcMain.handle('app:retry', () => { open(cfg.url); return true; });
  app.whenReady().then(async () => {
    loadCfg();
    session.defaultSession.setPermissionRequestHandler((wc, perm, cb) => cb(['media', 'fullscreen', 'clipboard-sanitized-write', 'notifications'].includes(perm)));
    try { await maybeStartLocalServer(); } catch (e) { console.error(e.message); }
    buildMenu(); createWindow();
    app.on('activate', () => { if (!BrowserWindow.getAllWindows().length) createWindow(); });
  });
  app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });
  app.on('before-quit', () => { if (serverProc) serverProc.kill(); });
}
