/* Painel de selos (static/app.js) contra o servidor REAL: cada tela é carregada com dados verdadeiros do banco.
   STEP=admin|req|visitor  PORT  EMAIL  PASSWORD  PUBID */
const fs=require('fs'),path=require('path');
const BASE='http://127.0.0.1:'+process.env.PORT,STEP=process.env.STEP;
const src=fs.readFileSync(path.join(__dirname,'..','static','app.js'),'utf8');
let COOKIE='',CSRF='';const realFetch=fetch;
global.fetch=async(p,o={})=>{const h={...(o.headers||{})};if(COOKIE)h.Cookie=COOKIE;const r=await realFetch(String(p).startsWith('/')?BASE+p:p,{...o,headers:h});const sc=r.headers.get('set-cookie');if(sc)COOKIE=/Max-Age=0/i.test(sc)?'':sc.split(';')[0];return r};
const L={};const app={innerHTML:'',contains:()=>false};
const el=()=>({style:{},classList:{add(){},remove(){}},append(){},remove(){},click(){},querySelector(){return null},querySelectorAll(){return[]},addEventListener(){},set innerHTML(v){},set onclick(v){},set onchange(v){}});
global.sessionStorage={getItem:()=>null,setItem(){}};global.localStorage={getItem:()=>null,setItem(){},removeItem(){}};
const ELS={itest:{innerHTML:'',style:{}},mailto:{value:''},envtext:{value:''}};
global.document={getElementById:id=>id==='app'?app:ELS[id]||null,addEventListener:(t,f)=>{(L[t]=L[t]||[]).push(f)},activeElement:null,createElement:el,querySelector:()=>null,querySelectorAll:()=>[],body:{append(){},prepend(){}},documentElement:{dataset:{}}};
global.confirm=()=>true;global.window=global;global.addEventListener=(t,f)=>{L['w'+t]=f};global.location={hash:'#/dash',origin:BASE,reload(){}};global.URL.createObjectURL=()=>'';global.URL.revokeObjectURL=()=>{};global.setInterval=()=>0;
const sleep=ms=>new Promise(r=>setTimeout(r,ms));let bad=0;const ok=(c,l,x)=>{console.log('  '+(c?'OK    ':'FALHA ')+STEP+': '+l+(x?'  '+x:''));if(!c)bad++};
(async()=>{
 if(process.env.EMAIL){const r=await fetch('/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:process.env.EMAIL,password:process.env.PASSWORD})});ok(r.ok,'login real com a conta do servidor')}
 new Function(src)();await sleep(1500);
 const routes={admin:{'#/dash':'Selos recentes','#/stamps':'Selos','#/new':'Novo selo','#/badges':'Modelos de selo','#/verify':'Esse vídeo tem selo de verdade?','#/users':'Criar usuário','#/access':'Pedidos de acesso','#/audit':'Auditoria','#/settings':'Baixar backup','#/report':'Relatório gerencial','#/system':'Recursos do servidor','#/integrations':'Credenciais e integrações','#/moderation':'Denúncias da comunidade','#/stats':'Selos'},
  req:{'#/dash':'Selos recentes','#/stamps':'Selos','#/new':'Novo selo','#/verify':'Esse vídeo tem selo de verdade?'},
  visitor:{'#/verify':'Esse vídeo tem selo de verdade?','#/login':'Acesso',['#/v/'+process.env.PUBID]:'Selo VÁLIDO'}}[STEP];
 for(const[h,t]of Object.entries(routes)){location.hash=h;await L['whashchange']();await sleep(150);const html=app.innerHTML,m=html.match(/.{20}(undefined|\[object|NaN|Erro \d+).{20}/);
  ok(html.includes(t)&&!m,'tela '+h+' carrega com dados reais',m?m[0]:'')}
 if(STEP==='admin'){
  // --- credenciais digitadas no painel (Integrações): salvar, nunca voltar ao navegador, apagar, importar .env, testar
  location.hash='#/integrations';await L['whashchange']();await sleep(150);
  const card=g=>({querySelector:sel=>sel.includes('data-g="'+g+'"')?{}:null});
  const inp=(name,val,type,g)=>({dataset:{iname:name},type,value:val,defaultValue:'',closest:()=>card(g)});
  const click=async(dataset)=>{const b={dataset,closest:()=>b};for(const f of L['click'])await f({target:b,preventDefault(){}});await sleep(250)};
  const get=async()=>(await (await fetch('/api/admin/integrations')).json());
  const ins=[inp('GEMINI_API_KEY','FAKE-PANEL-KEY-999999','password','ia'),inp('SMTP_HOST','smtp.painel.exemplo','text','email')];document.querySelectorAll=s=>s==='[data-iname]'?ins:[];
  await click({act:'integSave',g:'ia'});let v=await get(),gm=v.secrets.find(s=>s.name==='GEMINI_API_KEY'),sh=v.secrets.find(s=>s.name==='SMTP_HOST');
  ok(gm.set&&gm.source==='cofre'&&gm.masked.includes('…')&&!JSON.stringify(v).includes('FAKE-PANEL-KEY-999999'),'chave digitada no painel é salva no cofre e volta só mascarada');
  ok(!sh.set,'salvar o grupo "IA" não grava campos de outro grupo (e-mail)');
  await click({act:'integSave',g:'email'});v=await get();ok(v.secrets.find(s=>s.name==='SMTP_HOST').masked==='smtp.painel.exemplo'&&v.mail.configured,'grupo "e-mail" salvo; SMTP passa a constar como configurado');
  ELS.envtext.value='# meu env\nOPENAI_API_KEY=FAKE-IMPORT-123456\nDESCONHECIDA=1\n';await click({act:'integImport'});v=await get();ok(v.secrets.find(s=>s.name==='OPENAI_API_KEY').set&&!JSON.stringify(v).includes('FAKE-IMPORT-123456')&&!JSON.stringify(v).includes('DESCONHECIDA'),'colar um .env importa só nomes conhecidos (valor nunca é devolvido)');
  await click({act:'integDel',name:'GEMINI_API_KEY'});v=await get();ok(!v.secrets.find(s=>s.name==='GEMINI_API_KEY').set,'apagar uma chave do cofre pelo painel');
  ELS.itest.innerHTML='';await click({act:'integTest',t:'video'});ok(ELS.itest.style.display==='block'&&/jitsi/i.test(ELS.itest.innerHTML),'botão Testar mostra o resultado na tela',ELS.itest.innerHTML.replace(/<[^>]+>/g,' ').slice(0,80));
  location.hash='#/stamps';await L['whashchange']();await sleep(150);ok(/meu video|demo/i.test(app.innerHTML)||app.innerHTML.includes('Ativo')||app.innerHTML.includes('ativo'),'lista de selos mostra o selo processado de verdade')}
 if(STEP==='req'){location.hash='#/stamps';await L['whashchange']();await sleep(150);ok(!/orig_sha256|[0-9a-f]{64}/.test(app.innerHTML),'solicitante não vê hashes na lista')}
 if(STEP==='visitor'){location.hash='#/v/'+process.env.PUBID;await L['whashchange']();await sleep(200);ok(!/Solicitante|Autorizador|@/.test(app.innerHTML.replace(/Solicitante\/Autor/g,'')),'consulta pública não expõe autor nem autorizador')}
 console.log(bad?bad+' FALHA(S)':STEP+' OK');process.exit(bad?1:0)})().catch(e=>{console.error('ERRO',e);process.exit(2)});
