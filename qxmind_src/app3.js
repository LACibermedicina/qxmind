/* ===== Interface (parte 3): ações, formulários, roteador e inicialização ===== */
const modal=(inner,onClose)=>{const m=document.createElement('div');m.className='modal';m.innerHTML='<div class="box">'+inner.s+'</div>';m.addEventListener('click',e=>{if(e.target===m||e.target.closest('[data-close]')){m.remove();onClose&&onClose()}});document.body.append(m);return m};
async function verifySeal(file,v){const out=$('#vres');out.style.color='';out.textContent=t('verifying');let srv=null;
 try{const r=await fetch('/api/public/verify',{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file});if(r.ok&&(r.headers.get('content-type')||'').includes('json'))srv=await r.json()}catch(e){}
 if(srv&&srv.present){out.style.color=srv.status==='valid'?'#2f7a70':'#e11d48';out.textContent=t('srvVerify')+': '+(srv.integrity==='intact'?t('intact'):t('altered'))+' · '+(srv.status==='valid'?t('sealOn'):t('sealRev'));return}
 const h=await fileHash(file),hit=Object.entries(DB.seals).find(([id,s])=>s.sha256&&s.sha256===h.h);
 if(hit){const[id,s]=hit,same=id===v.id;out.style.color=s.status==='valid'?'#2f7a70':'#e11d48';out.textContent=(same?t('matchThis'):t('matchOther')+': '+nm((getV(id)||{title:['?']}).title))+' · '+(s.status==='valid'?t('intact')+' · '+t('sealOn'):t('sealRev'))+(h.sampled?' ('+t('sampledHash')+')':'')}
 else if(v.sealInfo&&!v.sealInfo.sha256){out.style.color='#b45309';out.textContent=t('demoNoRef')}
 else{out.style.color='#e11d48';out.textContent=t('noMatch')}}
async function addSealTo(id){const v=getV(id);let h=null;if(v.fileId){try{const f=await IDB.get('files',v.fileId);if(f)h=await fileHash(f)}catch(e){}}
 DB.seals[id]={status:'valid',ref:'S'+id.replace(/\W/g,'').slice(0,8).toUpperCase(),sha256:h?h.h:null,sampled:h?h.sampled:false,ts:new Date().toISOString(),layers:['sha256+data','selo visível',h?'registro local':'registro'],local:true};dirty();toast(t('sealAdded'))}
function openDecisionEditor(v,i){const B=i!=null?v.branches[i]:{t:S.pl?S.pl.t/v.dur:.5,prompt:'',opts:[{label:'',type:'ideal',to:'',out:''},{label:'',type:'bad',to:'',out:''}]};if(S.pl)S.pl.pause();
 const opts=getV&&visible().filter(x=>x.id!==v.id),row=(o,k)=>html`<div class="pn"><input class="inp" data-o="label" data-k="${k}" placeholder="${t('optLabel')}" value="${esc(o.label)}"><div class="row" style="margin-top:6px"><select class="sel" data-o="type" data-k="${k}" style="flex:1">${['ideal','ok','bad'].map(ty=>html`<option value="${ty}" ${o.type===ty?'selected':''}>${t('o_'+ty)}</option>`)}</select><select class="sel" data-o="to" data-k="${k}" style="flex:2"><option value="">${t('noTarget')}</option>${opts.map(x=>html`<option value="${x.id}" ${o.to===x.id?'selected':''}>${nm(x.title).slice(0,44)}</option>`)}</select></div><input class="inp" data-o="out" data-k="${k}" placeholder="${t('outcomeTxt')}" style="margin-top:6px" value="${esc(o.out||'')}"></div>`;
 let cur=JSON.parse(JSON.stringify(B));const draw=()=>{m.querySelector('.box').innerHTML=html`<h3>${i!=null?t('editDecision'):t('addDecision')} · ${mm(cur.t*v.dur)}</h3><label class="f">${t('prompt')}</label><input class="inp" id="dprompt" value="${esc(cur.prompt)}">${cur.opts.map(row)}<div class="row"><button class="btn sm" data-addopt ${cur.opts.length>=4?'disabled':''}>${ic('plus',13)}${t('addOption')}</button><div class="sp"></div><button class="btn" data-close>${t('cancel')}</button><button class="btn pri" data-savedec>${t('save')}</button></div>`.s};
 const m=modal(html``,()=>{});draw();
 m.addEventListener('input',e=>{const o=e.target.dataset;if(e.target.id==='dprompt')cur.prompt=e.target.value;else if(o.o)cur.opts[+o.k][o.o]=e.target.value});
 m.addEventListener('click',e=>{if(e.target.closest('[data-addopt]')){cur.opts.push({label:'',type:'ok',to:'',out:''});draw()}if(e.target.closest('[data-savedec]')){if(!cur.prompt.trim()||cur.opts.filter(o=>o.label.trim()).length<2){toast(t('errDecision'));return}cur.opts=cur.opts.filter(o=>o.label.trim()).map(o=>({...o,to:o.to||null}));
   const L=(v.branches||[]).slice();if(i!=null)L[i]=cur;else L.push(cur);L.sort((a,b)=>a.t-b.t);v.branches=L;
   if(VIDEOS.includes(v))DB.ovr[v.id]={...(DB.ovr[v.id]||{}),branches:L};
   cur.opts.forEach(o=>{if(o.to&&!DB.edges.some(e=>e.a===v.id&&e.b===o.to&&e.type===(o.type==='ideal'?'outcome_good':o.type==='bad'?'outcome_bad':'next'))&&!DB.edges.some(e=>e.a===v.id&&e.b===o.to))DB.edges.push({a:v.id,b:o.to,type:o.type==='ideal'?'outcome_good':o.type==='bad'?'outcome_bad':'next'})});
   dirty();m.remove();S.markers&&S.markers();refreshPanel();toast(t('saved'))}})}
