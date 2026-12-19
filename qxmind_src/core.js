/* ===== Núcleo: util, i18n, persistência, sessão JWT segura, selos, permissões ===== */
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
class Raw{constructor(s){this.s=s}}
const raw=s=>new Raw(s);
const one=v=>v instanceof Raw?v.s:Array.isArray(v)?v.map(one).join(''):esc(v);
const html=(st,...v)=>new Raw(st.reduce((a,s,i)=>a+s+(i<v.length?one(v[i]):''),''));
const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];
const store=(st=>({get:(k,d)=>{try{const v=st().getItem(k);return v?JSON.parse(v):d}catch(e){return d}},set:(k,v)=>{try{st().setItem(k,JSON.stringify(v));return true}catch(e){return false}},del:k=>{try{st().removeItem(k)}catch(e){}}}))(()=>localStorage);
const LANGS=['pt','en','es'],LI={pt:0,en:1,es:2};
let LANG='pt';const T={};
const t=k=>{const e=T[k];return e?(e[LI[LANG]]||e[0]):k};
const nm=o=>Array.isArray(o)?(o[LI[LANG]]||o[0]):o;   // nomes multilíngues
const fdate=s=>s?new Date(s).toLocaleDateString(LANG==='pt'?'pt-BR':LANG==='es'?'es-ES':'en-US'):'—';
const fnum=n=>Number(n).toLocaleString(LANG==='pt'?'pt-BR':LANG==='es'?'es-ES':'en-US');
const uid=p=>p+Date.now().toString(36)+Math.random().toString(36).slice(2,6);
const b64u=b=>btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
const b64uStr=s=>b64u(new TextEncoder().encode(s));
const unb64u=s=>Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')+'==='.slice((s.length+3)%4)),c=>c.charCodeAt(0));
const hex=b=>[...new Uint8Array(b)].map(x=>x.toString(16).padStart(2,'0')).join('');
async function sha256(data){const d=typeof data==='string'?new TextEncoder().encode(data):data;return hex(await crypto.subtle.digest('SHA-256',d))}
async function fileHash(f){const M=8388608;if(f.size<=4*M)return{h:await sha256(await f.arrayBuffer()),sampled:false};const t=new TextEncoder().encode(String(f.size)),u=new Uint8Array(2*M+t.length);u.set(new Uint8Array(await f.slice(0,M).arrayBuffer()),0);u.set(new Uint8Array(await f.slice(f.size-M).arrayBuffer()),M);u.set(t,2*M);return{h:await sha256(u),sampled:true}}
/* ----- IndexedDB: chaves não extraíveis e arquivos de vídeo ----- */
const IDB={db:null,open(){return this.db||(this.db=new Promise((res,rej)=>{try{const r=indexedDB.open('m3d-learn',1);r.onupgradeneeded=()=>{r.result.createObjectStore('keys');r.result.createObjectStore('files')};r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error)}catch(e){rej(e)}}))},
 async get(s,k){const d=await this.open();return new Promise((res,rej)=>{const q=d.transaction(s).objectStore(s).get(k);q.onsuccess=()=>res(q.result);q.onerror=()=>rej(q.error)})},
 async put(s,k,v){const d=await this.open();return new Promise((res,rej)=>{const q=d.transaction(s,'readwrite').objectStore(s).put(v,k);q.onsuccess=()=>res();q.onerror=()=>rej(q.error)})}};
