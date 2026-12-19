/* Tela do instalador (static/install.js) com um DOM mínimo: código → análise → dependências → configuração → certificado. */
const fs=require('fs'),path=require('path');const src=fs.readFileSync(path.join(__dirname,'..','static','install.js'),'utf8');
class N{constructor(t){this.nodeType=1;this.tag=t;this.kids=[];this.attrs={};this.cn='';this.on={}}append(...k){k.forEach(x=>this.kids.push(x))}replaceChildren(...k){this.kids=k}setAttribute(k,v){this.attrs[k]=v}addEventListener(t,f){this.on[t]=f}get classList(){return{add:()=>{}}}set className(v){this.cn=v}get className(){return this.cn}get text(){return this.kids.map(k=>typeof k==='string'?k:k.text||'').join(' ')}set textContent(v){this.kids=[String(v)]}}
const root=new N('div');global.document={getElementById:id=>id==='inst'?root:new N('pre'),createElement:t=>new N(t),createElementNS:(n,t)=>new N(t),createTextNode:s=>String(s)};global.location={origin:'http://x',protocol:'https:'};
const mk=(id,name,state)=>({id,name,state,version:state==='ok'?'1.0':null,required_for:'processar vídeos',note:null,methods:state==='ok'?[]:[{id:'pip-target',label:'pip local',feasible:true,why:null,commands:['pip']}],recommended:state==='ok'?null:'pip-target'});
let CHECK={env:{os:{pretty:'Ubuntu 24.04',arch:'amd64'},cpu:4,ram_gb:8,ram_free_gb:5,disk_free_gb:90,python:{version:'3.12',ok:true,pip:true},root:false,sudo:false,pkg:'apt-get',net:{'pypi.org':true,'johnvansickle.com':true},port:8080,port_free:false},plan:[mk('ffmpeg','ffmpeg + ffprobe','ok'),mk('numpy','NumPy','ok'),mk('opencv','OpenCV','ok')],config:{workers:2,verify_slots:3,max_upload_mb:4000,job_timeout_min:120,metrics_retention_days:90,why:{workers:'x'}},checks:[{name:'Python',ok:true,required:true,hint:''}],defaults:{base_url:'https://selos.exemplo.com.br',secure_cookies:true,site_name:'Selos do Hospital'}};
const REPORT={certified:true,summary:{ok:30,warn:1,fail:0,skip:0},seconds:4.2,groups:['Dados','Segurança'],results:[{group:'Dados',label:'Backup + restauração de teste',status:'ok',detail:'backup conferido',hint:''},{group:'Segurança',label:'Senha provisória do root',status:'warn',detail:'ainda provisória',hint:'Troque a senha do root'}]};
let posted=null;global.fetch=async(p,o={})=>{const J=(x,s=200)=>({ok:s<300,status:s,json:async()=>x}),h=o.headers||{};
 if(p==='/api/install/auth')return J({token:'t'});if(p==='/api/install/check')return h['X-Install-Token']==='t'?J(CHECK):J({error:'x'},401);
 if(p==='/api/install'){posted=JSON.parse(o.body);return J({ok:true,report:REPORT})}return J({},404)};
new Function(src)();
const find=(n,fn)=>{if(typeof n==='string')return null;if(fn(n))return n;for(const k of n.kids){const r=find(k,fn);if(r)return r}return null};
const click=async txt=>{const b=find(root,n=>n.tag==='button'&&n.text.includes(txt));if(!b)throw new Error('botão não encontrado: '+txt);await b.on.click({target:b});await new Promise(r=>setTimeout(r,30))};
const sleep=ms=>new Promise(r=>setTimeout(r,ms));let bad=0;const ok=(c,l)=>{console.log('  '+(c?'OK    ':'FALHA ')+l);if(!c)bad++};
(async()=>{find(root,n=>n.tag==='input').on.input({target:{value:'AAAA-BBBB'}});await click('Verificar e continuar');await sleep(80);
 ok(root.text.includes('Recursos detectados')&&root.text.includes('Ubuntu 24.04'),'análise do servidor exibida');
 await click('Continuar');ok(root.text.includes('Ajustado aos recursos deste servidor'),'configuração conforme os recursos');
 const url=find(root,n=>n.tag==='input'&&n.attrs.value==='https://selos.exemplo.com.br');ok(!!url,'endereço público vem preenchido pelo pacote de instalação (install_defaults.json)');
 const nm=find(root,n=>n.tag==='input'&&n.attrs.value==='Selos do Hospital');ok(!!nm,'nome do sistema vem preenchido');
 const chk=find(root,n=>n.tag==='input'&&n.attrs.type==='checkbox'&&n.attrs.checked==='');ok(!!chk,'cookies seguros já ligados (endereço HTTPS)');
 const em=find(root,n=>n.tag==='input'&&n.attrs.type==='email');em.on.input({target:{value:'a@b.com'}});for(const t of['password']){const ps=[];(function w(n){if(typeof n==='string')return;if(n.tag==='input'&&n.attrs.type===t)ps.push(n);n.kids.forEach(w)})(root);ps.forEach(p=>p.on.input({target:{value:'senha-bem-forte-1'}}))}
 const nameI=find(root,n=>n.tag==='input'&&n.attrs.type==='text'&&n.attrs.value==='');if(nameI)nameI.on.input({target:{value:'Admin'}});
 await click('Instalar');await sleep(80);
 ok(posted&&posted.secure_cookies===true&&posted.base_url==='https://selos.exemplo.com.br','pedido de instalação usa os padrões do pacote');
 ok(root.text.includes('Instalação concluída')&&root.text.includes('Servidor certificado'),'tela final mostra o certificado de prontidão');
 ok(root.text.includes('Backup + restauração de teste')&&root.text.includes('Segurança'),'itens verificados aparecem por grupo');
 ok(root.text.includes('→ Troque a senha do root'),'avisos trazem a ação recomendada');
 ok(!!find(root,n=>n.tag==='a'&&n.attrs.download==='certificado-instalacao.json'),'relatório pode ser baixado');
 console.log(bad?bad+' FALHAS':'INSTALADOR (CERTIFICADO) OK');process.exit(bad?1:0)})().catch(e=>{console.error('ERRO',e);process.exit(2)});