function plModal(vid){const mine=DB.playlists.filter(p=>p.owner===auth.user.id);const m=modal(html`<h3>${t('addToPl')}</h3>${mine.map(p=>html`<label class="pn row" style="cursor:pointer"><input type="checkbox" data-pl="${p.id}" ${p.items.includes(vid)?'checked':''}> ${p.name}</label>`)}<form data-form="newplm" class="row"><input class="inp" name="name" placeholder="${t('plName')}" style="flex:1"><button class="btn pri">${t('create')}</button></form><div class="row" style="margin-top:8px"><div class="sp"></div><button class="btn pri" data-close>OK</button></div>`);
 m.addEventListener('change',e=>{const id=e.target.dataset.pl;if(!id)return;const p=DB.playlists.find(x=>x.id===id);if(e.target.checked){if(!p.items.includes(vid))p.items.push(vid)}else p.items=p.items.filter(x=>x!==vid);save()});
 m.addEventListener('submit',e=>{e.preventDefault();const n=new FormData(e.target).get('name').trim();if(!n)return;const p={id:uid('p'),name:n,owner:auth.user.id,items:[vid]};DB.playlists.push(p);save();m.remove();toast(t('saved'))})}
function dictate(target){if(!SPEECH)return toast(t('noSpeech'));const r=new SPEECH();r.lang=LANG==='pt'?'pt-BR':LANG==='es'?'es-ES':'en-US';r.interimResults=false;r.continuous=false;toast(t('listening'));
 r.onresult=ev=>{const txt=ev.results[0][0].transcript;const U=S.up;if(target==='tr'){U.tr+=(U.tr?'\n':'')+mm(S.dictT||0)+' '+txt;S.dictT=(S.dictT||0)+Math.max(5,txt.split(' ').length/2.3)}else{const s=U.dsteps[+target];s.text+=(s.text?'\n':'')+txt}refreshUp()};r.onerror=()=>toast(t('noSpeech'));r.start()}
