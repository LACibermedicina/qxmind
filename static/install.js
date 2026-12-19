(()=>{'use strict';
const root=document.getElementById('inst');
const el=(t,a={},...k)=>{const e=document.createElement(t);for(const[x,v]of Object.entries(a)){if(x==='class')e.className=v;else if(x==='on')for(const[ev,fn]of Object.entries(v))e.addEventListener(ev,fn);else if(v!==false&&v!=null)e.setAttribute(x,v===true?'':v)}for(const c of k.flat())if(c!=null&&c!==false)e.append(c.nodeType?c:document.createTextNode(c));return e};
let TOKEN='';
const api=async(p,o={})=>{const h={};if(o.body)h['Content-Type']='application/json';if(TOKEN)h['X-Install-Token']=TOKEN;const r=await fetch(p,{method:o.body?'POST':'GET',headers:h,body:o.body?JSON.stringify(o.body):undefined});const j=await r.json().catch(()=>({}));if(!r.ok){const e=new Error(j.error||('Erro '+r.status));e.status=r.status;throw e}return j};
const cube=()=>{const i=document.createElement('img');i.src='/static/icons/icon.svg';i.alt='';i.width=i.height=46;return i};
const brand=()=>el('div',{class:'brand',style:'margin-bottom:14px'},cube(),el('div',{},'QXMind',el('small',{},'INSTALADOR')));
const F={code:'',site_name:'QXMind',base_url:location.origin,admin_name:'',admin_email:'',admin_password:'',pw2:'',max_upload_mb:500,session_hours:8,public_verify:true,secure_cookies:location.protocol==='https:',create_root:false,workers:1,verify_slots:2,job_timeout_min:120,metrics_retention_days:90};
let step=0,A=null,msg='',choice={},job=null,logTxt='',busy=false,REPORT=null,defApplied=false;
const stepsBar=()=>el('div',{class:'steps'},...['0 Código','1 Servidor e dependências','2 Configuração','3 Concluído'].map((t,i)=>el('div',{class:step===i?'on':step>i?'done':''},t)));
const field=(label,key,type='text',extra={})=>[el('label',{class:'f'},label),el('input',{type,value:F[key]??'',autocomplete:type==='password'?'new-password':'off',...extra,on:{input:e=>{F[key]=type==='number'?+e.target.value:e.target.value}}})];
const check=(key,label)=>el('label',{class:'row',style:'margin-top:10px;font-size:14px'},el('input',{type:'checkbox',checked:F[key],on:{change:e=>{F[key]=e.target.checked}}}),label);
const chip=(txt,cls)=>el('span',{class:'chip '+cls},txt);
const ST={ok:['OK','c-ok'],missing:['ausente','c-bad'],partial:['parcial','c-wait']};
const kv=(k,v,ok)=>el('div',{class:'item row',style:'justify-content:space-between'},el('span',{},k),el('b',{},(ok===true?'✓ ':ok===false?'✗ ':'')+v));
async function analyze(){try{A=await api('/api/install/check');if(A.defaults&&!defApplied){defApplied=true;for(const k of['site_name','base_url','secure_cookies','max_upload_mb'])if(A.defaults[k]!==undefined)F[k]=A.defaults[k]}const c=A.config;for(const k of['workers','verify_slots','max_upload_mb','job_timeout_min','metrics_retention_days'])if(!F._touched||!F._touched[k])F[k]=c[k];msg=''}catch(e){msg=e.message;if(e.status===401){step=0}}render()}
function pollJob(){if(!job)return;api('/api/install/job/'+job.id+'?from='+job.next).then(v=>{job.next=v.next;logTxt+=v.log.map(l=>l+'\n').join('');const pre=document.getElementById('joblog');if(pre){pre.textContent=logTxt;pre.scrollTop=pre.scrollHeight}if(v.status==='running')setTimeout(pollJob,1000);else{job=null;busy=false;msg=v.status==='done'?'Dependências instaladas.':'A instalação não terminou: veja o log e tente outro método ou instale manualmente.';analyze()}}).catch(e=>{msg=e.message;job=null;busy=false;render()})}
async function install(){const ch={};for(const c of A.plan)if(c.state!=='ok'&&choice[c.id])ch[c.id]=choice[c.id];if(!Object.keys(ch).length)return;busy=true;logTxt='';render();try{const r=await api('/api/install/deps',{body:{choices:ch}});job={id:r.job,next:0};pollJob()}catch(e){msg=e.message;busy=false;render()}}
function render(){
 root.replaceChildren(brand(),stepsBar());
 if(step===0){
  const c=el('div',{class:'card'},el('h2',{},'Bem-vindo(a)!'),el('p',{class:'mut'},'Este assistente analisa os recursos do servidor, instala o que faltar, ajusta a configuração e cria o banco SQLite e a conta administradora.'),
   el('p',{class:'mut'},'Digite o código de instalação mostrado no terminal do servidor (ou em data/INSTALL_CODE.txt).'),...field('Código de instalação','code','text',{placeholder:'XXXX-XXXX'}),msg?el('p',{class:'err'},msg):'',
   el('button',{class:'btn pri',on:{click:async e=>{try{const r=await api('/api/install/auth',{body:{code:F.code}});TOKEN=r.token;step=1;msg='';A=null;render();analyze()}catch(er){msg=er.message;render()}}}},'Verificar e continuar ›'));
  root.append(c);return}
 if(step===1){
  const c=el('div',{class:'card'},el('h2',{},'Servidor e dependências'));
  if(!A){c.append(el('p',{class:'mut'},'Analisando o servidor… (a verificação de rede pode levar alguns segundos)'),msg?el('p',{class:'err'},msg):'');root.append(c);return}
  const e=A.env,bad=A.checks.some(k=>k.required&&!k.ok);
  c.append(el('h3',{},'Recursos detectados'),
   kv('Sistema',e.os.pretty+' · '+e.os.arch),kv('Núcleos de CPU',e.cpu),kv('Memória RAM',e.ram_gb?e.ram_gb+' GB ('+e.ram_free_gb+' GB livres)':'não detectada'),kv('Disco livre (pasta de dados)',e.disk_free_gb+' GB',e.disk_free_gb>1),
   kv('Python',e.python.version,e.python.ok),kv('pip',e.python.pip?'disponível':'ausente',e.python.pip),kv('Permissão de administrador',e.root?'root':e.sudo?'sudo sem senha':'usuário comum',null),kv('Gerenciador de pacotes',e.pkg||'nenhum'),
   kv('Internet: PyPI',e.net['pypi.org']?'acessível':'inacessível',!!e.net['pypi.org']),kv('Internet: download do ffmpeg',e.net['johnvansickle.com']?'acessível':'inacessível',!!e.net['johnvansickle.com']),
   e.port?kv('Porta '+e.port,e.port_free===false?'em uso (é este servidor)':'livre',null):'');
  c.append(el('h3',{style:'margin-top:14px'},'Requisitos obrigatórios'),...A.checks.filter(k=>k.required).map(k=>kv(k.name,k.ok?'ok':k.hint,k.ok)));
  c.append(el('h3',{style:'margin-top:14px'},'Componentes do processamento de vídeo'));
  const missing=A.plan.filter(p=>p.state!=='ok');
  for(const p of A.plan){const [lbl,cls]=ST[p.state]||ST.missing;
   const box=el('div',{class:'item'},el('div',{class:'row',style:'justify-content:space-between'},el('b',{},p.name+(p.version?' '+p.version:'')),chip(lbl,cls)),el('div',{class:'mut',style:'font-size:12px'},'Necessário para: '+p.required_for),p.note?el('div',{class:'mut',style:'font-size:12px'},p.note):'');
   if(p.state!=='ok'){if(!choice[p.id])choice[p.id]=p.recommended||'';for(const m of p.methods)box.append(el('label',{class:'row',style:'margin-top:6px;opacity:'+(m.feasible?1:.55)},el('input',{type:'radio',name:'m_'+p.id,value:m.id,disabled:!m.feasible,checked:choice[p.id]===m.id,on:{change:()=>{choice[p.id]=m.id}}}),el('span',{},m.label+(m.feasible?(m.id===p.recommended?' (recomendado)':''):' — indisponível: '+m.why)),m.commands&&m.commands.length?el('code',{style:'font-size:11px;display:block;width:100%'},m.commands.join('  ·  ')):''));if(!p.recommended)box.append(el('p',{class:'err',style:'font-size:12px'},'Nenhum método automático disponível: instale manualmente e clique em "Analisar de novo".'))}
   c.append(box)}
  const canInstall=missing.some(p=>choice[p.id]);
  if(job||logTxt)c.append(el('pre',{id:'joblog',class:'mono',style:'background:#0b1d26;color:#d6e7e4;padding:10px;border-radius:12px;max-height:240px;overflow:auto;font-size:11px;white-space:pre-wrap'},logTxt));
  if(msg)c.append(el('p',{class:msg.startsWith('Dep')?'okmsg':'err'},msg));
  if(missing.length)c.append(el('p',{class:'mut',style:'font-size:12px'},'Sem estes componentes o sistema funciona (usuários, convites, registro, auditoria), mas não processa vídeos nem lê selos em arquivos. A instalação é feita só dentro da pasta de dados (data/deps) quando não há permissão de administrador.'));
  c.append(el('div',{class:'row',style:'margin-top:12px'},el('button',{class:'btn',disabled:busy,on:{click:()=>{A=null;render();analyze()}}},'Analisar de novo'),missing.length?el('button',{class:'btn cy',disabled:busy||!canInstall,on:{click:install}},busy?'Instalando…':'Instalar o que falta'):'',el('button',{class:'btn pri',disabled:bad||busy,on:{click:()=>{step=2;msg='';render()}}},(missing.length?'Continuar assim ›':'Continuar ›'))));
  root.append(c);return}
 if(step===2){
  const cfg=A.config,why=cfg.why||{};const t=(k,v)=>{F._touched=F._touched||{};F._touched[k]=1;F[k]=+v};
  const nf=(label,key,hint)=>[el('label',{class:'f'},label),el('input',{type:'number',min:1,value:F[key],on:{input:e=>t(key,e.target.value)}}),hint?el('div',{class:'mut',style:'font-size:11px'},'Sugestão automática: '+hint):''];
  const c=el('div',{class:'card'},el('h2',{},'Configuração'),
   ...field('Nome do sistema','site_name'),...field('Endereço público (URL)','base_url'),
   el('h3',{style:'margin-top:16px'},'Conta administradora'),check('create_root','Criar também o superusuário padrão “root” (senha provisória root123456)'),el('p',{class:'mut',style:'font-size:12px;margin:4px 0 0'},'A troca da senha é obrigatória no primeiro login e, enquanto for provisória, o root só entra pela rede local.'),
   ...field('Nome','admin_name'),...field('E-mail','admin_email','email'),...field('Senha (mín. 10 caracteres)','admin_password','password'),...field('Repita a senha','pw2','password'),
   el('h3',{style:'margin-top:16px'},'Ajustado aos recursos deste servidor'),
   ...nf('Conversões de vídeo em paralelo','workers',why.workers),...nf('Verificações simultâneas','verify_slots',why.verify_slots),...nf('Tamanho máximo de envio (MB)','max_upload_mb',why.max_upload_mb),...nf('Tempo limite de processamento (min)','job_timeout_min',why.job_timeout_min),...nf('Retenção de métricas (dias)','metrics_retention_days'),...nf('Duração da sessão (horas)','session_hours'),
   el('h3',{style:'margin-top:16px'},'Preferências'),check('public_verify','Permitir verificação pública (sem login)'),check('secure_cookies','Estou usando HTTPS (cookies seguros)'),
   msg?el('p',{class:'err'},msg):'',
   el('div',{class:'row',style:'margin-top:12px'},el('button',{class:'btn',on:{click:()=>{step=1;render()}}},'‹ Voltar'),el('button',{class:'btn pink',disabled:busy,on:{click:async e=>{
     if(F.admin_password!==F.pw2&&(F.admin_password||!F.create_root)){msg='As senhas não conferem.';return render()}
     busy=true;e.target.textContent='Instalando e verificando o servidor…';try{const r=await api('/api/install',{body:F});REPORT=r.report||null;step=3;busy=false;render()}catch(er){msg=er.message;busy=false;render()}}}},'✨ Instalar')));
  root.append(c);return}
 const R=REPORT,sym={ok:['✓','c-ok'],warn:['!','c-wait'],fail:['✗','c-bad'],skip:['–','c-gray']};
 const cert=R?el('div',{},el('h3',{style:'margin:10px 0 4px'},R.certified?'✓ Servidor certificado: todas as funções necessárias foram testadas':'✗ Servidor NÃO certificado: corrija os itens marcados'),el('p',{class:'mut',style:'font-size:12px;margin:0 0 8px'},R.summary.ok+' ok · '+R.summary.warn+' atenção · '+R.summary.fail+' falha · '+R.seconds+' s'),
  ...R.groups.map(g=>{const its=R.results.filter(i=>i.group===g);return its.length?el('div',{class:'item'},el('b',{},g),...its.map(i=>el('div',{class:'row',style:'align-items:flex-start;margin-top:4px'},chip(sym[i.status][0],sym[i.status][1]),el('div',{style:'flex:1'},el('div',{},i.label),el('div',{class:'mut',style:'font-size:12px'},i.detail),(i.hint&&(i.status==='warn'||i.status==='fail'))?el('div',{style:'font-size:12px;font-weight:700'},'→ '+i.hint):'')))):''}),
  el('a',{class:'btn',style:'margin-top:8px',download:'certificado-instalacao.json',href:'data:application/json;charset=utf-8,'+encodeURIComponent(JSON.stringify(R,null,1))},'Baixar relatório (JSON)')):el('p',{class:'mut'},'Verificação indisponível: abra Sistema no painel e rode o certificado.');
 root.append(el('div',{class:'card'},el('h2',{},'✅ Instalação concluída'),el('p',{},'O banco de dados, a chave secreta e a conta administradora foram criados e o instalador foi desativado.'),cert,
  el('ul',{class:'mut'},el('li',{},'Entre com o e-mail e a senha definidos.'),el('li',{},'Em "Sistema" você reanalisa o servidor, instala/atualiza dependências e reaplica a configuração recomendada.'),el('li',{},'Faça backup periódico da pasta data/.')),
  el('a',{class:'btn pri',href:'/'},'Ir para o sistema ›')))}
render();
})();
