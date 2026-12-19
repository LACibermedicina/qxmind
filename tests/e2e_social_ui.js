/* Interface social da galeria (static/learn.js) contra o servidor REAL. STEP=admin|alice|bob  PORT EMAIL PASSWORD */
const fs=require('fs'),path=require('path');
const BASE='http://127.0.0.1:'+process.env.PORT,STEP=process.env.STEP;
const src=fs.readFileSync(path.join(__dirname,'..','static','learn.js'),'utf8');
let COOKIE='';const realFetch=fetch;
global.fetch=async(p,o={})=>{const h={...(o.headers||{})};if(COOKIE)h.Cookie=COOKIE;const r=await realFetch(String(p).startsWith('/')?BASE+p:p,{...o,headers:h});const sc=r.headers.get('set-cookie');if(sc)COOKIE=/Max-Age=0/i.test(sc)?'':sc.split(';')[0];if(!r.ok&&r.status!==401&&process.env.DEBUG_HTTP)console.log('   HTTP',r.status,o.method||'GET',p);return r};
const L={};const app={innerHTML:''},BOX={innerHTML:''},BDG={textContent:'',style:{}},mem={};const FORM={};let PROMPT='';
const mk=()=>({innerHTML:'',style:{},dataset:{},classList:{add(){},remove(){},toggle(){}},append(){},appendChild(){},remove(){},querySelector(){return null},querySelectorAll(){return[]},addEventListener(){},setAttribute(){},getBoundingClientRect(){return{width:640,height:360,left:0,top:0}},getContext(){return new Proxy({},{get:()=>()=>({}),set:()=>true})},focus(){},click(){}});
const EL={remote:mk(),local:mk(),roomst:mk(),evchat:mk()};
global.document={getElementById:id=>id==='app'?app:id==='soc'?BOX:id==='bdg'?BDG:EL[id]||(id in FORM?{value:FORM[id],checked:!!FORM[id],files:FORM[id+'_files'],style:{}}:null),addEventListener:(t,f)=>{(L[t]=L[t]||[]).push(f)},
 createElement:t=>{const e=mk();if(t==='video')Object.defineProperty(e,'src',{set(){setTimeout(()=>e.onerror&&e.onerror(),0)}});return e},querySelector:()=>null,querySelectorAll:()=>[],documentElement:{dataset:{},lang:''},
 head:{appendChild(el){setTimeout(()=>el.onload&&el.onload(),0)}},body:{append(){},appendChild(){}},fullscreenElement:null,hidden:false};
global.window=global;global.addEventListener=(t,f)=>{L['w'+t]=f};global.removeEventListener=()=>{};global.location={hash:'',href:BASE+'/static/learn.html'};global.confirm=()=>true;global.prompt=()=>PROMPT;
Object.defineProperty(global,'navigator',{value:{language:'pt-BR',clipboard:{writeText:()=>Promise.resolve()}},configurable:true});
global.localStorage={getItem:k=>k in mem?mem[k]:null,setItem:(k,v)=>{mem[k]=String(v)},removeItem:k=>{delete mem[k]}};
global.matchMedia=()=>({matches:false,addEventListener(){}});global.requestAnimationFrame=()=>0;global.devicePixelRatio=1;global.URL.createObjectURL=()=>'blob:x';global.URL.revokeObjectURL=()=>{};
const ints=[];global.setInterval=(f,ms)=>{ints.push(ms);return ints.length};global.clearInterval=()=>{};
// SDKs de vídeo simulados
const CALLS={agora:[],jitsi:null};let FAIL_AGORA=false;
global.AgoraRTC={createClient(o){if(FAIL_AGORA)throw new Error('SDK indisponível');const c={on(){},async setClientRole(r){CALLS.agora.push(['role',r])},async join(...a){CALLS.agora.push(['join',...a])},async publish(t){CALLS.agora.push(['publish',t.length])},async subscribe(){},async leave(){CALLS.agora.push(['leave'])}};CALLS.agora.push(['create',o.mode]);return c},
 async createMicrophoneAndCameraTracks(){return[{stop(){},close(){},play(){},setEnabled(){}},{stop(){},close(){},play(){},setEnabled(){}}]}};