const ACT={
 side:()=>{S.side=!S.side;render()},
 tsearch:()=>{S.sopen=!S.sopen;render();const i=$('.search input');i&&i.focus()},
 ttheater:()=>{S.theater=!S.theater;const w=$('.watch');w&&w.classList.toggle('theater',S.theater);S.pl&&setTimeout(()=>S.pl.size(),50)},
 tpip:()=>{const v=S.pl&&S.pl.vid;if(!v||!v.requestPictureInPicture)return toast(t('noPip'));document.pictureInPictureElement?document.exitPictureInPicture():v.requestPictureInPicture().catch(()=>toast(t('noPip')))},
 shortcuts:()=>modal(html`<h3>${t('shortcuts')}</h3><table class="tbl">${[[' / K','kbPlay'],['J / L','kbSeek10'],['← / →','kbSeek5'],['F','kbFs'],['C','kbSubs'],['O','kbOv'],['I','kbInt'],['T','kbTheater'],['< / >','kbSpeed'],['/','kbSearch'],['G','kbGraph'],['?','shortcuts']].map(([k,l])=>html`<tr><td><span class="kbd">${k.trim()||'Espaço'}</span></td><td>${t(l)}</td></tr>`)}</table><div class="row" style="margin-top:10px"><div class="sp"></div><button class="btn pri" data-close>OK</button></div>`),
 theme:()=>{const d=document.documentElement,n=d.dataset.theme==='dark'?'light':'dark';d.dataset.theme=n;store.set('m3d.prefs',{...store.get('m3d.prefs',{}),theme:n});render()},
 logout:async()=>{if(SRV.on){try{await srvApi('/api/auth/logout',{body:{}})}catch(e){}SRV.logged=false;SRV.csrf=null;DB=shapeDB({},{});VCACHE=null;auth.user=null;S.up=null;SOC.me=null;SOC.seen=null;SOC.unread=0;SOC.av={};stReset();go('');render();return}Auth.clear();auth.user=null;S.up=null;stReset();go('');render()},
 demo:async(el)=>{await doLogin(el.dataset.email,'demo1234')},
 area:el=>{S.F.area=el.dataset.v;S.F.sub='';S.F.page=1;go('');render()},sub:el=>{S.F.sub=el.dataset.v;S.F.page=1;go('');render()},type:el=>{S.F.type=el.dataset.v;S.F.page=1;go('');render()},
 refresh:async()=>{const p=$('#ptr');if(p)p.textContent='…';await new Promise(r=>setTimeout(r,350));VCACHE=null;S.F.page=1;render();toast(t('updated'))},
 page:el=>{S.F.page=+el.dataset.v;render();window.scrollTo(0,0)},
 wtab:el=>{S.wtab=el.dataset.v;refreshPanel()},seek:el=>{if(S.pl){S.pl.seek(+el.dataset.t);if($('#gate'))return;S.pl.play()}},
 tov:()=>{if(S.pl){S.pl.overlay=!S.pl.overlay;setToggle('bov',S.pl.overlay)}},tsub:()=>{if(S.pl){S.pl.subs=!S.pl.subs;setToggle('bsub',S.pl.subs)}},
 tnarr:()=>{S.narrOn=!S.narrOn;setToggle('bnarr',S.narrOn);if(!S.narrOn&&window.speechSynthesis)speechSynthesis.cancel()},
 tint:()=>{S.interactive=!S.interactive;S.shown={};setToggle('bint',S.interactive);if(S.wtab==='int')refreshPanel();toast(S.interactive?t('intOn'):t('intOff'))},
 fs:()=>{const e=$('#pfull');(document.fullscreenElement?document.exitFullscreen():e.requestFullscreen&&e.requestFullscreen())},
 follow:el=>{const id=el.dataset.id;DB.follows[id]=!DB.follows[id];save();if(S.pl){el.classList.toggle('pri',DB.follows[id]);el.textContent=DB.follows[id]?t('followingB'):t('follow');return}render()},
 /* favoritar não recarrega a página: o vídeo continua tocando */
 fav:el=>{const id=el.dataset.id,on=DB.fav[id]=!DB.fav[id];save();$$('[data-act=fav][data-id="'+id+'"]').forEach(b=>{b.classList.toggle(b.classList.contains('ov')?'on':'pri',on);b.setAttribute('aria-pressed',on)});toast(on?sc('favOn'):sc('favOff'));if(!on&&parseRoute().r==='favorites')render()},
 fltog:()=>{S.fopen=!S.fopen;render()},fltclr:()=>{Object.assign(S.F,{seal:'all',vis:'all',tech:'',author:'',tag:'',level:0,page:1});render()},
 addpl:el=>plModal(el.dataset.id),share:()=>{const u=location.href;navigator.clipboard&&navigator.clipboard.writeText(u).then(()=>toast(t('copied')),()=>toast(u))},
 togvis:el=>{const v=getV(el.dataset.id);const nv=v.vis==='public'?'private':'public';if(VIDEOS.includes(v))DB.ovr[v.id]={...(DB.ovr[v.id]||{}),vis:nv};else v.vis=nv;dirty();render();toast(nv==='public'?t('nowPublic'):t('nowPrivate'))},
 addseal:async el=>{await addSealTo(el.dataset.id);render()},sealrev:el=>{DB.seals[el.dataset.id].status='revoked';dirty();render()},sealres:el=>{DB.seals[el.dataset.id].status='valid';dirty();render()},
 verify:async el=>{const f=el.files[0];if(f)await verifySeal(f,getV(el.dataset.id))},
 gate:()=>{DB.consent[auth.user.id]=Date.now();save();const g=$('#gate');g&&g.remove();const w=$('#pwrap');w&&w.classList.remove('gated');if(S.pl){S.pl.size&&S.pl.size();S.pl.play()}},
 trq:el=>{S.trq=el.value;const p=$('#wpanel');if(p){p.innerHTML=tabContent.tr(S.cur).s;const i=$('[data-act=trq]');i.focus();i.setSelectionRange(99,99)}},
 sum:()=>{S.sum=S.cur.id;refreshPanel()},clike:el=>{const c=DB.comments.find(x=>x.id===el.dataset.id);c.likes=(c.likes||0)+1;save();refreshPanel()},cdel:el=>{DB.comments=DB.comments.filter(x=>x.id!==el.dataset.id);save();refreshPanel();S.markers&&S.markers()},
 creply:el=>{const x=prompt(t('reply'));if(!x)return;const c=DB.comments.find(c=>c.id===el.dataset.id);(c.replies=c.replies||[]).push({name:auth.user.name,text:x,ts:new Date().toISOString()});save();refreshPanel()},
 pick:el=>{const v=S.cur,b=v.branches[+el.dataset.i],o=b.opts[+el.dataset.k];S.path.push({id:v.id,label:o.label,type:o.type});const box=$('#decbox');box.innerHTML=html`<div class="dec"><div class="box"><h3>${b.prompt}</h3>${b.opts.map((x,k)=>html`<div class="opt ${k===+el.dataset.k?'ot-'+o.type:''}" style="cursor:default;opacity:${k===+el.dataset.k?1:.55}">${x.label}</div>`)}<div class="pn" style="border-left:5px solid ${o.type==='ideal'?'#22c55e':o.type==='ok'?'#f59e0b':'#e11d48'}"><b>${t('o_'+o.type)}</b><p style="margin:4px 0 0">${o.out||''}</p></div><div class="row"><div class="sp"></div>${o.to?html`<button class="btn" data-go="watch/${o.to}">${ic('route',14)}${t('openOutcome')}: ${nm(getV(o.to).title).slice(0,34)}</button>`:''}<button class="btn pri" data-act="skipdec">${t('continue')}</button></div></div></div>`.s;const pb=$('#wpanel');},
 skipdec:()=>{const b=$('#decbox');b.innerHTML='';S.pl&&S.pl.play()},clrpath:()=>{S.path=[];render()},
 adddec:()=>openDecisionEditor(S.cur),editdec:el=>openDecisionEditor(S.cur,+el.dataset.i),deldec:el=>{const v=S.cur,L=v.branches.filter((_,i)=>i!==+el.dataset.i);v.branches=L;if(VIDEOS.includes(v))DB.ovr[v.id]={...(DB.ovr[v.id]||{}),branches:L};dirty();refreshPanel();S.markers&&S.markers()},
 verifyInput:()=>{},
 gmax:el=>{S.gmax=+el.value;$('#gml').textContent=ROMAN[S.gmax]+' · '+lvlName(S.gmax);if(S.gr)S.gr.o.maxLvl=S.gmax},
 gfocus:el=>go('graph/'+el.value),cypher:()=>{const V=visible(),ids=new Set(V.map(v=>v.id)),c=toCypher(V,DB.edges.filter(e=>ids.has(e.a)&&ids.has(e.b)));const m=modal(html`<h3>Neo4j · Cypher</h3><textarea class="ta" rows="14" readonly style="font-family:monospace;font-size:12px">${c}</textarea><div class="row" style="margin-top:8px"><div class="sp"></div><button class="btn pri" data-close>OK</button></div>`)},
 mkpath:()=>{const id=$('#ptarget').value,P=adaptivePath(visible(),DB.edges,id,S.gmax,DB.prog);$('#gpath').innerHTML=html`<ol style="margin:8px 0 0 18px;padding:0">${P.map(p=>{const v=getV(p.id);return html`<li style="margin:5px 0">${lvTag(p.lvl)} <a href="#/watch/${p.id}" style="font-weight:600">${nm(v.title)}</a> ${p.done?html`<span class="tag seal-ok">${t('done')}</span>`:''}${p.locked?html`<span class="tag priv">${ic('lock',11)} ${t('aboveLevel')}</span>`:''}</li>`})}</ol>${P.some(p=>p.locked)?html`<p class="mut sm">${t('lockedNote')}</p>`:''}`.s},
 addedge:el=>{const a=el.dataset.id,b=$('#rto').value,ty=$('#rtype').value;if(DB.edges.some(e=>e.a===a&&e.b===b&&e.type===ty))return toast(t('exists'));DB.edges.push({a,b,type:ty});save();reloadGraph();$('#gsum').innerHTML=flowSummary(getV(S.gfocus)).s},
 deledge:el=>{DB.edges.splice(+el.dataset.i,1);S.gsel=null;save();reloadGraph();$('#gsum').innerHTML=flowSummary(getV(S.gfocus)).s},
 edtype:el=>{DB.edges[+el.dataset.i].type=el.value;S.gsel={type:'edge',e:DB.edges[+el.dataset.i]};save();reloadGraph();$('#gsum').innerHTML=flowSummary(getV(S.gfocus)).s},
 swapedge:el=>{const e=DB.edges[+el.dataset.i];[e.a,e.b]=[e.b,e.a];S.gsel={type:'edge',e};save();reloadGraph()},
 plplay:el=>{const p=DB.playlists.find(x=>x.id===el.dataset.id);if(p&&p.items.length){S.plId=p.id;go('watch/'+p.items[0])}},pldel:el=>{DB.playlists=DB.playlists.filter(p=>p.id!==el.dataset.id);save();render()},plrm:el=>{const p=DB.playlists.find(x=>x.id===el.dataset.id);p.items=p.items.filter(x=>x!==el.dataset.v);save();render()},
 simpick:el=>simAnswer(+el.dataset.k),simnext:()=>{S.sim.i++;simRender()},simagain:el=>simStart(SCEN.find(s=>s.id===el.dataset.id)),
 mkproto:()=>{S.pq=$('#pqtxt').value;render()},exproto:()=>{S.pq=EXAMPLE;render()},
 proto2vid:()=>{const P=buildProtocol(S.pq,DB.kb,DB.levels);let t0=0;const steps=P.steps.map(s=>{const d=Math.max(8,Math.round((s.text.split(' ').length+s.branches.length*6)/2.3)),o={title:s.text,w:d,t0,t1:t0+d,lines:s.branches.map(b=>b.label),tips:s.branches.filter(b=>b.type==='var').map(b=>b.label),pit:s.risks.map(r=>nm(r.name)+' ('+r.min+'–'+r.max+'%, '+t('level')+' '+ROMAN[r.level.n]+')'),ov:[]};t0+=d;return o});
  const tr=[];steps.forEach((s,i)=>s.lines.forEach((l,j)=>tr.push({t:Math.round(s.t0+(s.t1-s.t0)*(j+.4)/s.lines.length),text:l,step:i})));const id='c'+Date.now().toString(36),v={id,title:[t('protocolWord')+' '+new Date().toLocaleDateString(),'Protocol','Protocolo'],sub:'vasc',type:'desc',kind:'desc',proc:t('protocolWord'),tech:'',author:auth.user.author||'a1',tags:['protocolo'],lvl:3,vis:'private',views:0,date:new Date().toISOString().slice(0,10),desc:P.summary,owner:auth.user.id,seed:7,motif:'brain',comps:[...new Set(P.steps.flatMap(s=>s.risks.map(r=>r.id)))],branches:[],_custom:true,dur:t0,steps,tr,sensitive:false};DB.custom.push(v);dirty();toast(t('saved'));go('watch/'+id)},
 upback:()=>{const U=S.up;U.step=1;U.an.done=false;render()},publish:()=>publish(),
 analyze:()=>{const U=S.up;if(U.src==='url'&&!/^https?:\/\//.test(U.url))return toast(t('errUrl'));if(U.src==='desc'&&!U.dsteps.some(s=>s.title.trim()||s.text.trim()))return toast(t('errSteps'));return autoAnalyze()},
 stdel:el=>{const U=S.up,i=+el.dataset.i;if(U.steps.length<2)return;const s=U.steps[i];if(i>0)U.steps[i-1].t1=s.t1;else U.steps[1].t0=0;U.steps.splice(i,1);refreshUp()},
 stmerge:el=>{const U=S.up,i=+el.dataset.i,a=U.steps[i],b=U.steps[i+1];if(!b)return;a.t1=b.t1;a.w=a.t1-a.t0;a.lines=(a.lines||[]).concat(b.lines||[]);a.tips=(a.tips||[]).concat(b.tips||[]);a.pit=(a.pit||[]).concat(b.pit||[]);a.ov=[...new Set((a.ov||[]).concat(b.ov||[]))];U.steps.splice(i+1,1);refreshUp()},
 stsplit:el=>{const U=S.up,i=+el.dataset.i,a=U.steps[i],mid=a.t0+(a.t1-a.t0)/2,L=a.lines||[],h=Math.ceil(L.length/2),n={title:a.title+' (2)',t0:mid,t1:a.t1,w:a.t1-mid,lines:L.slice(h),tips:[],pit:[],ov:(a.ov||[]).slice()};a.t1=mid;a.w=mid-a.t0;a.lines=L.slice(0,h);U.steps.splice(i+1,0,n);refreshUp()},
 dictate:el=>dictate(el.dataset.i),dsadd:()=>{S.up.dsteps.push({title:'',text:''});refreshUp()},dsdel:el=>{S.up.dsteps.splice(+el.dataset.i,1);refreshUp()},
 cutadd:()=>{const U=S.up;if(!U.cuts.length)U.cuts=[[0,U.dur]];U.cuts.push([0,U.dur]);refreshUp()},cutdel:el=>{S.up.cuts.splice(+el.dataset.i,1);refreshUp()},
 markin:el=>{const v=$('#cutvid');if(v){S.up.cuts[+el.dataset.i][0]=v.currentTime;refreshUp()}},markout:el=>{const v=$('#cutvid');if(v){S.up.cuts[+el.dataset.i][1]=v.currentTime;refreshUp()}},
 urole:el=>{DB.users.find(u=>u.id===el.dataset.id).role=el.value;save();toast(t('saved'))},uact:el=>{const u=DB.users.find(u=>u.id===el.dataset.id);if(u.id===auth.user.id)return toast(t('selfBlock'));u.active=!u.active;save();render()},
 export:()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(DB,null,1)],{type:'application/json'}));a.download='qxmind-m3d-backup.json';a.click()},
 import:async el=>{if(SRV.on)return toast(t('srvNoLocal'));try{const d=JSON.parse(await el.files[0].text());if(!d||d.v!==1||!d.users)throw 0;DB=d;VCACHE=null;save();toast(t('saved'));location.reload()}catch(e){toast(t('invalidFile'))}},
 reset:()=>{if(SRV.on)return toast(t('srvNoLocal'));if(confirm(t('confirmReset'))){store.del(DBK);Auth.clear();location.reload()}}};