const MEMK={};
async function getKey(name,algo,usages){if(MEMK[name])return MEMK[name];let k=null;try{k=await IDB.get('keys',name)}catch(e){}if(!k){k=await crypto.subtle.generateKey(algo,false,usages);try{await IDB.put('keys',name,k)}catch(e){}}return MEMK[name]=k}
/* ----- sessão JWT (HS256, validade de 7 dias) guardada criptografada (AES-GCM) ----- */
const Auth={DAYS:7,
 async sign(p){const h=b64uStr(JSON.stringify({alg:'HS256',typ:'JWT'})),b=b64uStr(JSON.stringify(p)),k=await getKey('jwt',{name:'HMAC',hash:'SHA-256'},['sign','verify']),s=b64u(await crypto.subtle.sign('HMAC',k,new TextEncoder().encode(h+'.'+b)));return h+'.'+b+'.'+s},
 async verify(tok){try{const[h,b,s]=tok.split('.'),k=await getKey('jwt',{name:'HMAC',hash:'SHA-256'},['sign','verify']);if(!await crypto.subtle.verify('HMAC',k,unb64u(s),new TextEncoder().encode(h+'.'+b)))return null;const p=JSON.parse(new TextDecoder().decode(unb64u(b)));return p.exp*1000>Date.now()?p:null}catch(e){return null}},
 async save(tok){const k=await getKey('aes',{name:'AES-GCM',length:256},['encrypt','decrypt']),iv=crypto.getRandomValues(new Uint8Array(12)),ct=await crypto.subtle.encrypt({name:'AES-GCM',iv},k,new TextEncoder().encode(tok));store.set('m3d.session',b64u(iv)+'.'+b64u(ct))},
 async load(){try{const raw=store.get('m3d.session',null);if(!raw)return null;const[iv,ct]=raw.split('.'),k=await getKey('aes',{name:'AES-GCM',length:256},['encrypt','decrypt']),tok=new TextDecoder().decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:unb64u(iv)},k,unb64u(ct)));return await this.verify(tok)}catch(e){return null}},
 async issue(u){const now=Math.floor(Date.now()/1000),p={sub:u.id,name:u.name,role:u.role,iat:now,exp:now+this.DAYS*86400},tok=await this.sign(p);await this.save(tok);return p},
 clear(){store.del('m3d.session')},
 async hashPw(pw,salt){const k=await crypto.subtle.importKey('raw',new TextEncoder().encode(pw),'PBKDF2',false,['deriveBits']);return hex(await crypto.subtle.deriveBits({name:'PBKDF2',hash:'SHA-256',salt:unb64u(salt),iterations:100000},k,256))},
 newSalt(){return b64u(crypto.getRandomValues(new Uint8Array(16)))}};
/* ----- estado persistente ----- */
const DBK='m3d.learn.v1';let DB=null;
const defaultSettings=()=>({transcription:'manual',gate:true,requireSealPublic:false,sealDefault:true,defaultVis:'public',lang:'pt'});
function seedComments(){return[{id:'c1',vid:'v1',user:'u5',name:'Residente Ana Ribeiro',t:95,text:'Por que a rotação de 30 a 45 graus e não mais?',ts:'2026-02-01T10:00:00Z',likes:3,replies:[{name:'Dra. Helena Prado',text:'Acima disso a drenagem jugular piora e perde-se o corredor para a fissura.',ts:'2026-02-01T12:00:00Z'}]},
 {id:'c2',vid:'v2',user:'u6',name:'Interno Lucas Faria',t:260,text:'O clipe temporário tem tempo máximo recomendado?',ts:'2026-02-10T09:30:00Z',likes:5,replies:[]},{id:'c3',vid:'v4',user:'u5',name:'Residente Ana Ribeiro',t:300,text:'Como é feita a escolha da corrente na estimulação cortical?',ts:'2026-03-02T15:00:00Z',likes:2,replies:[]}]}
/* ----- modo servidor: contas, dados compartilhados e vídeos ficam no servidor (SQLite) ----- */
const SRV={on:false,logged:false,csrf:null,v:0,base:null,ubase:'',busy:false,again:false,uninit:false,me:null};
const jclone=x=>JSON.parse(JSON.stringify(x));
const SHARED_KEYS=['edges','comments','seals','settings','kb','levels'];
const SEED_SEALS=(()=>{const s={};VIDEOS.forEach(v=>{if(v.seal&&v.seal!=='none')s[v.id]={status:v.seal,ref:'S'+v.id.toUpperCase()+'KX7',sha256:null,ts:v.date+'T12:00:00Z',layers:['sha256+data','selo visível','dct (servidor)'],demo:true}});return s})();
async function srvApi(path,o={}){const h={};if(o.body!==undefined&&!o.raw)h['Content-Type']='application/json';if(SRV.csrf)h['X-CSRF-Token']=SRV.csrf;
 const r=await fetch(path,{method:o.method||(o.body!==undefined?'POST':'GET'),headers:h,credentials:'same-origin',body:o.raw?o.body:(o.body!==undefined?JSON.stringify(o.body):undefined)});
 let j={};try{j=await r.json()}catch(e){}if(!r.ok){const e=new Error(j.error||('Erro '+r.status));e.status=r.status;throw e}return j}
