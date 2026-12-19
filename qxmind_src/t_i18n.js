const fs=require('fs');const T={};new Function('T',fs.readFileSync('i18n.js','utf8'))(T);
const keys=new Set();for(const f of['app1.js','app2.js','app3.js','core.js'])for(const m of fs.readFileSync(f,'utf8').matchAll(/\bt\('([A-Za-z0-9_]+)'\)/g))keys.add(m[1]);
for(const k of['o_ideal','o_ok','o_bad','tm_off','tm_manual','tm_auto','tm_descriptive','trModeHelp_off','trModeHelp_manual','trModeHelp_auto','trModeHelp_descriptive','ovVessel','ovNerve','ovPlane','ovTumor','via_registry','via_embedded','via_server','kbPlay','kbSeek10','kbSeek5','kbFs','kbSubs','kbOv','kbInt','kbTheater','kbSpeed','kbSearch','kbGraph'])keys.add(k);
const miss=[...keys].filter(k=>!T[k]),bad=Object.entries(T).filter(([k,v])=>!Array.isArray(v)||v.length!==3||v.some(x=>typeof x!=='string'||!x)).map(x=>x[0]);
console.log('chaves usadas:',keys.size,'| definidas:',Object.keys(T).length,'| faltando:',miss.join(',')||'nenhuma','| inválidas:',bad.join(',')||'nenhuma');process.exit(miss.length||bad.length?1:0);