Object.assign(ACT,SOCACT,STACT,{magicSend:()=>magicSend(),magicGo:()=>magicGo(),lgBack:()=>lgBack(),lgReset:()=>{history.replaceState(null,'',location.pathname);render()}});
document.addEventListener('click',e=>{const a=e.target.closest('[data-act]'),g=e.target.closest('[data-go]');
 if(a&&!['INPUT','SELECT','TEXTAREA'].includes(a.tagName)){e.preventDefault();Promise.resolve(ACT[a.dataset.act]&&ACT[a.dataset.act](a,e)).catch(er=>{console.error(er);toast(String(er.message||er))});return}
 if(g&&!e.target.closest('input,select,textarea')){const h=g.dataset.go;e.preventDefault();go(h)}});
document.addEventListener('change',e=>{const el=e.target,a=el.closest('[data-act]');
 if(a&&['SELECT','INPUT'].includes(a.tagName)&&!['range'].includes(a.type)&&a.dataset.act!=='trq')Promise.resolve(ACT[a.dataset.act](a,e)).catch(er=>toast(String(er.message||er)));
 if(el.id==='gck'){const b=$('#gbtn');if(b)b.disabled=!el.checked}
 if(el.dataset.f!=null){const k=el.dataset.f;S.F[k]=k==='level'?+el.value:el.value;S.F.page=1;render()}
 if(el.id==='lg'){LANG=el.value;store.set('m3d.prefs',{...store.get('m3d.prefs',{}),lang:LANG});document.documentElement.lang=LANG==='pt'?'pt-BR':LANG;render()}
 if(el.dataset.set){DB.settings[el.dataset.set]=el.value;save();toast(t('saved'))}if(el.dataset.setc){DB.settings[el.dataset.setc]=el.checked;save();toast(t('saved'))}
 if(el.dataset.kbl!=null){const l=DB.levels[+el.dataset.i],k=el.dataset.kbl;if(k==='name')l.name[0]=el.value;else if(k==='max')l.max=+el.value;else l.color=el.value;save();render()}
 if(el.dataset.kbk!=null){const kb=DB.kb[+el.dataset.i],k=el.dataset.kbk;kb[k]=k==='src'?el.value:+el.value;save();render()}
 if(el.dataset.pl!=null&&false){}
 if(el.hasAttribute&&el.hasAttribute('data-upfile')){const U=S.up;U.files=[...el.files];U.file=null;U.thumb='';U.touched={};autoAnalyze()}
 if(el.dataset.up&&['radio','checkbox','SELECT'].some(x=>el.type===x||el.tagName===x))upInput(el)});