async function srvDetect(){try{const r=await fetch('/api/install/status',{credentials:'same-origin'});if(!r.ok||!(r.headers.get('content-type')||'').includes('json'))return false;const j=await r.json();if(typeof j.installed!=='boolean')return false;SRV.on=j.installed;
 if(SRV.on){const m=await fetch('/api/me',{credentials:'same-origin'});if(m.ok){const x=await m.json();SRV.logged=true;SRV.csrf=x.csrf}}return SRV.on}catch(e){return false}}
function defaultsShared(){return{edges:EDGES.map(e=>({a:e[0],b:e[1],type:e[2]})),comments:seedComments(),seals:jclone(SEED_SEALS),settings:defaultSettings(),kb:jclone(KB),levels:jclone(LEVELS)}}
function shapeDB(sh,ud){const d=defaultsShared(),o={v:1,custom:jclone(sh.custom||[]),ovr:jclone(sh.ovr||{}),users:[],views:(DB&&DB.views)||{}};for(const k of SHARED_KEYS)o[k]=sh[k]!==undefined?jclone(sh[k]):d[k];
 o.fav=ud.fav||{};o.prog=ud.prog||{};o.hist=ud.hist||[];o.follows=ud.follows||{};o.playlists=ud.playlists||[];o.consent=ud.consent||{};o.sim=ud.sim||{};o.maps=ud.maps||{};return o}
const vclean=v=>{const c=Object.assign({},v);for(const k of['sealInfo','seal','_prepped','_prepKey','views'])delete c[k];return c};
const sharedOf=d=>{const o={custom:d.custom.map(vclean),ovr:d.ovr};for(const k of SHARED_KEYS)o[k]=d[k];return o};
const userDoc=()=>({fav:DB.fav,prog:DB.prog,hist:DB.hist,follows:DB.follows,playlists:DB.playlists,consent:DB.consent,sim:DB.sim,maps:DB.maps||{}});
function ensureAuthors(){DB.custom.forEach(v=>{if(v.author&&!AUTHORS.some(a=>a.id===v.author))AUTHORS.push({id:v.author,name:v.authorName||'—',spec:['','','']})})}
async function srvLoad(){const r=await srvApi('/api/learn/state');let sh=r.shared.data,ud=r.user.data;SRV.me=r.me;
 if(!r.shared.v){if(r.me.role==='admin'){const x=await srvApi('/api/learn/sync',{body:{init:defaultsShared()}});sh=x.data;SRV.v=x.v;SRV.uninit=false}else{SRV.uninit=true;sh={};SRV.v=0}}else{SRV.v=r.shared.v;SRV.uninit=false}
 DB=shapeDB(sh,ud);SRV.base=jclone(sharedOf(DB));SRV.ubase=JSON.stringify(userDoc());
 auth.user={id:'s'+r.me.id,name:r.me.name,email:r.me.email,role:r.me.role,author:'s'+r.me.id,active:true};
 ensureAuthors();if(['admin','author','prof'].includes(auth.user.role)&&!AUTHORS.some(a=>a.id===auth.user.author))AUTHORS.push({id:auth.user.author,name:auth.user.name,spec:['','','']});VCACHE=null}
function srvDiff(){const B=SRV.base,ch={},J=JSON.stringify;
 const bm=new Map(B.custom.map(v=>[v.id,J(v)])),cm=new Map(DB.custom.map(v=>[v.id,vclean(v)])),up=[],del=[];cm.forEach((v,id)=>{if(bm.get(id)!==J(v))up.push(v)});bm.forEach((_,id)=>{if(!cm.has(id))del.push(id)});if(up.length||del.length)ch.custom={up,del};
 const set={};for(const k of Object.keys(DB.ovr))if(J(DB.ovr[k])!==J(B.ovr[k]))set[k]=DB.ovr[k];if(Object.keys(set).length)ch.ovr={set};
 const ek=e=>e.a+'|'+e.b+'|'+e.type,be=new Map(B.edges.map(e=>[ek(e),e])),ce=new Map(DB.edges.map(e=>[ek(e),e])),ea=[],ed=[];ce.forEach((e,k)=>{if(!be.has(k))ea.push(e)});be.forEach((e,k)=>{if(!ce.has(k))ed.push(e)});if(ea.length||ed.length)ch.edges={add:ea,del:ed};
 const bc=new Map(B.comments.map(c=>[c.id,J(c)])),cu=[],cd=[];DB.comments.forEach(c=>{if(bc.get(c.id)!==J(c))cu.push(c)});bc.forEach((_,id)=>{if(!DB.comments.some(c=>c.id===id))cd.push(id)});if(cu.length||cd.length)ch.comments={up:cu,del:cd};
 const ss={};for(const k of Object.keys(DB.seals))if(J(DB.seals[k])!==J(B.seals[k]))ss[k]=DB.seals[k];if(Object.keys(ss).length)ch.seals={set:ss};
 for(const k of['settings','kb','levels'])if(J(DB[k])!==J(B[k]))ch[k]=DB[k];return ch}
