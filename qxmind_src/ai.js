/* ===== Motor de IA local (sem enviar dados): busca semântica, perguntas, resumo, GraphRAG em memória, protocolos ===== */
const norm=s=>String(s||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const STOP=new Set('a o as os um uma uns umas de do da dos das em no na nos nas por para com sem sobre entre e ou que se ao aos como mais menos muito pouco ja nao sim ser estar ter foi sao era the of and to in is are for on with how what when why do does el la los las un una y en con por para que como cuando donde qual quais e'.split(' '));
const stem=w=>{let x=w;if(x.length>5)x=x.replace(/(mente|amentos?|acoes|acao|idades?|ismos?)$/,'');if(x.length>4)x=x.replace(/(oes|aes|ais|eis|ois)$/,'a').replace(/(es|s)$/,'');return x};
const SYN={sangramento:['hemorragia','ruptura','sangrar'],hemorragia:['sangramento'],ruptura:['sangramento','rompimento'],tumor:['neoplasia','glioma','meningioma','lesao'],corte:['incisao'],incisao:['corte'],osso:['craniotomia','retalho','fresagem'],abrir:['craniotomia','abertura'],
 cabeca:['posicionamento','fixacao'],posicao:['posicionamento'],clipe:['clipagem','clip'],clipagem:['clipe'],vaso:['arteria','veia','vascular'],arteria:['vaso'],veia:['vaso'],seio:['sagital'],liquor:['fistula','liquorica'],vazamento:['fistula'],
 nervo:['facial','nervos'],infeccao:['assepsia','antibiotico','asseptica'],risco:['complicacao','atencao','erro'],erro:['complicacao','atencao'],cuidado:['atencao','evite'],dica:['dica'],
 bleeding:['sangramento','hemorragia'],rupture:['ruptura'],clip:['clipe','clipagem'],clipping:['clipagem','clipe'],aneurysm:['aneurisma'],tumor_en:['tumor'],skull:['craniotomia','osso'],craniotomy:['craniotomia'],incision:['incisao'],nerve:['nervo','facial'],vessel:['vaso','arteria'],
 leak:['fistula','liquor'],infection:['infeccao'],position:['posicionamento'],positioning:['posicionamento'],sinus:['seio'],complication:['complicacao'],shunt:['derivacao'],screw:['parafuso'],spine:['coluna'],brain:['cerebro'],
 sangrado:['sangramento'],hemorragia_es:['sangramento'],aneurisma:['aneurisma'],craneotomia:['craniotomia'],clip_es:['clipe'],complicacion:['complicacao'],incision_es:['incisao'],nervio:['nervo'],fuga:['fistula']};
const tokens=(s,expand)=>{const out=[];for(const w of norm(s).split(/[^a-z0-9]+/)){if(w.length<2||STOP.has(w))continue;out.push(stem(w));if(expand&&SYN[w])for(const y of SYN[w])out.push(stem(norm(y)))}return out};
const mmss=s=>{s=Math.max(0,Math.round(s));return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')};
/* distribui as etapas e as falas no tempo */
function prep(v){
 if(v._prepped&&v._prepKey===JSON.stringify([v.dur,(v.steps||[]).map(s=>[s.w,s.t0])]))return v;
 const S=v.steps||[],tot=S.reduce((a,s)=>a+(s.w||1),0)||1;let t=0;
 S.forEach(s=>{s.t0=s.t0!=null&&v._custom?s.t0:t;s.t1=s.t1!=null&&v._custom?s.t1:t+v.dur*(s.w||1)/tot;t=s.t1});
 if(!v.tr||!v._custom){v.tr=[];S.forEach((s,i)=>{const L=s.lines||[];L.forEach((x,j)=>v.tr.push({t:Math.round(s.t0+(s.t1-s.t0)*(j+.4)/Math.max(L.length,1)),text:x,step:i}))})}
 v._prepped=true;v._prepKey=JSON.stringify([v.dur,S.map(s=>[s.w,s.t0])]);return v}
/* índice BM25 */
function buildIndex(vids){const docs=[];
 for(const v of vids){prep(v);const T=(v.title&&v.title[0])||'';
  docs.push({vid:v.id,t:0,kind:'title',text:T+'. '+(v.desc||'')+' '+(v.tags||[]).join(' '),step:-1});
  (v.tr||[]).forEach(x=>docs.push({vid:v.id,t:x.t,kind:'tr',text:x.text,step:x.step}));
  (v.steps||[]).forEach((s,i)=>{docs.push({vid:v.id,t:Math.round(s.t0),kind:'step',text:s.title,step:i});(s.tips||[]).forEach(x=>docs.push({vid:v.id,t:Math.round((s.t0+s.t1)/2),kind:'tip',text:x,step:i}));(s.pit||[]).forEach(x=>docs.push({vid:v.id,t:Math.round((s.t0+s.t1)/2),kind:'pit',text:x,step:i}))})}
 const df={};let len=0;docs.forEach(d=>{d.tok=tokens(d.text);d.tf={};d.tok.forEach(w=>d.tf[w]=(d.tf[w]||0)+1);len+=d.tok.length;Object.keys(d.tf).forEach(w=>df[w]=(df[w]||0)+1)});
 return{docs,df,N:docs.length||1,avg:(len/(docs.length||1))||1}}
function bm25(ix,q,{k=10,vid=null,expand=true,minScore=0}={}){const qt=tokens(q,expand),k1=1.4,b=.75,res=[];if(!qt.length)return[];
 const uniq=[...new Set(qt)];
 for(const d of ix.docs){if(vid&&d.vid!==vid)continue;let s=0;for(const w of uniq){const f=d.tf[w];if(!f)continue;const idf=Math.log(1+(ix.N-(ix.df[w]||0)+.5)/((ix.df[w]||0)+.5));s+=idf*f*(k1+1)/(f+k1*(1-b+b*d.tok.length/ix.avg))}
  if(d.kind==='title')s*=.9;if(s>minScore)res.push({...d,score:s})}
 res.sort((a,b)=>b.score-a.score);return res.slice(0,k)}
/* busca semântica com agrupamento por vídeo */
function semanticSearch(ix,q,videos,k=12){const hits=bm25(ix,q,{k:60}),by={};
 for(const h of hits){const g=by[h.vid]=by[h.vid]||{vid:h.vid,score:0,hits:[]};g.score+=g.hits.length<3?h.score:h.score*.2;if(g.hits.length<3)g.hits.push(h)}
 return Object.values(by).sort((a,b)=>b.score-a.score).slice(0,k)}
/* Ask This Video: resposta extrativa baseada exclusivamente na transcrição */
function askVideo(ix,v,q){const hits=bm25(ix,q,{vid:v.id,k:6}).filter(h=>h.kind!=='title');
 if(!hits.length||hits[0].score<1.1)return{ok:false,text:null,cites:[]};
 const pick=[],seen=new Set();for(const h of hits){if(seen.has(h.text))continue;seen.add(h.text);pick.push(h);if(pick.length>=2)break}
 pick.sort((a,b)=>a.t-b.t);return{ok:true,cites:pick.map(h=>({t:h.t,kind:h.kind,text:h.text})),text:pick.map(h=>(h.kind==='pit'?'Atenção: ':h.kind==='tip'?'Dica: ':'')+h.text).join(' ')}}
/* Resumo automático (extrativo) */
function summarize(v,kbList,levels){prep(v);const tr=(v.tr||[]),freq={};tr.forEach(x=>tokens(x.text).forEach(w=>freq[w]=(freq[w]||0)+1));
 const sc=x=>{const t=tokens(x.text);return t.reduce((a,w)=>a+(freq[w]||0),0)/Math.sqrt(t.length||1)};
 const top=tr.map(x=>({...x,s:sc(x)})).sort((a,b)=>b.s-a.s).slice(0,Math.min(4,tr.length)).sort((a,b)=>a.t-b.t);
 const pits=[];(v.steps||[]).forEach(s=>(s.pit||[]).forEach(p=>pits.push({t:Math.round((s.t0+s.t1)/2),text:p})));
 const comps=(v.comps||[]).map(id=>kbList.find(k=>k.id===id)).filter(Boolean).map(k=>({name:k.name,min:k.min,max:k.max,level:levelFor(k.max,levels)}));
 return{overview:(v.steps||[]).length+' etapas · '+mmss(v.dur)+' min · complexidade '+(v.lvl||'-')+'/5',takeaways:top,pitfalls:pits.slice(0,4),comps}}
function levelFor(f,levels){for(const l of levels)if(f<=l.max)return l;return levels[levels.length-1]}
/* GraphRAG em memória: recupera nós relevantes e expande vizinhos do grafo */
function graphAsk(ix,q,videos,edges){const by=semanticSearch(ix,q,videos,3),ids=new Set(by.map(x=>x.vid)),ctx=[];
 for(const g of by){const v=videos.find(x=>x.id===g.vid);if(!v)continue;const rel=edges.filter(e=>e.a===v.id||e.b===v.id).map(e=>{const o=e.a===v.id?e.b:e.a,ov=videos.find(x=>x.id===o);return ov?{type:e.type,dir:e.a===v.id?'out':'in',id:o,title:ov.title[0]}:null}).filter(Boolean);ctx.push({v,hit:g.hits[0],rel})}
 return{ctx,ids:[...ids]}}
/* trilha adaptativa: percorre pré-requisitos até a complexidade permitida */
function adaptivePath(videos,edges,targetId,maxLvl,watched){const byId=Object.fromEntries(videos.map(v=>[v.id,v])),seen=new Set(),order=[];
 const visit=id=>{if(seen.has(id)||!byId[id])return;seen.add(id);edges.filter(e=>e.b===id&&e.type==='prerequisite').forEach(e=>visit(e.a));order.push(id)};
 visit(targetId);return order.map(id=>({id,lvl:byId[id].lvl,locked:byId[id].lvl>maxLvl&&id!==targetId,done:(watched[id]||0)>=.9}))}
/* Construtor de protocolo a partir de texto descritivo */
function buildProtocol(text,kb,levels){
 const lines=String(text||'').split(/\r?\n/).map(l=>l.trim()).filter(Boolean),steps=[];
 for(const l of lines){const m=l.match(/^(?:\d+[\).\-:]|[-*•])\s*(.+)$/);steps.push((m?m[1]:l).trim())}
 const out=steps.map((tx,i)=>{const nt=norm(tx);const risks=kb.filter(k=>k.kw.some(w=>nt.includes(norm(w)))).map(k=>({id:k.id,name:k.name,min:k.min,max:k.max,level:levelFor(k.max,levels),rescue:k.rescue,vars:k.vars})).sort((a,b)=>b.max-a.max).slice(0,3);
  const branches=[{type:'good',label:'Desfecho esperado: etapa concluída sem intercorrências'}];
  risks.forEach(r=>{(r.vars||[]).slice(0,1).forEach(v=>branches.push({type:'var',label:'Variação técnica: '+v}));branches.push({type:'bad',label:'Se ocorrer: '+r.name[0],risk:r.id,rescue:r.rescue})});
  return{n:i+1,text:tx,risks,hot:risks.some(r=>r.level.n>=3),branches}});
 const hot=out.filter(s=>s.hot).map(s=>s.n),all=out.flatMap(s=>s.risks),top=[...all].sort((a,b)=>b.max-a.max)[0];
 return{steps:out,hot,summary:out.length?out.length+' etapas; '+(hot.length?'pontos de maior frequência de complicações nas etapas '+hot.join(', ')+'; ':'sem pontos críticos identificados; ')+(top?'maior risco: '+top.name[0]+' ('+top.min+'–'+top.max+'%, nível '+top.level.n+').':'nenhuma complicação da base associada.')+'':'Nenhuma etapa informada.'}}
/* exportação para Neo4j (Cypher) */
function toCypher(videos,edges){const q=s=>"'"+String(s).replace(/\\/g,'\\\\').replace(/'/g,"\\'")+"'";let c='// QXMind — grafo de vídeos\n';
 videos.forEach(v=>{c+=`MERGE (:Video {id:${q(v.id)}, title:${q(v.title[0])}, area:${q(v.sub)}, type:${q(v.type)}, level:${v.lvl||0}});\n`});
 edges.forEach(e=>{c+=`MATCH (a:Video {id:${q(e.a)}}),(b:Video {id:${q(e.b)}}) MERGE (a)-[:${e.type.toUpperCase()}]->(b);\n`});return c}

/* ===== Detalhamento automático: fases cirúrgicas, legendas, metadados e tipo de procedimento ===== */
const PHASES=[
 {id:'pos',title:'Posicionamento e preparo',kw:['posicion','fixacao','fixar','fixada','decubito','rotacao','antissepsia','preparo','coxim','mayfield','campo cirurgico'],ov:['plane']},
 {id:'inc',title:'Incisão e acesso',kw:['incisao','retalho cutaneo','interfascial','musculo temporal','linha do cabelo','sobrancelha','pele','acesso','tragus'],ov:['nerve','vessel']},
 {id:'cranio',title:'Craniotomia / abertura óssea',kw:['craniotomia','trepanacao','fresa','craniotomo','keyhole','fresagem','laminectomia','facetectomia','asa do esfenoide','osso'],ov:['plane']},
 {id:'dura',title:'Abertura da dura-máter',kw:['dura-mater','durotomia','abertura da dura','abra a dura','aracnoide','dura'],ov:['vessel']},
 {id:'diss',title:'Dissecção e exposição',kw:['dissec','fissura','sylvian','sylviana','cisterna','microtesoura','exposicao','controle proximal','identifique','corredor'],ov:['vessel','nerve']},
 {id:'treat',title:'Tratamento / ressecção',kw:['resseccao','reseque','clipe','clipagem','descompressao','cage','parafuso','fenestracao','fenestre','eletrodo','implante','coagule','desvasculariz','dilate','perfure','aplique'],ov:['tumor','vessel']},
 {id:'check',title:'Verificação e hemostasia',kw:['hemostasia','verificacao','indocianina','icg','doppler','fluoroscopia','confira','confirme','irrigue','teste'],ov:['vessel']},
 {id:'close',title:'Fechamento',kw:['fechamento','fechar','feche','sutura','reconstru','placas','dreno','pos-operatorio','curativo','reaproxime'],ov:[]}];
const PROCS=[
 {name:'Craniotomia pterional',kw:['pterional'],tech:'Pterional',type:'tec',sub:'vasc'},{name:'Clipagem de aneurisma',kw:['clipagem','aneurisma','clipe','colo do aneurisma'],tech:'Microcirúrgica',type:'proc',sub:'vasc'},
 {name:'Abordagem supraorbitária',kw:['supraorbitaria','keyhole','sobrancelha'],tech:'Supraorbitária',type:'tec',sub:'base'},{name:'Ressecção de glioma',kw:['glioma','mapeamento','craniotomia acordada','eloquente'],tech:'Craniotomia acordada',type:'proc',sub:'onc'},
 {name:'Ressecção de meningioma',kw:['meningioma','parassagital'],tech:'Craniotomia sobre o seio',type:'proc',sub:'onc'},{name:'Derivação ventriculoperitoneal',kw:['ventriculoperitoneal','derivacao','valvula','hidrocefalia','cateter ventricular'],tech:'Ventrículo-peritoneal',type:'tec',sub:'ped'},
 {name:'Terceiroventriculostomia endoscópica',kw:['etv','terceiro ventriculo','ventriculostomia','endoscopio','endoscopica'],tech:'Endoscópica',type:'proc',sub:'ped'},{name:'Artrodese lombar',kw:['tlif','artrodese','parafuso pedicular','lombar','cage','fusao'],tech:'TLIF',type:'proc',sub:'col'},
 {name:'Laminectomia cervical',kw:['laminectomia','cervical','mielopatia'],tech:'Descompressão posterior',type:'tec',sub:'col'},{name:'Estimulação cerebral profunda',kw:['dbs','estimulacao cerebral','estereotax','eletrodo','microeletrodo','parkinson'],tech:'Estereotaxia',type:'proc',sub:'fun'},
 {name:'Drenagem de hematoma subdural',kw:['subdural','trepanacao','hematoma'],tech:'Trepanação',type:'proc',sub:'trauma'},{name:'Neuronavegação',kw:['neuronavegacao','tractografia','brain shift','registro do paciente'],tech:'Planejamento',type:'aula',sub:'onc'}];
const SUBKW={vasc:['aneurisma','arteria','clip','vascular','angiografia','willis','carotida','subaracnoide','cerebral media','pterional'],onc:['tumor','glioma','meningioma','resseccao','neuronavegacao','mapeamento','lesao expansiva'],col:['coluna','lombar','cervical','vertebra','pedicular','laminectomia','artrodese','tlif','disco','medula'],
 fun:['dbs','estimulacao','parkinson','estereotaxia','eletrodo','epilepsia','tremor'],ped:['hidrocefalia','derivacao','ventriculoperitoneal','etv','pediatrica','neonato','crianca','valvula'],base:['base do cranio','supraorbitaria','keyhole','hipofise','endonasal','acustico','selar'],trauma:['subdural','trauma','traumatismo','craniectomia','trepanacao','emergencia','extradural']};
const TYPEKW=[['caso',['caso clinico','paciente de','apresentacao do caso','historia clinica']],['aula',['aula','conceito','principios','introducao','revisao teorica']],['anat',['anatomia','estruturas','cisternas','poligono']],['comp',['complicacao','ruptura','resgate','intercorrencia','sangramento intraoperatorio']],['tec',['tecnica','passo a passo','como fazer']]];
const GENERIC=new Set('video paciente cirurgia procedimento etapa passo aqui agora entao depois antes sempre cuidado fazer vamos fazemos podemos devemos usamos usar podem deve devem tambem ainda onde quando muito pouco todo toda todos todas sobre entre durante apos essa esse isso esta este isto como para mais menos mesmo nosso nossa'.split(' '));
const CUE_TIP=/\b(dica|importante|lembre|sempre|prefira|recomend|mantenha|mantem)\b/,CUE_PIT=/\b(cuidado|atencao|evite|nunca|risco|complicacao|perigo|erro|nao deve|nao use)\b/,CUE_CHG=/^(agora|em seguida|a seguir|proximo passo|proxima etapa|primeiro|segundo|terceiro|por fim|finalmente|passo)\b/;
function kwHits(nt,kws){let n=0;for(const k of kws){let i=nt.indexOf(k),c=0;while(i>=0&&c<3){c++;i=nt.indexOf(k,i+k.length)}if(c)n+=1+Math.log(c)}return n}
function phaseOf(text){const nt=norm(text);let best=null,bs=0;for(const p of PHASES){const s=kwHits(nt,p.kw);if(s>bs){bs=s;best=p}}return best}
function ovFrom(text,base){const nt=norm(text),o=new Set(base||[]);if(/arteri|veia|vaso|sangr|ramo/.test(nt))o.add('vessel');if(/nervo/.test(nt))o.add('nerve');if(/plano|fascia|interfascial|periorbita/.test(nt))o.add('plane');if(/tumor|lesao|glioma|meningioma/.test(nt))o.add('tumor');return[...o]}
/* legendas: SRT, VTT, JSON (Whisper), "mm:ss texto" ou texto corrido */
function toSec(s){const m=String(s).trim().replace(',','.').split(':').map(Number);return m.length===3?m[0]*3600+m[1]*60+m[2]:m.length===2?m[0]*60+m[1]:m[0]}
function mergeCues(c){const out=[];for(const x of c){const p=out[out.length-1];if(p&&x.t-p.end<1.2&&!/[.!?…]$/.test(p.text)&&(p.text+' '+x.text).length<=140){p.text+=' '+x.text;p.end=x.end}else out.push({...x})}return out.map(({t,text})=>({t:Math.round(t),text:text.trim()}))}
function parseCaptions(raw,name){const s=String(raw||'').replace(/^\uFEFF/,'').trim();if(!s)return[];
 if(/^[\[{]/.test(s)){try{const j=JSON.parse(s),seg=Array.isArray(j)?j:j.segments||j.chunks||[];const c=seg.map(x=>({t:+(x.start??x.t??(x.timestamp&&x.timestamp[0])??0),end:+(x.end??x.t??0),text:String(x.text||'').trim()})).filter(x=>x.text);if(c.length)return mergeCues(c)}catch(e){}}
 const blocks=s.split(/\r?\n\s*\r?\n/),cues=[];
 for(const b of blocks){const L=b.split(/\r?\n/),i=L.findIndex(l=>/-->/.test(l));if(i<0)continue;const m=L[i].match(/(\d+:)?(\d+):(\d+)[.,](\d+)\s*-->\s*(?:(\d+:)?(\d+):(\d+)[.,](\d+))?/);if(!m)continue;const a=toSec(L[i].split('-->')[0]),b2=toSec((L[i].split('-->')[1]||'').trim().split(' ')[0]||a),txt=L.slice(i+1).join(' ').replace(/<[^>]+>/g,'').trim();if(txt)cues.push({t:a,end:isNaN(b2)?a:b2,text:txt})}
 if(cues.length)return mergeCues(cues);
 const lines=s.split(/\r?\n/).map(l=>l.trim()).filter(Boolean),tm=lines.map(l=>l.match(/^\[?(\d+:\d{2}(?::\d{2})?)\]?\s+(.*)$/));
 if(tm.filter(Boolean).length>=Math.max(2,lines.length/2))return tm.map((m,i)=>m?{t:Math.round(toSec(m[1])),text:m[2]}:null).filter(Boolean).sort((a,b)=>a.t-b.t);
 return s.split(/(?<=[.!?])\s+|\r?\n+/).map(x=>x.trim()).filter(x=>x.length>3).map(text=>({t:null,text}))}
function spread(lines,dur){const n=lines.length;return lines.map((x,i)=>x.t==null?{...x,t:Math.round(dur*(i+.3)/n)}:x)}
/* segmentação em etapas a partir das falas (sem precisar de modelo externo) */
function segmentSteps(lines,dur){if(!lines.length)return[];lines=spread(lines,dur).sort((a,b)=>a.t-b.t);
 const L=lines.map(x=>({...x,n:norm(x.text),ph:phaseOf(x.text)}));let last=null;L.forEach(x=>{if(x.ph)last=x.ph;else x.p2=last});let nxt=null;for(let i=L.length-1;i>=0;i--){if(L[i].ph)nxt=L[i].ph;else if(!L[i].p2)L[i].p2=nxt}
 const segs=[];let cur=null;L.forEach((x,i)=>{const ph=x.ph||x.p2||null,key=ph?ph.id:'none',cue=CUE_CHG.test(x.n);if(!cur||cur.key!==key||(cue&&cur.lines.length>=3&&x.t-cur.t0>dur*.18)){cur={key,ph,lines:[x],t0:i===0?0:x.t};segs.push(cur)}else cur.lines.push(x)});
 const minLen=Math.max(12,dur*.04),len=i=>(i+1<segs.length?segs[i+1].t0:dur)-segs[i].t0;
 for(let i=0;i<segs.length&&segs.length>1;){if(len(i)<minLen){const into=i>0?i-1:i+1,a=segs[Math.min(i,into)],b=segs[Math.max(i,into)];a.lines=a.lines.concat(b.lines);a.t0=Math.min(a.t0,b.t0);if(into<i&&false)a.key=a.key;segs.splice(Math.max(i,into),1);if(i>=segs.length)i=segs.length-1;continue}i++}
 const seen={};return segs.map((s,i)=>{const t0=i===0?0:s.t0,t1=i+1<segs.length?segs[i+1].t0:dur,base=s.ph?s.ph.title:'Etapa '+(i+1);seen[base]=(seen[base]||0)+1;const title=seen[base]>1?base+' ('+seen[base]+')':base,txt=s.lines.map(x=>x.text);
  return{title,w:Math.max(1,t1-t0),t0,t1,lines:txt,tips:s.lines.filter(x=>CUE_TIP.test(x.n)).map(x=>x.text).slice(0,2),pit:s.lines.filter(x=>CUE_PIT.test(x.n)).map(x=>x.text).slice(0,2),ov:ovFrom(txt.join(' '),s.ph?s.ph.ov:[]),auto:true}})}
function stepsFromText(text,dur){const raw=String(text||'').split(/\r?\n/).map(l=>l.trim()).filter(Boolean);let L=raw.length>=2?raw.map(l=>l.replace(/^(?:\d+[\).\-:]|[-*•])\s*/,'')):String(text||'').split(/(?<=[.!?])\s+/).map(x=>x.trim()).filter(x=>x.length>6);if(!L.length)return[];
 const w=L.map(x=>Math.max(3,x.split(/\s+/).length)),tot=w.reduce((a,b)=>a+b,0);let t=0;return L.map((x,i)=>{const t0=t,t1=i===L.length-1?dur:t+dur*w[i]/tot;t=t1;const ph=phaseOf(x);return{title:x.length>60?(ph?ph.title:'Etapa '+(i+1)):x,w:Math.max(1,t1-t0),t0,t1,lines:x.length>60?[x]:[],tips:[],pit:CUE_PIT.test(norm(x))?[x]:[],ov:ovFrom(x,ph?ph.ov:[]),auto:true}})}
/* inferência de metadados: subárea, tipo, procedimento, técnica, tags, complexidade e complicações */
function inferMeta({fileName='',title='',hint='',tr=[],steps=[],dur=0,kb=KB,levels=LEVELS,desc=false}){
 const clean=String(fileName).replace(/\.[a-z0-9]{2,4}$/i,'').replace(/[_\-.]+/g,' ').trim(),text=[clean,title,hint,tr.map(x=>x.text).join(' '),steps.map(s=>s.title+' '+(s.lines||[]).join(' ')).join(' ')].join(' '),nt=norm(text);
 const sc=Object.entries(SUBKW).map(([id,k])=>[id,kwHits(nt,k)]).sort((a,b)=>b[1]-a[1]),tot=sc.reduce((a,b)=>a+b[1],0)||1;
 const meta=norm(clean+' '+title+' '+hint),pr=PROCS.map(p=>({p,s:kwHits(nt,p.kw)+3*kwHits(meta,p.kw)+(nt.includes(norm(p.name))?3:0)})).sort((a,b)=>b.s-a.s),bp=pr[0].s>=1?pr[0]:null;
 let sub=sc[0][1]>0?sc[0][0]:(bp?bp.p.sub:'vasc'),subConf=sc[0][1]>0?Math.min(.99,.35+sc[0][1]/tot*.65):.2;if(bp&&bp.s>=2&&sc[0][1]>0&&bp.p.sub!==sub&&bp.s>sc[0][1]){sub=bp.p.sub;subConf=.6}
 let type='proc',typeConf=.35;const nsteps=steps.length;for(const[ty,kws]of TYPEKW){const s=kwHits(nt,kws);if(s>=1){type=ty;typeConf=Math.min(.9,.5+s*.15);break}}
 if(typeConf<=.35&&bp){type=bp.p.type;typeConf=.5}else if(typeConf<=.35){type=nsteps>=4&&dur>300?'proc':'tec'}
 if(desc){type='desc';typeConf=1}
 const comps=kb.filter(k=>kwHits(nt,k.kw.map(norm))>=1).sort((a,b)=>b.max-a.max).slice(0,5),maxLv=comps.length?levelFor(Math.max(...comps.map(c=>c.max)),levels).n:2;
 let lvl=Math.max(1,Math.min(5,maxLv+(dur>900?1:0)+(nsteps>=7?1:0)));
 const words={};String(text).split(/[^\p{L}\p{N}-]+/u).forEach(w=>{const n=norm(w);if(n.length<5||STOP.has(n)||GENERIC.has(n)||/^\d+$/.test(n))return;const e=words[n]||(words[n]={w:w.toLowerCase(),c:0});e.c++});
 const dom=new Set([...Object.values(SUBKW).flat(),...PROCS.flatMap(p=>p.kw),...PHASES.flatMap(p=>p.kw)].map(norm));
 const tags=Object.entries(words).map(([n,e])=>[e.w,e.c*(dom.has(n)||[...dom].some(d=>d.length>4&&n.startsWith(d.slice(0,Math.max(5,d.length-2))))?3:1)]).sort((a,b)=>b[1]-a[1]).slice(0,6).map(x=>x[0]);
 const ttl=/^(img|vid|mov|dsc|pxl|screen|video|clip)?\s*[\d\s]*$/i.test(clean)||clean.length<4?(bp?bp.p.name:''):clean.charAt(0).toUpperCase()+clean.slice(1);
 const firstSent=(tr.slice(0,2).map(x=>x.text).join(' ')||hint||'').slice(0,240);
 return{sub,subConf,type,typeConf,proc:bp?bp.p.name:'',procConf:bp?Math.min(.95,.4+bp.s*.12):0,tech:bp?bp.p.tech:'',tags,comps:comps.map(c=>c.id),lvl,lvlConf:comps.length?.7:.4,title:ttl,desc:firstSent}}