document.addEventListener('input',e=>{const el=e.target,a=el.closest('[data-act]');if(a&&(a.dataset.act==='trq'||a.type==='range'))ACT[a.dataset.act](a,e);if(el.dataset.up&&!['radio','checkbox','SELECT'].some(x=>el.type===x||el.tagName===x))upInput(el)});
function upInput(el){const U=S.up,k=el.dataset.up,i=+el.dataset.i,val=el.type==='checkbox'?el.checked:el.value;
 if(k==='src'){U.src=val;U.files=[];U.file=null;U.an={run:false,done:false,items:[]};refreshUp();return}if(['t0','sub','type','proc','tech','tags','desc','lvl'].includes(k))U.touched[k]=1;if(k==='sttitle'){U.steps[i].title=val;return}if(k==='sealMode'){U.sealMode=val;return}if(/^t[012]$/.test(k)){U.title[+k[1]]=val;return}
 if(k==='dstitle')U.dsteps[i].title=val;else if(k==='dstext')U.dsteps[i].text=val;else if(k==='cuta'||k==='cutb'){const n=parseTime(val);if(!isNaN(n))U.cuts[i][k==='cuta'?0:1]=n}else if(k==='durtxt'){const n=parseTime(val);if(!isNaN(n))U.dur=n}else if(k==='lvl')U.lvl=+val;else U[k]=val;
 if(k==='seal'||k==='vis'){refreshUp()}}