function srvApply(data,v){SRV.v=v;const before=JSON.stringify(sharedOf(DB));DB=shapeDB(data,userDoc());SRV.base=jclone(sharedOf(DB));ensureAuthors();VCACHE=null;return before!==JSON.stringify(SRV.base)}
async function srvSave(){if(SRV.busy){SRV.again=true;return}SRV.busy=true;
 try{const ch=srvDiff();if(Object.keys(ch).length){if(SRV.uninit)toast(t('galleryUninit'));else{const r=await srvApi('/api/learn/sync',{body:{changes:ch}});const changed=srvApply(r.data,r.v);if(r.rejected&&r.rejected.length)toast(r.rejected[0]);if(changed&&typeof render==='function'&&!S.up&&parseRoute().r!=='watch')render()}}
  const us=JSON.stringify(userDoc());if(us!==SRV.ubase){await srvApi('/api/learn/user',{method:'PUT',body:{data:userDoc()}});SRV.ubase=us}}
 catch(e){console.warn(e);if(e.status===401){SRV.logged=false;auth.user=null;render()}else toast(String(e.message||e))}
 finally{SRV.busy=false;if(SRV.again){SRV.again=false;srvSave()}}}
async function srvPull(){if(SRV.busy||SRV.pulling||!SRV.logged)return;SRV.pulling=true;
 try{const r=await srvApi('/api/learn/state?v='+SRV.v);if(r.changed&&r.shared.v!==SRV.v&&!Object.keys(srvDiff()).length){const ch=srvApply(r.shared.data,r.shared.v);if(ch&&!S.up&&parseRoute().r!=='watch')render()}}
 catch(e){if(e.status===401){SRV.logged=false;auth.user=null;render()}}finally{SRV.pulling=false}}
function srvUpload(id,file,onp){const ext=((file.name||'').split('.').pop()||'mp4').toLowerCase(),url='/api/learn/files/'+id+'?ext='+encodeURIComponent(ext);
 if(typeof XMLHttpRequest==='undefined'||window.__M3D_PREVIEW)return srvApi(url,{method:'PUT',body:file,raw:true});
 return new Promise((res,rej)=>{const x=new XMLHttpRequest();x.open('PUT',url);x.withCredentials=true;x.setRequestHeader('X-CSRF-Token',SRV.csrf||'');x.setRequestHeader('Content-Type','application/octet-stream');x.upload.onprogress=e=>{if(e.lengthComputable&&onp)onp(Math.round(e.loaded*100/e.total))};x.onload=()=>{let j={};try{j=JSON.parse(x.responseText)}catch(e){}x.status<300?res(j):rej(new Error(j.error||('Erro '+x.status)))};x.onerror=()=>rej(new Error('Falha de rede'));x.send(file)})}
async function initDB(){
 if(SRV.on){if(SRV.logged){try{await srvLoad()}catch(e){SRV.logged=false;DB=shapeDB({},{})}}else DB=shapeDB({},{});return DB}
 let d=store.get(DBK,null);
 if(!d){const salt=Auth.newSalt();const users=[];for(const u of DEMO_USERS){const s=Auth.newSalt();users.push({...u,salt:s,hash:await Auth.hashPw('demo1234',s),active:true,created:'2026-01-01'})}
  const seals={};VIDEOS.forEach(v=>{if(v.seal!=='none')seals[v.id]={status:v.seal,ref:'S'+v.id.toUpperCase()+'KX7',sha256:null,ts:v.date+'T12:00:00Z',layers:['sha256+data','selo visível','dct (servidor)'],demo:true}});
  d={v:1,custom:[],ovr:{},edges:EDGES.map(e=>({a:e[0],b:e[1],type:e[2]})),comments:seedComments(),playlists:[],fav:{},prog:{},hist:[],follows:{},users,consent:{},settings:defaultSettings(),kb:JSON.parse(JSON.stringify(KB)),levels:JSON.parse(JSON.stringify(LEVELS)),seals,sim:{},views:{}}}
 DB=d;return d}
