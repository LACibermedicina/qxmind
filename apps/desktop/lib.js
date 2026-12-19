'use strict';
/* Funções puras do aplicativo desktop (testáveis sem o Electron). */
const net = require('net');
const DEFAULTS = { url: 'http://127.0.0.1:8080/static/learn.html', adminUrl: 'http://127.0.0.1:8080/', startLocalServer: false, serverDir: '../..', port: 8080, python: 'python3' };
function mergeConfig(...layers) { return Object.assign({}, DEFAULTS, ...layers.filter(l => l && typeof l === 'object')); }
function normalizeUrl(input) {
  let s = String(input || '').trim();
  if (!s) throw new Error('Informe o endereço do servidor');
  if (/^(javascript|data|file|vbscript|ftp|blob):/i.test(s)) throw new Error('Use http:// ou https://');
  if (!/^https?:\/\//i.test(s)) s = (/^(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/i.test(s) ? 'http://' : 'https://') + s;
  let u;
  try { u = new URL(s); } catch (e) { throw new Error('Endereço inválido'); }
  if (!/^https?:$/.test(u.protocol)) throw new Error('Use http:// ou https://');
  return u;
}
/* base do servidor a partir de qualquer URL digitada */
function serverBase(input) { const u = normalizeUrl(input); return u.origin; }
function sameOrigin(a, b) { try { return new URL(a).origin === new URL(b).origin; } catch (e) { return false; } }
function isSafeExternal(url) { try { return /^(https?:|mailto:)$/.test(new URL(url).protocol); } catch (e) { return false; } }
function waitPort(port, host = '127.0.0.1', timeoutMs = 20000) {
  return new Promise((resolve, reject) => {
    const t0 = Date.now();
    (function tryOnce() {
      const s = net.connect(port, host);
      s.once('connect', () => { s.destroy(); resolve(true); });
      s.once('error', () => { s.destroy(); if (Date.now() - t0 > timeoutMs) reject(new Error('Servidor não respondeu na porta ' + port)); else setTimeout(tryOnce, 300); });
    })();
  });
}
module.exports = { DEFAULTS, mergeConfig, normalizeUrl, serverBase, sameOrigin, isSafeExternal, waitPort };