document.addEventListener('submit',async e=>{const f=e.target.closest('form[data-form]');if(!f)return;e.preventDefault();const d=Object.fromEntries(new FormData(f).entries()),k=f.dataset.form;
 if(k==='login'&&SRV.on&&$('#lgs2')&&$('#lgs2').hidden){const em=String(d.email||'').trim();if(!em){$('#lerr').textContent=t('typeEmail');return $('#lgem').focus()}$('#lgwho').textContent=em;$('#lgs1').hidden=true;$('#lgs2').hidden=false;$('#lgbtn').textContent=t('login');$('#lerr').textContent='';$('#lgmagic').hidden=!SRV.magic;setTimeout(()=>$('#lgpw').focus(),30);return}
 try{if(k==='login')await doLogin(d.email,d.password);
 else if(k==='signup'){const email=d.email.trim().toLowerCase();if(DB.users.some(u=>u.email===email))return toast(t('emailTaken'));const salt=Auth.newSalt();const u={id:uid('u'),name:d.name.trim(),email,role:['resident','intern','other'].includes(d.role)?d.role:'other',salt,hash:await Auth.hashPw(d.password,salt),active:true,created:new Date().toISOString()};DB.users.push(u);save();await doLogin(email,d.password)}
 else if(k==='search'){S.q=d.q.trim();if(S.q)go('search/'+encodeURIComponent(S.q));else go('')}
 else if(k==='aisearch'){S.aiq=d.q;refreshPanel()}else if(k==='ask'){S.askq=d.q;refreshPanel()}
 else if(k==='comment'){DB.comments.push({id:uid('c'),vid:S.cur.id,user:auth.user.id,name:auth.user.name,t:Math.floor(S.pl?S.pl.t:0),text:d.text.trim(),ts:new Date().toISOString(),likes:0,replies:[]});save();refreshPanel();S.markers&&S.markers()}
 else if(k==='newpl'){DB.playlists.push({id:uid('p'),name:d.name.trim(),owner:auth.user.id,items:[]});save();render()}
 else if(k==='grag'){S.grq=d.q;$('#grres').innerHTML=graphRagView(d.q).s}}catch(er){console.error(er);toast(String(er.message||er))}});
