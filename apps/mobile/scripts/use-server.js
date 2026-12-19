#!/usr/bin/env node
/* Aponta o app para o servidor QXMind (modo conectado): node scripts/use-server.js https://selos.suaempresa.com.br */
'use strict';
const fs = require('fs'), path = require('path');
const file = path.join(__dirname, '..', 'capacitor.config.json');
function apply(cfg, input) {
  if (!input || input === '--bundled') { delete cfg.server.url; delete cfg.server.cleartext; return cfg; }
  let s = String(input).trim(); if (!/^https?:\/\//i.test(s)) s = 'https://' + s;
  const u = new URL(s);
  cfg.server.url = u.origin + '/static/learn.html';
  if (u.protocol === 'http:') cfg.server.cleartext = true; else delete cfg.server.cleartext;
  return cfg;
}
module.exports = { apply };
if (require.main === module) {
  const cfg = JSON.parse(fs.readFileSync(file, 'utf8')); apply(cfg, process.argv[2]);
  fs.writeFileSync(file, JSON.stringify(cfg, null, 2) + '\n');
  console.log(cfg.server.url ? 'App conectado ao servidor: ' + cfg.server.url : 'App no modo local (offline, dados no aparelho).');
  console.log('Agora rode: npx cap sync');
}
