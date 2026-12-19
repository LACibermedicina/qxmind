const fs=require('fs');const core=fs.readFileSync('core.js','utf8'),i=core.indexOf('const relLum'),j=core.indexOf('const roleName');
eval(fs.readFileSync('data.js','utf8')+core.slice(i,j)+';globalThis.C={onColor,cRatio,hexRgb,LEVELS,REL};');
const OVC={vessel:'#ff4d6d',nerve:'#ffd23f',plane:'#4cc9f0',tumor:'#b388ff'};
const cols=[...C.LEVELS.map(l=>['nível '+l.n,l.color]),...Object.entries(C.REL).map(([k,v])=>['relação '+k,v.color]),...Object.entries(OVC).map(([k,v])=>['overlay '+k,v]),['preset M3D','#7c6cf0'],['preset Autêntico','#ff7a9c'],['preset Protegido','#3bb4e5'],['desfecho ideal','#22c55e'],['desfecho aceitável','#f59e0b'],['desfecho adverso','#e11d48']];
let bad=0,min=99;for(const[n,c]of cols){const fg=C.onColor(c),r=C.cRatio(C.hexRgb(fg),C.hexRgb(c));min=Math.min(min,r);if(r<4.5){bad++;console.log('FALHA',n,c,fg,r.toFixed(2))}}
// qualquer cor arbitrária de badge definida pelo usuário
let worst=99;for(let k=0;k<3000;k++){const c='#'+[0,0,0].map(()=>Math.floor(Math.random()*256).toString(16).padStart(2,'0')).join('');const r=C.cRatio(C.hexRgb(C.onColor(c)),C.hexRgb(c));worst=Math.min(worst,r)}
console.log('cores de interface verificadas:',cols.length,'| menor contraste:',min.toFixed(2),'| pior caso em 3000 cores aleatórias:',worst.toFixed(2));process.exit(bad||worst<4.5?1:0);