let saveT=null;const save=()=>{clearTimeout(saveT);if(SRV.on&&SRV.logged){saveT=setTimeout(()=>srvSave(),350);return}saveT=setTimeout(()=>{if(!store.set(DBK,DB))console.warn('armazenamento cheio')},150)};
/* vídeos = demonstração + overrides + enviados */
let VCACHE=null;const dirty=()=>{VCACHE=null;save()};
function allVideos(){if(VCACHE)return VCACHE;const base=VIDEOS.map(v=>Object.assign(v,DB.ovr[v.id]||{}));const out=base.concat(DB.custom);out.forEach(v=>{const s=DB.seals[v.id];v.sealInfo=s||null;v.seal=s?s.status:'none';if(v.kind!=='file')v.kind=v.kind||'demo';prep(v)});return VCACHE=out}
const getV=id=>allVideos().find(v=>v.id===id);
const auth={user:null,
 get role(){return this.user?this.user.role:null},
 is(...r){return this.user&&r.includes(this.user.role)}};
const can={
 upload:()=>auth.is('admin','author','prof'),
 admin:()=>auth.is('admin'),
 edit:v=>auth.user&&(auth.is('admin')||(v&&v.owner===auth.user.id)||(auth.is('author')&&v&&v.author===auth.user.author)),
 graph:()=>auth.is('admin','author','prof'),
 view:v=>v.vis==='public'||!!can.edit(v)
};
/* cor do texto com contraste mínimo 4.5:1 sobre qualquer fundo (WCAG AA) */
const relLum=([r,g,b])=>{const f=v=>{v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)};return .2126*f(r)+.7152*f(g)+.0722*f(b)};
const hexRgb=h=>{const m=/^#([0-9a-f]{6})$/i.exec(h||'');return m?[0,2,4].map(i=>parseInt(m[1].slice(i,i+2),16)):null};
const cRatio=(a,b)=>{const la=relLum(a),lb=relLum(b),hi=Math.max(la,lb),lo=Math.min(la,lb);return(hi+.05)/(lo+.05)};
const onColor=bg=>{const c=hexRgb(bg);if(!c)return'#fff';return cRatio(c,[255,255,255])>=cRatio(c,[0,0,0])?'#ffffff':'#000000'};
const cs=bg=>'background:'+bg+';color:'+onColor(bg);
const roleName=id=>nm((ROLES.find(r=>r.id===id)||{}).name||id);
const maxLevelFor=role=>({intern:2,other:2,resident:4}[role]||5);
const lvlColor=n=>(DB.levels.find(l=>l.n===n)||DB.levels[0]).color;
const lvlName=n=>nm((DB.levels.find(l=>l.n===n)||DB.levels[0]).name);
const ROMAN=['','I','II','III','IV','V'];
function progress(id){return DB.prog[id]||0}
function setProgress(id,frac,t){const p=Math.max(DB.prog[id]||0,Math.min(1,frac));DB.prog[id]=p;DB.hist=[{id,ts:Date.now(),t}].concat(DB.hist.filter(h=>h.id!==id)).slice(0,60);save()}
function matchesFilters(v,F){
 if(F.area&&v.area&&v.area!==F.area&&v.area!==undefined)return false;
 if(F.sub&&v.sub!==F.sub)return false;if(F.type&&v.type!==F.type)return false;
 if(F.seal==='valid'&&v.seal!=='valid')return false;if(F.seal==='none'&&v.seal!=='none')return false;if(F.seal==='revoked'&&v.seal!=='revoked')return false;
 if(F.vis&&F.vis!=='all'&&v.vis!==F.vis)return false;if(F.tech&&v.tech!==F.tech)return false;if(F.author&&v.author!==F.author)return false;
 if(F.tag&&!(v.tags||[]).some(x=>norm(x)===norm(F.tag)))return false;if(F.level&&v.lvl>F.level)return false;return true}
