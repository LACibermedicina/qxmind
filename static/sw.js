/* Service worker QXMind / QXMind: casca do app offline; a API nunca é guardada em cache. */
const V = 'qxmind-v1';
const SHELL = ['/', '/static/index.html', '/static/app.css', '/static/app.js', '/static/pwa.js', '/static/learn.html', '/static/learn.css', '/static/learn.js',
  '/static/manifest.webmanifest', '/static/learn.webmanifest', '/static/icons/icon-192.png', '/static/icons/icon-512.png', '/static/icons/favicon-32.png'];
const OFFLINE = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sem conexão</title><body style="font-family:system-ui;padding:32px;text-align:center"><h1>Sem conexão</h1><p>Não foi possível falar com o servidor. Verifique a internet e tente novamente.</p><button onclick="location.reload()" style="padding:10px 18px;font-size:16px">Tentar de novo</button></body>';
self.addEventListener('install', e => { e.waitUntil(caches.open(V).then(c => Promise.all(SHELL.map(u => c.add(u).catch(() => null)))).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== V).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET' || u.origin !== location.origin || r.headers.has('range')) return;   // vídeo (Range), POST e outros domínios: direto na rede
  if (u.pathname.startsWith('/api/')) {   // dados vivos: nunca em cache
    e.respondWith(fetch(r).catch(() => new Response(JSON.stringify({ error: 'Sem conexão com o servidor' }), { status: 503, headers: { 'Content-Type': 'application/json' } })));
    return;
  }
  if (r.mode === 'navigate') {   // páginas: rede primeiro, cópia local se offline
    e.respondWith(fetch(r).then(res => { if (res.ok) caches.open(V).then(c => c.put(r, res.clone())); return res; })
      .catch(() => caches.match(r).then(m => m || caches.match(u.pathname.startsWith('/static/learn') ? '/static/learn.html' : '/') ).then(m => m || new Response(OFFLINE, { headers: { 'Content-Type': 'text/html; charset=utf-8' } }))));
    return;
  }
  e.respondWith(caches.match(r).then(hit => {   // arquivos estáticos: usa o cache e atualiza em segundo plano
    const net = fetch(r).then(res => { if (res.ok) caches.open(V).then(c => c.put(r, res.clone())); return res; }).catch(() => hit);
    return hit || net;
  }));
});
