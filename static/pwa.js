/* Registro do service worker e convite para instalar o app (desktop e celular). */
(function () {
  'use strict';
  if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1')) {
    window.addEventListener('load', function () { navigator.serviceWorker.register('/sw.js').catch(function () {}); });
  }
  var deferred = null, KEY = 'm3d.pwa.dismissed';
  function bar(text, actionLabel, action) {
    if (localStorage.getItem(KEY) || document.getElementById('pwa-bar')) return;
    var d = document.createElement('div');
    d.id = 'pwa-bar';
    d.setAttribute('role', 'dialog');
    d.style.cssText = 'position:fixed;left:12px;right:12px;bottom:calc(12px + env(safe-area-inset-bottom,0px));z-index:90;max-width:460px;margin:auto;background:#1e2a5a;color:#fff;border-radius:16px;padding:12px 14px;display:flex;gap:10px;align-items:center;box-shadow:0 12px 30px #0006;font:600 14px system-ui';
    var s = document.createElement('span'); s.textContent = text; s.style.flex = '1'; d.appendChild(s);
    if (action) { var b = document.createElement('button'); b.textContent = actionLabel; b.style.cssText = 'border:0;border-radius:12px;padding:8px 14px;font:700 14px system-ui;background:#fff;color:#1e2a5a;cursor:pointer'; b.onclick = function () { action(); d.remove(); }; d.appendChild(b); }
    var x = document.createElement('button'); x.textContent = '✕'; x.setAttribute('aria-label', 'Fechar'); x.style.cssText = 'border:0;background:transparent;color:#fff;font-size:18px;cursor:pointer;padding:4px 8px'; x.onclick = function () { localStorage.setItem(KEY, '1'); d.remove(); }; d.appendChild(x);
    document.body.appendChild(d);
  }
  window.addEventListener('beforeinstallprompt', function (e) { e.preventDefault(); deferred = e; bar('Instale o app para abrir como programa, em tela cheia.', 'Instalar', function () { deferred.prompt(); deferred = null; }); });
  window.addEventListener('appinstalled', function () { var b = document.getElementById('pwa-bar'); if (b) b.remove(); });
  var ios = /iphone|ipad|ipod/i.test(navigator.userAgent) && !window.MSStream, standalone = window.matchMedia('(display-mode: standalone)').matches || navigator.standalone;
  if (ios && !standalone) window.addEventListener('load', function () { setTimeout(function () { bar('No iPhone/iPad: toque em Compartilhar e depois em “Adicionar à Tela de Início”.'); }, 2500); });
})();