async function magicSend(){const em=$('#lgem').value.trim(),b=$('#lgmagic'),e=$('#lerr');b.disabled=true;try{const r=await srvApi('/api/auth/magic',{body:{email:em,next:'gallery'}});e.style.color='var(--ok,#1c766b)';e.textContent=r.message}catch(x){e.style.color='';e.textContent=x.message}finally{b.disabled=false}}
async function magicGo(){const tok=new URLSearchParams(location.search).get('magic'),e=$('#lerr');try{const r=await srvApi('/api/auth/magic/confirm',{body:{token:tok}});history.replaceState(null,'',location.pathname);location.href=r.next||'/static/learn.html'}catch(x){e.textContent=x.message}}
function lgBack(){$('#lgs1').hidden=false;$('#lgs2').hidden=true;$('#lgbtn').textContent=t('continueEmail');$('#lgmagic').hidden=true;$('#lerr').textContent='';$('#lgpw').value='';$('#lgem').focus()}
async function ssoFill(){const box=$('#sso');if(!box)return;const show=m=>{const x=$('#lerr');if(x)x.textContent=m};const e=new URLSearchParams(location.search).get('login_error');if(e)show(e);
 if(!window.QXFB)await new Promise(ok=>{const s=document.createElement('script');s.src='/static/fb-login.js';s.onload=s.onerror=ok;document.head.appendChild(s)});
 if(window.QXFB)await QXFB.mount(box,'gallery',t('continueWith'),show,j=>{SRV.magic=!!j.magic;const o=$('#lgor');if(o)o.hidden=!(j.providers||[]).length})}
async function srvLogin(email,pw){const err=$('#lerr');try{const r=await srvApi('/api/auth/login',{body:{email:String(email).trim(),password:pw}});SRV.csrf=r.csrf;if(r.must_change||(r.user&&r.user.must_change)){location.href='/';return}SRV.logged=true;await srvLoad();allVideos();go('');render()}catch(e){const m=e.status===401?t('badLogin'):(e.message||t('badLogin'));if(err)err.textContent=m;toast(m)}}
async function doLogin(email,pw){if(SRV.on)return srvLogin(email,pw);const u=DB.users.find(x=>x.email===String(email).trim().toLowerCase());const err=$('#lerr');
 if(!u||!u.active||await Auth.hashPw(pw,u.salt)!==u.hash){if(err)err.textContent=t('badLogin');return toast(t('badLogin'))}
 await Auth.issue(u);auth.user=u;go('');render()}
/* ---------- roteador ---------- */
function teardown(){socTeardown();if(S.pl){S.pl.destroy();S.pl=null}if(S.gr){S.gr.destroy();S.gr=null}clearInterval(S.simT);window.removeEventListener('resize',onResize);try{speechSynthesis&&speechSynthesis.cancel()}catch(e){}}
async function render(){teardown();const R=parseRoute();if(isMobile()&&S.lastHash!==location.hash){S.side=false;S.sopen=false}S.lastHash=location.hash;
 if(!auth.user){app.innerHTML=loginView().s;stReset();if(SRV.on)ssoFill();return}
 if(SRV.on&&SRV.logged&&!SOC.poll)socStart();
 if(R.qs.get('tag')&&R.r==='home'){S.F.tag=R.qs.get('tag')}
 let body,after=null;S.cur=null;
 try{switch(R.r){
  case 'search':S.q=R.arg;body=searchPage(R.arg);break;
  case 'watch':{const v=getV(R.arg);S.cur=v;body=watchPage(R.arg,0);const st=+R.qs.get('t')||0;after=v&&can.view(v)?()=>mountWatch(v,st):null;break}
  case 'graph':body=graphPage(R.arg);after=mountGraph;break;
  case 'upload':body=uploadPage();after=refreshUp;break;
  case 'playlists':body=playlistsPage();break;case 'playlist':body=playlistPage(R.arg);break;
  case 'favorites':body=html`<h2>${t('favorites')}</h2>${gridOf(visible().filter(v=>DB.fav[v.id]))}`;break;
  case 'history':body=html`<h2>${t('history')}</h2>${gridOf(DB.hist.map(h=>getV(h.id)).filter(v=>v&&can.view(v)))}`;break;
  case 'following':{const ids=Object.keys(DB.follows).filter(k=>DB.follows[k]);body=html`<h2>${t('following')}</h2><div class="row" style="margin-bottom:12px">${AUTHORS.map(a=>html`<a class="btn ${DB.follows[a.id]?'pri':''}" href="#/author/${a.id}">${avU(a.id,a.name,26)}${a.name}</a>`)}</div>${ids.length?gridOf(visible().filter(v=>ids.includes(v.author))):html`<div class="pn">${t('noFollowing')}</div>`}`;break}
  case 'author':body=authorPage(R.arg);break;
  case 'sim':{body=simPage(R.arg);const s=SCEN.find(x=>x.id===R.arg);after=s?()=>simStart(s):null;break}
  case 'protocol':body=protocolPage();break;
  case 'map':body=mapPage(R.arg);after=R.arg?()=>mapMount(R.arg):null;break;
  case 'community':case 'people':case 'materials':case 'events':case 'dashboard':case 'game':body=socialPage(R);after=()=>socialMount(R);break;
  case 'admin':body=adminPage(R.arg||'settings');break;
  default:body=homePage();after=()=>{const pt=$('#ptr');let y0=null;window.ontouchstart=e=>{y0=window.scrollY===0?e.touches[0].clientY:null};window.ontouchend=e=>{if(y0!=null&&e.changedTouches[0].clientY-y0>90)ACT.refresh();y0=null}}}}
 catch(e){console.error(e);body=html`<div class="pn" style="color:var(--danger)">${String(e.message||e)}</div>`}
 if(R.r!=='watch'){S.pl=null}
 app.innerHTML=topbar().s+'<div class="shell">'+sidebar().s+'<main class="main" id="main">'+body.s+'</main></div>'+(isMobile()&&S.side?'<div class="scrim" data-act="side"></div>':'')+bnav().s;
 stPaint();if(after)await after();if(R.r==='watch'&&!S.cur)S.cur=getV(R.arg)}
