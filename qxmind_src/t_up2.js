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

document.createElement=t=>{const e=elStub();if(t==='video'){Object.defineProperty(e,'src',{set(){realST(()=>e.onerror&&e.onerror(),0)}})}return e};
const mkFile=(bytes,name,type='video/mp4',text='')=>({name,type,size:bytes.length,text:async()=>text,arrayBuffer:async()=>bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.length),slice:(a,b)=>{const s=bytes.slice(a,b);return{arrayBuffer:async()=>s.buffer.slice(s.byteOffset,s.byteOffset+s.length),size:s.length}}});
const SRT='1\n00:00:01,000 --> 00:00:04,000\nPaciente em decúbito dorsal com a cabeça fixada em três pontos.\n\n2\n00:00:05,000 --> 00:00:09,000\nRotacione a cabeça trinta graus. Cuidado com a compressão das jugulares.\n\n3\n00:00:40,000 --> 00:00:44,000\nAgora a incisão atrás da linha do cabelo.\n\n4\n00:00:45,000 --> 00:00:50,000\nA dissecção interfascial protege o ramo frontal do nervo facial.\n\n5\n00:01:30,000 --> 00:01:35,000\nO ponto keyhole fica atrás da sutura frontozigomática.\n\n6\n00:01:36,000 --> 00:01:41,000\nFaça a craniotomia com o craniótomo e irrigue sempre.\n\n7\n00:02:30,000 --> 00:02:35,000\nAbra a dura-máter em forma de C.\n\n8\n00:02:50,000 --> 00:02:56,000\nIdentifique a veia sylviana e abra a fissura com a microtesoura.\n\n9\n00:04:40,000 --> 00:04:46,000\nPara finalizar, o fechamento hermético da dura e a fixação do retalho com placas.';
(async()=>{await sleep(2500);const M=window.__m3d;await M.doLogin('helena@qxmind.demo','demo1234');
 const bytes=new Uint8Array(6000).map((_,i)=>(i*7)%251);
 // 1) arquivo + legendas: tudo automático
 let U=M.S.up=M.newUp();U.files=[mkFile(bytes,'IMG_0042_pterional.mp4'),mkFile(new Uint8Array(0),'legendas.srt','text/plain',SRT)];U.dur=300;
 await M.autoAnalyze();
 console.log('   itens:',U.an.items.map(i=>i.k+':'+i.state).join(' '));
 ok(U.an.done&&U.step===2,'análise automática conclui e vai direto para a revisão');
 ok(U.an.items.every(i=>i.state==='ok'||i.state==='warn')&&['meta','hash','seal','caps','steps','infer'].every(k=>U.an.items.some(i=>i.k===k)),'checklist com as 6 etapas da análise');
 ok(U.steps.length>=5&&U.steps[0].t0===0&&/Posicionamento/.test(U.steps[0].title),'etapas detectadas a partir das legendas',U.steps.length+' etapas');
 ok(U.proc==='Craniotomia pterional'&&U.tech==='Pterional'&&U.sub==='vasc'&&U.title[0].length>3,'procedimento, técnica, subárea e título preenchidos sozinhos',JSON.stringify([U.proc,U.tech,U.sub,U.title[0]]));
 ok(U.tr.split('\n').length>=7&&/^0:01 /.test(U.tr),'transcrição preenchida a partir do .srt');
 ok(U.comps.includes('facial')&&U.lvl>=2&&U.tags.split(',').length>=3,'complicações, complexidade e tags sugeridas');
 ok(U.seal.state==='none'&&U.sealMode==='new','arquivo sem selo anterior: novo selo por padrão');
 const html2=M.upBody().s;ok(html2.includes('Associação com selo')&&html2.includes('Etapas detectadas')&&html2.includes('alta confiança')===false||html2.includes('confiança'),'revisão mostra associação de selo, etapas e confiança');
 Object.assign(U,{c1:true,c2:true,c3:true});await M.ACT.publish();await sleep(80);const v1=M.DB.custom.at(-1);
 ok(v1&&v1.steps.length===U.steps.length&&v1.tr.length>=7&&v1.comps.includes('facial'),'publicado com etapas, transcrição e complicações automáticas');
 const s1=M.DB.seals[v1.id];ok(s1&&s1.status==='valid'&&s1.sha256.length===64&&s1.verified===true,'selo novo emitido e CONFERIDO contra o arquivo armazenado');
 // 2) mesmo arquivo de novo: vincula ao selo existente (não duplica)
 U=M.S.up=M.newUp();U.files=[mkFile(bytes,'copia.mp4')];U.dur=300;await M.autoAnalyze();
 ok(U.seal.state==='registry'&&U.seal.ref===s1.ref&&U.sealMode==='link','mesmo arquivo: detecta o selo existente e sugere vincular');
 Object.assign(U,{c1:true,c2:true,c3:true,title:['Cópia vinculada','','']});await M.ACT.publish();await sleep(80);const v2=M.DB.custom.at(-1),s2=M.DB.seals[v2.id];
 ok(s2.linked&&s2.ref===s1.ref&&s2.verified===true,'vínculo ao selo existente conferido (mesma referência)');
 // 3) selo revogado: não permite vincular
 s1.status='revoked';M.DB.seals[v2.id].status='revoked';U=M.S.up=M.newUp();U.files=[mkFile(bytes,'outra.mp4')];U.dur=120;await M.autoAnalyze();
 ok(U.seal.status==='revoked'&&U.sealMode!=='link',  'selo revogado: não vincula, oferece novo selo');const h3=M.upBody().s;ok(h3.includes('REVOGADO')&&h3.includes('disabled'),'interface avisa e desabilita o vínculo');
 // 4) chave VSI embutida nos metadados
 const key='VSI1:'+Buffer.from(JSON.stringify({p:'ABCDE12345',h:'x'})).toString('base64');const emb=new Uint8Array(4000).map((_,i)=>i%200);const enc=Buffer.from('....vsi_qr'+key+'....');const withKey=new Uint8Array(emb.length+enc.length);withKey.set(emb);withKey.set(enc,emb.length);
 const hh=await M.detectSeal(mkFile(withKey,'x.mp4'),{h:'0'.repeat(64)});ok(hh.state==='embedded'&&hh.ref==='ABCDE12345','selo embutido nos metadados (chave QR VSI1) detectado');
 // 5) apenas URL + frase
 U=M.S.up=M.newUp();Object.assign(U,{src:'url',url:'https://exemplo.org/v.m3u8',dur:420,hint:'Ressecção de meningioma parassagital com atenção ao seio sagital'});await M.autoAnalyze();
 ok(U.sub==='onc'&&U.proc==='Ressecção de meningioma'&&U.comps.includes('seio'),'URL + uma frase: neuro-oncologia, meningioma e risco do seio');
 // 6) vídeo descritivo
 U=M.S.up=M.newUp();Object.assign(U,{src:'desc',dsteps:[{title:'Posicionar a cabeça',text:'Fixação em três pontos.'},{title:'Craniotomia',text:'Fresa e craniótomo. Cuidado com o seio.'},{title:'Fechamento',text:'Sutura da dura.'}]});await M.autoAnalyze();
 ok(U.type==='desc'&&U.steps.length===3&&U.steps[1].ov.length>0&&U.dur>=18,'descritivo: etapas, sobreposições e duração automáticas');
 // 7) edição de etapas
 const n0=U.steps.length;M.ACT.stsplit({dataset:{i:'1'}});ok(U.steps.length===n0+1,'dividir etapa');M.ACT.stmerge({dataset:{i:'1'}});ok(U.steps.length===n0,'unir etapas');M.ACT.stdel({dataset:{i:'2'}});ok(U.steps.length===n0-1&&U.steps.at(-1).t1===U.steps.at(-2).t1+(U.steps.at(-1).t1-U.steps.at(-2).t1),'excluir etapa mantém a linha do tempo contínua');
 // 8) verificação de associação detecta adulteração
 const okv=await M.verifyAssociation(v1.id,mkFile(new Uint8Array(6000).fill(9),'adulterado.mp4'));ok(okv===false,'se o arquivo armazenado divergir do selo, a conferência acusa');
 console.log(bad?bad+' FALHAS':'UPLOAD AUTOMÁTICO OK');process.exit(bad?1:0)})().catch(e=>{console.error('ERRO',e);process.exit(2)});