global.JitsiMeetExternalAPI=function(domain,o){CALLS.jitsi={domain,room:o.roomName,name:o.userInfo.displayName};this.dispose=()=>{}};
new Function(src)();
const sleep=ms=>new Promise(r=>setTimeout(r,ms));let bad=0;const ok=(c,l,x)=>{console.log('  '+(c?'OK    ':'FALHA ')+STEP+': '+l+(x?'  '+x:''));if(!c)bad++};
const R=h=>{const[p,q]=h.replace(/^#\/?/,'').split('?'),[r,...rest]=p.split('/');return{r,arg:decodeURIComponent(rest.join('/')||''),qs:new URLSearchParams(q||'')}};
const J=async p=>(await fetch(p)).json();
const pad=n=>String(n).padStart(2,'0'),lt=d=>d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate())+'T'+pad(d.getHours())+':'+pad(d.getMinutes());
(async()=>{await sleep(1000);const M=window.__m3d;await M.doLogin(process.env.EMAIL,process.env.PASSWORD);
 const page=async h=>{BOX.innerHTML='';await M.socialMount(R(h));return BOX.innerHTML};const A=(n,el)=>M.SOCACT[n](Object.assign({dataset:{}},el||{}));const clean=()=>{for(const k of Object.keys(FORM))delete FORM[k]};
 ok(M.SRV.logged&&M.SOC&&true,'login único com a conta do servidor');
 if(STEP==='admin'){ok(M.SRV.v>=1,'administrador inicializa a galeria');let h=await page('community');ok(h.includes('Comunidade')&&h.includes('Anotações')===false&&h.includes('sp-title'),'comunidade abre com o editor de publicação');
  h=await page('dashboard');ok(h.includes('Meu painel')&&h.includes('Visão geral')&&h.includes('Notificações'),'painel pessoal abre (visão geral e abas)')}
 if(STEP==='alice'){
  clean();Object.assign(FORM,{'sp-kind':'share','sp-title':'Dica de posicionamento','sp-body':'Fixação em três pontos com rotação de 20°.','sp-tags':'pterional, dica','sp-vis':'platform'});await A('socPost');
  let h=await page('community');ok(h.includes('Dica de posicionamento')&&h.includes('#pterional'),'publicação criada pela interface aparece no feed (com tags)');
  const pub=(await J('/api/social/posts')).posts[0];h=await page('community/'+pub.id);ok(h.includes('Fixação em três pontos')&&h.includes('sc-body'),'página da publicação com campo de resposta');
  clean();const PDF=Object.assign(new Blob([Buffer.from('%PDF-1.4 teste')],{type:'application/pdf'}),{name:'aula.pdf'});Object.assign(FORM,{'mt-title':'Aula de clipagem','mt-desc':'Slides','mt-kind':'pdf','mt-vis':'platform','mt-url':'','mt-tags':'clipagem','mt-file_files':[PDF]});FORM['mt-file']='x';await A('socUploadMat');
  h=await page('materials');ok(h.includes('Aula de clipagem')&&/\/api\/social\/materials\/\d+\/download/.test(h),'material enviado pela interface com link de download');
  const m=(await J('/api/social/materials')).materials[0];ok((await fetch('/api/social/materials/'+m.id+'/download')).status===200,'o arquivo enviado é baixável');
  clean();const d=new Date(Date.now()+300000);Object.assign(FORM,{'ev-title':'Webinar: aneurismas','ev-desc':'Passo a passo','ev-kind':'webinar','ev-vis':'platform','ev-start':lt(d),'ev-dur':'60','ev-cap':'0','ev-tags':'aneurisma'});await A('socEvCreate');
  const ev=(await J('/api/social/events?when=upcoming')).events[0];ok(ev&&ev.title==='Webinar: aneurismas'&&Math.abs(ev.starts-d.getTime()/1000)<120,'evento criado pela interface (data e hora locais convertidas)');
  h=await page('events/'+ev.id);ok(h.includes('Entrar na sala')&&h.includes('Participantes'),'página do evento para a organizadora: entrar na sala e gestão de participantes');
  await M.startRoom(ev.id,await (await fetch('/api/social/events/'+ev.id+'/join',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':M.SRV.csrf},body:'{}'})).json());
  const jn=CALLS.agora.find(c=>c[0]==='join');ok(CALLS.agora[0][0]==='create'&&CALLS.agora.some(c=>c[0]==='role'&&c[1]==='host')&&jn&&jn[1]==='a'.repeat(32)&&String(jn[3]).startsWith('007')&&CALLS.agora.some(c=>c[0]==='publish'&&c[1]===2),'organizadora entra na sala Agora como transmissora (token 007) e publica áudio e vídeo');
  clean();Object.assign(FORM,{'nt-title':'Fissura silviana','nt-body':'Separa o lobo temporal do frontal.','nt-tags':'anatomia','nt-vid':'v1','nt-t':'95','nt-color':'yellow'});await A('socNote');
  h=await page('dashboard/notes');ok(h.includes('Fissura silviana')&&h.includes('@95s')&&h.includes('Resumir com IA'),'anotação ligada ao vídeo e ao instante, com atalho de IA');
  const nid=(await J('/api/social/notes')).notes[0].id;await A('socNoteAI',{dataset:{id:nid,k:'cards'}});await sleep(200);h=await page('dashboard/cards');ok(h.includes('Neuroanatomia')===false&&h.includes('O que é a fissura silviana?'),'IA gerou cards a partir da anotação (aparecem no painel)');
  h=await page('dashboard/cards/study');ok(h.includes('Mostrar resposta')&&h.includes('cfront'),'modo de estudo: pergunta e botão para mostrar a resposta');
  const cd=(await J('/api/social/cards?due=1')).cards[0];await A('socGrade',{dataset:{id:cd.id,g:'good'}});ok((await J('/api/social/cards?due=1')).cards.length===(1),'revisar um card ("Acertei") tira da fila de hoje');
  h=await page('dashboard');ok(/Notificações/.test(h)&&h.includes('Anotações'),'visão geral com contadores')}
 if(STEP==='bob'){
  let h=await page('community');ok(h.includes('Dica de posicionamento'),'bruno vê a publicação da alice no feed');
  const pub=(await J('/api/social/posts')).posts[0];clean();FORM['sc-body']='Obrigado, vou testar!';await A('socComment',{dataset:{id:pub.id}});h=await page('community/'+pub.id);ok(h.includes('Obrigado, vou testar!')&&h.includes('1 respostas'),'bruno comenta pela interface');
  await A('socLike',{dataset:{id:pub.id}});ok((await J('/api/social/posts/'+pub.id)).post.likes===1,'curtir');
  h=await page('people?q=Alice');const al=(await J('/api/social/people?q=Alice')).people[0];ok(h.includes('Alice Autora')&&h.includes('Conectar'),'busca de pessoas com botão Conectar',h.includes('Alice')?'':h.replace(/<[^>]+>/g,' ').slice(0,200));
  await A('socConnect',{dataset:{id:al.id}});h=await page('people/'+al.id);ok(h.includes('Pedido enviado'),'pedido de conexão enviado (aparece no perfil)');
  h=await page('materials');const mat=(await J('/api/social/materials')).materials[0];ok(h.includes('Aula de clipagem')&&h.includes('Baixar'),'bruno vê o material da alice');
  await A('socSaveMat',{dataset:{id:mat.id}});h=await page('dashboard/materials');ok(h.includes('Aula de clipagem'),'material salvo aparece no painel de estudo');
  PROMPT='Poderia compartilhar também o atlas?';await A('socReqMat',{dataset:{id:al.id,m:mat.id}});h=await page('dashboard/requests');ok(h.includes('Enviados')&&h.includes('pending'),'solicitação de material enviada (painel de solicitações)',h.replace(/<[^>]+>/g,' ').replace(/\s+/g,' ').slice(0,260));
  h=await page('events');const ev=(await J('/api/social/events?when=upcoming')).events[0];ok(h.includes('Webinar: aneurismas')&&h.includes('Participar'),'lista de eventos com botão Participar');
  await A('socEvReg',{dataset:{id:ev.id}});h=await page('events/'+ev.id);ok(h.includes('Inscrito')&&h.includes('Entrar na sala'),'inscrito: o botão de entrar na sala aparece (dentro do horário)',h.replace(/<[^>]+>/g,' ').replace(/\s+/g,' ').slice(0,260));
  CALLS.agora.length=0;await M.startRoom(ev.id,await (await fetch('/api/social/events/'+ev.id+'/join',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':M.SRV.csrf},body:'{}'})).json());
  ok(CALLS.agora.some(c=>c[0]==='role'&&c[1]==='audience')&&!CALLS.agora.some(c=>c[0]==='publish'),'bruno entra como espectador (audience) e não publica');
  await M.socTeardown();CALLS.agora.length=0;CALLS.jitsi=null;FAIL_AGORA=true;await M.startRoom(ev.id,await (await fetch('/api/social/events/'+ev.id+'/join',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':M.SRV.csrf},body:'{}'})).json());
  ok(CALLS.jitsi&&CALLS.jitsi.domain==='meet.jit.si'&&CALLS.jitsi.room.startsWith('m3d-'),'Agora falha no navegador → troca sozinho para a sala Jitsi (mesma sala)',CALLS.jitsi&&CALLS.jitsi.room);FAIL_AGORA=false;
  clean();FORM['ev-msg']='Boa noite a todos';await A('socEvMsg',{dataset:{id:ev.id,k:'chat'}});await sleep(300);ok(EL.evchat.innerHTML.includes('Boa noite a todos'),'mensagem do chat aparece na sala');
  h=await page('dashboard/notifications');ok(h.includes('Marcar tudo como lido'),'central de notificações');await A('socReadAll');await sleep(100);ok((await J('/api/social/me')).counts.unread===0&&BDG.textContent===0,'marcar tudo como lido zera o sino');
  h=await page('dashboard/network');ok(h.includes('Enviados')&&h.includes('Alice Autora'),'rede: pedido enviado listado');
  h=await page('dashboard/videos');ok(h.includes('Favoritos')&&h.includes('Histórico'),'painel de vídeos: favoritos e histórico');
  ok(ints.includes(20000),'atualização periódica das notificações (20 s) ativada')}
 console.log(bad?bad+' FALHA(S)':STEP+' OK');process.exit(bad?1:0)})().catch(e=>{console.error('ERRO',e);process.exit(2)});
