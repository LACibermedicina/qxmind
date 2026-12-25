/* Teste de ponta a ponta da galeria no modo servidor: executa o learn.js servido de verdade contra o servidor real.
   Uso (feito por test_web_e2e.py): STEP=admin|author|intern|admin2 PORT=... EMAIL=... PASSWORD=... node tests/e2e_gallery.js */
const fs=require('fs'),path=require('path');
const BASE='http://127.0.0.1:'+process.env.PORT,STEP=process.env.STEP;
const src=fs.readFileSync(path.join(__dirname,'..','static','learn.js'),'utf8');
let COOKIE='';const realFetch=fetch;
global.fetch=async(p,o={})=>{const h={...(o.headers||{})};if(COOKIE)h.Cookie=COOKIE;const r=await realFetch(String(p).startsWith('/')?BASE+p:p,{...o,headers:h});const sc=r.headers.get('set-cookie');if(sc){const c=sc.split(';')[0];COOKIE=/Max-Age=0/i.test(sc)?'':c}return r};
const L={};const app={innerHTML:''};const mem={};
const elStub=()=>({style:{},dataset:{},classList:{add(){},remove(){},toggle(){}},append(){},appendChild(){},remove(){},querySelector(){return null},querySelectorAll(){return[]},addEventListener(){},setAttribute(){},getBoundingClientRect(){return{width:640,height:360,left:0,top:0}},getContext(){return new Proxy({},{get:()=>()=>({}),set:()=>true})},focus(){},click(){}});
global.document={getElementById:id=>id==='app'?app:null,addEventListener:(t,f)=>{(L[t]=L[t]||[]).push(f)},createElement:t=>{const e=elStub();if(t==='video')Object.defineProperty(e,'src',{set(){setTimeout(()=>e.onerror&&e.onerror(),0)}});return e},querySelector:()=>null,querySelectorAll:()=>[],documentElement:{dataset:{},lang:''},head:{appendChild(){}},body:{append(){}},fullscreenElement:null,hidden:false};
global.window=global;global.addEventListener=(t,f)=>{L['w'+t]=f};global.removeEventListener=()=>{};global.location={hash:'',href:BASE+'/static/learn.html'};
Object.defineProperty(global,'navigator',{value:{language:'pt-BR',clipboard:{writeText:()=>Promise.resolve()}},configurable:true});
global.localStorage={getItem:k=>k in mem?mem[k]:null,setItem:(k,v)=>{mem[k]=String(v)},removeItem:k=>{delete mem[k]}};
global.matchMedia=()=>({matches:false,addEventListener(){}});global.requestAnimationFrame=()=>0;global.devicePixelRatio=1;global.URL.createObjectURL=()=>'blob:x';global.URL.revokeObjectURL=()=>{};global.setInterval=()=>0;
new Function(src)();
const sleep=ms=>new Promise(r=>setTimeout(r,ms));let bad=0;const ok=(c,l,x)=>{console.log('  '+(c?'OK    ':'FALHA ')+STEP+': '+l+(x?'  '+x:''));if(!c)bad++};
const J=async p=>(await fetch(p)).json();
const SRT='1\n00:00:01,000 --> 00:00:04,000\nPaciente em decúbito dorsal com a cabeça fixada em três pontos.\n\n2\n00:00:40,000 --> 00:00:44,000\nAgora a incisão atrás da linha do cabelo.\n\n3\n00:01:36,000 --> 00:01:41,000\nFaça a craniotomia com o craniótomo e irrigue sempre.\n\n4\n00:02:50,000 --> 00:02:56,000\nAbra a dura-máter em forma de C e identifique a veia sylviana.\n\n5\n00:04:40,000 --> 00:04:46,000\nPara finalizar, o fechamento da dura e a fixação do retalho com placas.';
(async()=>{await sleep(1200);const M=window.__m3d;
 ok(M.SRV.on===true,'o app detecta o servidor e usa o modo servidor');
 await M.render();ok(app.innerHTML.includes('data-form="login"')&&!app.innerHTML.includes('data-act="demo"')&&app.innerHTML.includes('id="sso"')&&app.innerHTML.includes('id="lgs2"'),'sem login: tela de entrada do servidor (provedores, e-mail e senha; sem contas de demonstração)');
 if(STEP==='admin')await M.doLogin(process.env.EMAIL,'senha-errada-000'),ok(!M.auth.user,'senha errada é recusada pelo servidor');
 await M.doLogin(process.env.EMAIL,process.env.PASSWORD);
 ok(M.auth.user&&M.auth.user.email===process.env.EMAIL&&M.SRV.logged,'login com a conta do servidor',M.auth.user&&M.auth.user.role);
 ok(M.allVideos().length>=15&&M.DB.comments.length>=3&&M.DB.edges.length>=10,'galeria carregada (vídeos de demonstração, comentários e relações)');
 const st=await J('/api/learn/state');
 if(STEP==='admin'){
  ok(M.auth.user.role==='admin'&&st.shared.v>=1,'administrador inicializa a galeria no servidor',' v'+st.shared.v);
  M.DB.settings.transcription='auto';await M.srvSave();ok((await J('/api/learn/state')).shared.data.settings.transcription==='auto','configuração alterada pelo administrador chega ao servidor');
  await M.render();ok(app.innerHTML.includes('class="grid"')&&!/undefined|\[object|NaN/.test(app.innerHTML),'página inicial renderiza sem erros');
  location.hash='#/admin/users';await M.render();ok(app.innerHTML.includes('painel do servidor'),'usuários são gerenciados no painel do servidor');
  await M.ACT.logout();ok(!M.auth.user&&!M.SRV.logged&&app.innerHTML.includes('data-form="login"'),'sair encerra a sessão no servidor');
  ok((await fetch('/api/me')).status===401,'sessão realmente encerrada (/api/me → 401)');
 }
 if(STEP==='author'){
  ok(M.auth.user.role==='author','papel de autor vindo do servidor');
  const bytes=new Uint8Array(150000).map((_,i)=>(i*13)%251),vf=Object.assign(new Blob([bytes],{type:'video/mp4'}),{name:'IMG_9_pterional.mp4'}),cf={name:'legendas.srt',type:'text/plain',size:100,text:async()=>SRT};
  const U=M.S.up=M.newUp();U.files=[vf,cf];U.dur=300;await M.autoAnalyze();
  ok(U.an.done&&U.steps.length>=4&&U.proc==='Craniotomia pterional'&&U.sealMode==='new','envio: etapas, procedimento e selo detectados automaticamente',U.steps.length+' etapas');
  Object.assign(U,{c1:true,c2:true,c3:true});await M.ACT.publish();await sleep(900);
  const v=M.DB.custom.at(-1);ok(v&&v.src&&v.src.startsWith('/api/learn/files/')&&v.owner==='s'+M.SRV.me.id,'vídeo publicado com endereço no servidor e dono correto',v&&v.src);
  const sh=(await J('/api/learn/state')).shared.data,sv=sh.custom.find(x=>x.id===v.id);
  ok(sv&&sv.steps.length===v.steps.length&&sh.seals[v.id]&&sh.seals[v.id].status==='valid','vídeo, etapas e selo gravados no banco do servidor');
  const ref=require('crypto').createHash('sha256').update(Buffer.from(bytes)).digest('hex');
  ok(sh.seals[v.id].sha256===ref&&sh.seals[v.id].verified===true,'selo associado ao hash SHA-256 do arquivo guardado no servidor (conferido)',ref.slice(0,12)+'…');
  const rg=await fetch('/api/learn/files/'+v.id,{headers:{Range:'bytes=100-199'}});ok(rg.status===206&&(await rg.arrayBuffer()).byteLength===100,'o arquivo é servido com Range (206) para o player');
  M.DB.edges.push({a:'v1',b:'v3',type:'next'});await M.srvSave();ok((await J('/api/learn/state')).shared.data.edges.some(e=>e.a==='v1'&&e.b==='v3'),'autor edita o fluxograma e o servidor aceita');
  location.hash='#/watch/'+v.id;await M.render();ok(app.innerHTML.includes('id="phost"')&&app.innerHTML.includes('Selo de autenticidade'),'página do vídeo publicado abre com o painel do selo');
 }
 if(STEP==='intern'){
  ok(M.auth.user.role==='other','estagiário/“outro” sem permissão de publicar');
  const pub=M.allVideos().find(x=>x._custom);ok(!!pub&&M.visible().some(x=>x.id===pub.id),'vê o vídeo publicado pela autora (compartilhado entre contas)',pub&&pub.title[0]);
  location.hash='#/watch/'+pub.id;await M.render();ok(app.innerHTML.includes('id="phost"')&&/clean/.test('clean'),'abre a página do vídeo da autora');
  location.hash='#/upload';await M.render();ok(app.innerHTML.includes('Sem permissão')||app.innerHTML.includes('permiss'),'a página de publicação é negada ao perfil sem permissão');
  M.DB.comments.push({id:'cm'+Date.now().toString(36),vid:pub.id,user:M.auth.user.id,name:'FALSO',t:12,text:'Ótima aula!',ts:new Date().toISOString(),likes:0,replies:[]});await M.srvSave();
  const c=(await J('/api/learn/state')).shared.data.comments.find(x=>x.text==='Ótima aula!');ok(c&&c.name===M.auth.user.name&&c.user===M.auth.user.id,'comentário gravado com a identidade do servidor (nome falso é ignorado)');
  M.DB.settings.transcription='off';await M.srvSave();ok(M.DB.settings.transcription==='auto','alteração de configuração não autorizada é revertida para o valor do servidor');
  M.DB.custom.find(x=>x.id===pub.id).title[0]='HACK';await M.srvSave();ok(M.DB.custom.find(x=>x.id===pub.id).title[0]!=='HACK','edição do vídeo de outra pessoa é revertida');
  M.DB.fav[pub.id]=true;await M.srvSave();await sleep(100);const me=await J('/api/learn/state');ok(me.user.data.fav&&me.user.data.fav[pub.id],'favoritos ficam na conta do usuário (servidor)');
  const f=await fetch('/api/learn/files/'+pub.id,{headers:{Range:'bytes=0-9'}});ok(f.status===206,'vídeo público é reproduzível por qualquer conta logada');
  const up=await fetch('/api/learn/files/cnaopode?ext=mp4',{method:'PUT',headers:{'X-CSRF-Token':M.SRV.csrf,'Content-Type':'application/octet-stream'},body:new Uint8Array(10)});ok(up.status===403,'o servidor também bloqueia o envio de arquivo por perfil sem permissão');
 }
 if(STEP==='admin2'){
  const pub=M.allVideos().find(x=>x._custom);ok(!!pub&&M.DB.comments.some(c=>c.text==='Ótima aula!'),'administrador vê o vídeo da autora e o comentário do estagiário');
  ok(!M.DB.fav[pub.id],'favoritos do estagiário não aparecem na conta do administrador (dados pessoais isolados)');
  M.DB.seals[pub.id].status='revoked';await M.srvSave();ok((await J('/api/learn/state')).shared.data.seals[pub.id].status==='revoked','administrador revoga o selo e o servidor registra');
  M.DB.comments=M.DB.comments.filter(c=>c.text!=='Ótima aula!');await M.srvSave();ok(!(await J('/api/learn/state')).shared.data.comments.some(c=>c.text==='Ótima aula!'),'administrador modera (apaga) comentário');
  M.DB.custom=M.DB.custom.filter(x=>x.id!==pub.id);await M.srvSave();ok((await J('/api/learn/state')).shared.data.custom.length===0&&(await fetch('/api/learn/files/'+pub.id)).status===404,'administrador exclui o vídeo e o arquivo sai do servidor');
 }
 console.log(bad?bad+' FALHA(S)':STEP+' OK');process.exit(bad?1:0)})().catch(e=>{console.error('ERRO',e);process.exit(2)});