document.addEventListener('keydown',e=>{const tg=e.target,typing=tg&&(['INPUT','TEXTAREA','SELECT'].includes(tg.tagName)||tg.isContentEditable);if(typing||(tg&&tg.closest&&tg.closest('#float,#mm,.modal'))||e.ctrlKey||e.metaKey||e.altKey||!auth.user)return;const P=S.pl,k=e.key,R=[.5,.75,1,1.25,1.5,2];
 if(k==='/'){e.preventDefault();const i=$('.search input');i&&i.focus();return}if(k==='?'){ACT.shortcuts();return}if(k==='g'||k==='G'){go('graph/'+(S.cur?S.cur.id:''));return}if(!P)return;
 if(k===' '||k==='k'||k==='K'){e.preventDefault();if(!$('#gate'))P.toggle()}else if(k==='j'||k==='J')P.seek(P.t-10);else if(k==='l'||k==='L')P.seek(P.t+10);else if(k==='ArrowLeft')P.seek(P.t-5);else if(k==='ArrowRight')P.seek(P.t+5);
 else if(k==='f'||k==='F')ACT.fs();else if(k==='c'||k==='C')ACT.tsub();else if(k==='o'||k==='O')ACT.tov();else if(k==='i'||k==='I')ACT.tint();else if(k==='t'||k==='T')ACT.ttheater();
 else if(k==='<'||k==='>'||k===','||k==='.'){const i=Math.max(0,Math.min(R.length-1,R.indexOf(P.rate)+(k==='<'||k===','?-1:1)));P.setRate(R[i]);const s=$('#rate');if(s)s.value=String(R[i]);toast(R[i]+'×')}});
window.addEventListener('hashchange',()=>{const R=parseRoute();if(R.r==='home'&&R.qs.get('tag')==null&&S.F.tag&&location.hash==='#/')S.F.tag='';render()});
/* ---------- inicialização ---------- */
async function boot(){
 const pr=store.get('m3d.prefs',{});LANG=pr.lang||(navigator.language||'pt').slice(0,2);if(!LANGS.includes(LANG))LANG='pt';document.documentElement.lang=LANG==='pt'?'pt-BR':LANG;
 document.documentElement.dataset.theme=pr.theme||(matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');
 const lk=document.createElement('link');lk.rel='icon';lk.type='image/svg+xml';lk.href=FAV;document.head.appendChild(lk);
 await srvDetect();await initDB();allVideos();S.side=!isMobile();if(typeof matchMedia==='function'){const mq=matchMedia('(max-width: 820px)');mq.addEventListener&&mq.addEventListener('change',()=>{S.side=!isMobile();render()})}
 const sess=SRV.on?null:await Auth.load();if(sess){const u=DB.users.find(x=>x.id===sess.sub&&x.active);if(u)auth.user=u}
 render();if(SRV.on)setInterval(()=>{if(!(typeof document!=='undefined'&&document.hidden))srvPull()},20000)}
boot();
window.__m3d={NB,NBA,MM,P3,stepArt,Graph3D,SOC,SOCACT,soc,socialMount,socPoll,startRoom,socTeardown,SRV,srvLoad,srvSave,srvPull,srvDiff,srvLogin,newUp,parseTranscript,upBody,autoAnalyze,detectSeal,verifyAssociation,S,ACT,render,get DB(){return DB},auth,doLogin,go,allVideos,visible,parseRoute,flowSummary,tabContent};
