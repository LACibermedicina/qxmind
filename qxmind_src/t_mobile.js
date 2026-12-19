const fs=require('fs');const src=fs.readFileSync('bundle.js','utf8');
const L={};const app={innerHTML:''};const mem={};
const elStub=()=>({style:{},dataset:{},classList:{add(){},remove(){},toggle(){}},append(){},appendChild(){},remove(){},querySelector(){return null},querySelectorAll(){return[]},addEventListener(){},setAttribute(){},getBoundingClientRect(){return{width:640,height:360}},getContext(){return null}});
global.document={getElementById:id=>id==='app'?app:null,addEventListener:(t,f)=>{(L[t]=L[t]||[]).push(f)},createElement:elStub,querySelector:()=>null,querySelectorAll:()=>[],documentElement:{dataset:{},lang:''},head:{appendChild(){}},body:{append(){}},fullscreenElement:null};
global.window=global;global.addEventListener=(t,f)=>{L['w'+t]=f};global.removeEventListener=()=>{};global.location={hash:'',href:'http://x/'};
Object.defineProperty(global,'navigator',{value:{language:'pt-BR',clipboard:{writeText:()=>Promise.resolve()}},configurable:true});
global.localStorage={getItem:k=>k in mem?mem[k]:null,setItem:(k,v)=>{mem[k]=String(v)},removeItem:k=>{delete mem[k]}};
global.matchMedia=()=>({matches:false});global.requestAnimationFrame=()=>0;global.devicePixelRatio=1;global.URL.createObjectURL=()=>'blob:x';global.URL.revokeObjectURL=()=>{};
global.setInterval=()=>0;const realST=setTimeout;
new Function(src)();
const sleep=ms=>new Promise(r=>realST(r,ms));let bad=0;const ok=(c,l,x)=>{console.log((c?'  OK   ':'  FALHA ')+l+(x?' '+x:''));if(!c)bad++};
const clean=h=>!/undefined|\[object|NaN/.test(h);

global.matchMedia=q=>({matches:/max-width/.test(q),addEventListener(){}});
(async()=>{await sleep(2500);const M=window.__m3d;await M.doLogin('residente@qxmind.demo','demo1234');let h;
 location.hash='#/';await M.render();h=app.innerHTML;
 ok(h.includes('class="bnav"')&&h.includes('data-act="tsearch"')&&h.includes('Início'),'celular: barra de navegação inferior e botão de busca');
 ok(!h.includes('class="scrim"')&&h.includes('class="side hide"'),'celular: menu lateral começa fechado (gaveta)');
 await M.ACT.side();h=app.innerHTML;ok(h.includes('class="scrim"')&&h.includes('class="side "')||h.includes('class="side"'),'celular: abrir o menu mostra a gaveta com fundo escurecido');
 location.hash='#/watch/v1';await M.render();h=app.innerHTML;ok(h.includes('class="pwrap')&&!h.includes('class="scrim"'),'celular: ao navegar a gaveta fecha');
 await M.ACT.tsearch();ok(app.innerHTML.includes('class="search open"'),'celular: busca em tela cheia');
 // atalhos de teclado (desktop)
 global.matchMedia=q=>({matches:false,addEventListener(){}});location.hash='#/';await M.render();h=app.innerHTML;ok(h.includes('data-act="shortcuts"')&&!h.includes('class="scrim"'),'desktop: botão de atalhos e sem gaveta');
 const kd=L.keydown||[];ok(kd.length>=1,'atalhos de teclado registrados');let sought=null;M.S.pl={t:30,rate:1,seek:v=>{sought=v},toggle(){},setRate(){}};M.S.cur=M.allVideos()[0];kd.forEach(f=>f({key:'j',target:{tagName:'BODY'}}));ok(sought===20,'tecla J volta 10 s');kd.forEach(f=>f({key:'l',target:{tagName:'BODY'}}));ok(sought===40,'tecla L avança 10 s');
 sought=null;kd.forEach(f=>f({key:'j',target:{tagName:'INPUT'}}));ok(sought===null,'atalhos ignoram campos de texto');
 console.log(bad?bad+' FALHAS':'CELULAR/DESKTOP OK');process.exit(bad?1:0)})().catch(e=>{console.error('ERRO',e);process.exit(2)});
