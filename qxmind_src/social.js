/* ===== Comunidade: rede social, materiais, eventos com videochamada, painel de estudo e notificações (modo servidor) ===== */
const ST={community:['Comunidade','Community','Comunidad'],people:['Pessoas','People','Personas'],materials:['Materiais','Materials','Materiales'],events:['Eventos','Events','Eventos'],dashboard:['Meu painel','My dashboard','Mi panel'],
 all:['Tudo','All','Todo'],k_question:['Dúvidas','Questions','Dudas'],k_request:['Solicitações','Requests','Solicitudes'],k_material:['Materiais','Materials','Materiales'],k_share:['Compartilhamentos','Shares','Compartidos'],k_announcement:['Avisos','Announcements','Avisos'],
 kind:['Tipo','Type','Tipo'],title:['Título','Title','Título'],text:['Texto','Text','Texto'],tags:['Tags (separadas por vírgula)','Tags (comma separated)','Etiquetas (separadas por coma)'],publish:['Publicar','Publish','Publicar'],
 vis_platform:['Toda a plataforma','Whole platform','Toda la plataforma'],vis_connections:['Só minhas conexões','Only my connections','Solo mis conexiones'],vis_private:['Só eu','Only me','Solo yo'],vis_invite:['Somente convidados','Invited only','Solo invitados'],
 search:['Buscar','Search','Buscar'],reply:['Responder','Reply','Responder'],comments:['respostas','replies','respuestas'],like:['Curtir','Like','Me gusta'],accept:['Aceitar como resposta','Accept as answer','Aceptar como respuesta'],
 accepted:['Resposta aceita','Accepted answer','Respuesta aceptada'],report:['Denunciar','Report','Denunciar'],reportWhy:['Motivo da denúncia','Reason for the report','Motivo de la denuncia'],del:['Excluir','Delete','Eliminar'],aiDraft:['Rascunho com IA','Draft with AI','Borrador con IA'],
 st_open:['aberta','open','abierta'],st_answered:['respondida','answered','respondida'],st_closed:['encerrada','closed','cerrada'],st_fulfilled:['atendida','fulfilled','atendida'],
 connect:['Conectar','Connect','Conectar'],pending:['Pedido enviado','Request sent','Solicitud enviada'],connected:['Conectado','Connected','Conectado'],accept2:['Aceitar','Accept','Aceptar'],decline:['Recusar','Decline','Rechazar'],remove:['Remover','Remove','Quitar'],block:['Bloquear','Block','Bloquear'],
 searchPeople:['Nome, especialidade, instituição…','Name, specialty, institution…','Nombre, especialidad, institución…'],headline:['Cargo / título','Headline','Cargo / título'],specialty:['Especialidade','Specialty','Especialidad'],institution:['Instituição','Institution','Institución'],city:['Cidade','City','Ciudad'],bio:['Sobre','About','Acerca de'],
 save:['Salvar','Save','Guardar'],saved:['Salvo','Saved','Guardado'],profile:['Meu perfil','My profile','Mi perfil'],profVis:['Quem vê meu perfil','Who sees my profile','Quién ve mi perfil'],notifPrefs:['Avisos por e-mail','E-mail alerts','Avisos por correo'],
 download:['Baixar','Download','Descargar'],request:['Pedir material','Request material','Pedir material'],file:['Arquivo','File','Archivo'],link:['Endereço (link)','Link address','Enlace'],desc:['Descrição','Description','Descripción'],mine:['Meus','Mine','Míos'],savedOnly:['Salvos','Saved','Guardados'],
 upload:['Enviar material','Share material','Compartir material'],uploading:['Enviando…','Uploading…','Subiendo…'],noItems:['Nada por aqui ainda.','Nothing here yet.','Aún no hay nada.'],message:['Mensagem','Message','Mensaje'],send:['Enviar','Send','Enviar'],
 upcoming:['Próximos','Upcoming','Próximos'],myEvents:['Meus eventos','My events','Mis eventos'],past:['Anteriores','Past','Anteriores'],newEvent:['Novo evento','New event','Nuevo evento'],start:['Início','Start','Inicio'],duration:['Duração (min)','Duration (min)','Duración (min)'],
 capacity:['Vagas (0 = sem limite)','Seats (0 = unlimited)','Cupos (0 = sin límite)'],approval:['Exigir aprovação para participar','Require approval to join','Exigir aprobación para participar'],ev_treinamento:['Treinamento','Training','Entrenamiento'],ev_webinar:['Webinar','Webinar','Webinar'],
 ev_conferencia:['Conferência técnica','Technical conference','Conferencia técnica'],ev_cirurgia_ao_vivo:['Cirurgia ao vivo','Live surgery','Cirugía en vivo'],ev_discussao:['Discussão de caso','Case discussion','Discusión de caso'],
 consent:['Confirmo o consentimento do paciente e que a transmissão segue as normas da instituição','I confirm patient consent and that the broadcast follows institutional rules','Confirmo el consentimiento del paciente y que la transmisión sigue las normas de la institución'],
 register:['Participar','Join','Participar'],requestJoin:['Pedir para participar','Request to join','Pedir participar'],cancelReg:['Cancelar inscrição','Cancel registration','Cancelar inscripción'],enterRoom:['Entrar na sala','Enter room','Entrar a la sala'],
 es_requested:['Aguardando aprovação','Awaiting approval','Esperando aprobación'],es_approved:['Inscrito','Registered','Inscrito'],es_waitlist:['Lista de espera','Waitlist','Lista de espera'],es_declined:['Não aprovado','Not approved','No aprobado'],es_host:['Organizador','Host','Organizador'],
 live:['AO VIVO','LIVE','EN VIVO'],ended:['Encerrado','Ended','Finalizado'],cancelled:['Cancelado','Cancelled','Cancelado'],host:['Organizador','Host','Organizador'],participants:['Participantes','Participants','Participantes'],approve:['Aprovar','Approve','Aprobar'],
 speaker:['Palestrante','Speaker','Ponente'],invite:['Convidar','Invite','Invitar'],cancelEvent:['Cancelar evento','Cancel event','Cancelar evento'],attendance:['Frequência','Attendance','Asistencia'],minutes:['min','min','min'],
 room:['Sala','Room','Sala'],leave:['Sair da sala','Leave room','Salir de la sala'],mic:['Microfone','Microphone','Micrófono'],cam:['Câmera','Camera','Cámara'],chat:['Chat','Chat','Chat'],question:['Pergunta','Question','Pregunta'],
 fallbackJitsi:['A sala principal falhou: usando a sala de reserva (Jitsi).','Main room failed: using the backup room (Jitsi).','La sala principal falló: usando la sala de reserva (Jitsi).'],privacyAck:['Aviso de privacidade: não grave nem divulgue a transmissão e não exiba dados que identifiquem pacientes. Confirma?','Privacy notice: do not record or share the broadcast and do not show patient-identifying data. Confirm?','Aviso de privacidad: no grabe ni difunda la transmisión ni muestre datos que identifiquen pacientes. ¿Confirma?'],
 notes:['Anotações','Notes','Notas'],cards:['Cards de estudo','Study cards','Tarjetas de estudio'],savedMats:['Materiais salvos','Saved materials','Materiales guardados'],videos:['Vídeos','Videos','Vídeos'],requests:['Solicitações de material','Material requests','Solicitudes de material'],
 myQuestions:['Minhas dúvidas','My questions','Mis dudas'],network:['Rede','Network','Red'],notifs:['Notificações','Notifications','Notificaciones'],overview:['Visão geral','Overview','Resumen'],
 newNote:['Nova anotação','New note','Nueva nota'],pin:['Fixar','Pin','Fijar'],videoId:['Vídeo (ID)','Video (ID)','Vídeo (ID)'],atSec:['Instante (s)','Time (s)','Instante (s)'],summarize:['Resumir com IA','Summarize with AI','Resumir con IA'],makeCards:['Gerar cards com IA','Make cards with AI','Generar tarjetas con IA'],
 decks:['Baralhos','Decks','Barajas'],newDeck:['Novo baralho','New deck','Nueva baraja'],study:['Estudar agora','Study now','Estudiar ahora'],front:['Frente','Front','Anverso'],back:['Verso','Back','Reverso'],showAnswer:['Mostrar resposta','Show answer','Mostrar respuesta'],
 g_again:['Errei','Again','Fallé'],g_hard:['Difícil','Hard','Difícil'],g_good:['Acertei','Good','Acerté'],g_easy:['Fácil','Easy','Fácil'],due:['para revisar','due','por repasar'],noDue:['Nenhum card para revisar agora. 🎉','No cards to review now. 🎉','Ninguna tarjeta por repasar. 🎉'],
 incoming:['Recebidos','Received','Recibidos'],outgoing:['Enviados','Sent','Enviados'],fulfill:['Atender com material','Fulfil with material','Atender con material'],markAll:['Marcar tudo como lido','Mark all as read','Marcar todo como leído'],
 history:['Histórico','History','Historial'],favs:['Favoritos','Favorites','Favoritos'],aiNote:['Conteúdo gerado por IA: confira nas fontes.','AI-generated content: check the sources.','Contenido generado por IA: verifique las fuentes.'],
 serverOnly:['A comunidade fica disponível quando a plataforma está instalada no servidor (login único, banco compartilhado e videochamada).','The community is available when the platform runs on the server (single sign-on, shared database and video calls).','La comunidad está disponible cuando la plataforma se instala en el servidor (acceso único, base compartida y videollamada).'],
 done:['Pronto','Done','Listo'],failed:['Não foi possível concluir','Could not complete','No se pudo completar'],people2:['pessoas','people','personas'],members:['participantes','participants','participantes'],seatsLeft:['vagas','seats','cupos'],
 ack:['Entendi e aceito','I understand and accept','Entiendo y acepto'],closeBtn:['Fechar','Close','Cerrar'],attach:['Anexar um material meu','Attach one of my materials','Adjuntar un material mío'],none:['— nenhum —','— none —','— ninguno —']};
const sc=k=>{const e=ST[k];return e?(e[LI[LANG]]||e[0]):k};
const SOC={av:{},me:null,unread:0,seen:null,poll:null,room:null,booted:false};
const soc=(p,o)=>srvApi('/api/social'+p,o);
const LOC=()=>LANG==='pt'?'pt-BR':LANG==='es'?'es':'en';
const fdt=ts=>new Date(ts*1000).toLocaleString(LOC(),{dateStyle:'short',timeStyle:'short'});
const fday=iso=>{try{return new Date(iso).toLocaleDateString(LOC())}catch(e){return ''}};
const val=id=>{const e=document.getElementById(id);return e&&e.value!=null?String(e.value).trim():''};
const chk=id=>{const e=document.getElementById(id);return !!(e&&e.checked)};
const nlink=l=>{const h=String(l||'').split('#')[1];return h?'#'+h:'#/dashboard/notifications'};
const kb=n=>n>=1048576?(n/1048576).toFixed(1)+' MB':Math.max(1,Math.round(n/1024))+' KB';
const socErr=e=>toast(String(e&&e.message||e||sc('failed')));
const kindTag=k=>html`<span class="tag" style="${cs({question:'#3bb4e5',request:'#f59e0b',material:'#22c55e',share:'#b388ff',announcement:'#e11d48'}[k]||'#64748b')}">${sc('k_'+k)}</span>`;
const stTag=s=>html`<span class="chip">${sc('st_'+s)}</span>`;
const person=(u)=>html`<a href="#/people/${u.id}"><b>${u.name}</b></a>`;
const avP=(u,s=40)=>html`<a class="avl" href="#/people/${u.id}" aria-label="${u.name}">${avatar(u.id,u.name,s)}</a>`;
const visSel=(id,opts)=>html`<select class="sel" id="${id}">${opts.map(o=>html`<option value="${o}">${sc('vis_'+o)}</option>`)}</select>`;
const empty=()=>html`<div class="pn mut">${sc('noItems')}</div>`;
const tabs=(base,items,cur)=>html`<div class="row soc-tabs" style="flex-wrap:wrap;margin:8px 0">${items.map(([k,l])=>html`<a class="chip ${cur===k?'on':''}" href="#/${base}${k?'/'+k:''}">${l}</a>`)}</div>`;

/* ---------- comunidade ---------- */
/* ---------- pessoas ---------- */
const relBtn=u=>({none:html`<button class="btn sm pri" data-act="socConnect" data-id="${u.id}">${sc('connect')}</button>`,pending_out:html`<span class="chip">${sc('pending')}</span>`,pending_in:html`<button class="btn sm pri" data-act="socConnect" data-id="${u.id}">${sc('accept2')}</button>`,connected:html`<span class="tag seal-ok">${sc('connected')}</span>`,self:''}[u.relation]||'');
async function pgPeople(R){
 if(R.arg)return pgPerson(+R.arg);
 const q=R.qs.get('q')||'',{people}=await soc('/people?'+new URLSearchParams({q}));
 return html`<h2>${ic('users',22)} ${sc('people')}</h2><div class="row"><input class="inp" id="pq" placeholder="${sc('searchPeople')}" value="${q}" style="flex:1"><button class="btn" data-act="socFindPeople">${ic('search',14)} ${sc('search')}</button></div>
 <div class="grid">${people.map(u=>html`<div class="pn"><div class="row">${avP(u,56)}<div style="flex:1"><a href="#/people/${u.id}"><b>${u.name}</b></a><div class="mut sm">${[u.headline,u.specialty,u.institution].filter(Boolean).join(' · ')}</div></div>${relBtn(u)}</div></div>`)}</div>${people.length?'':empty()}`}
async function pgPerson(id){
 const r=await soc('/people/'+id),p=r.profile,mine=p.relation==='self';
 return html`<p><a href="#/people">‹ ${sc('people')}</a></p><div class="pn"><div class="row">${avatar(p.id,p.name,112)}<div style="flex:1"><h2 style="margin:0">${p.name}</h2><div class="mut">${[p.headline,p.specialty,p.institution,p.city].filter(Boolean).join(' · ')}</div></div>${mine?html`<button class="btn" data-act="avEdit">${ic('user',14)}${sc('myAvatar')}</button>`:relBtn(p)}</div>
 ${p.bio?html`<p style="white-space:pre-wrap">${p.bio}</p>`:''}${(p.interests||[]).length?html`<div class="row" style="gap:6px;flex-wrap:wrap">${p.interests.map(x=>html`<span class="chip">#${x}</span>`)}</div>`:''}
 ${mine||p.restricted?'':html`<div class="row" style="margin-top:10px;flex-wrap:wrap"><span class="mut sm">${r.connections} ${sc('connected')} · ${r.mutual} ${sc('network')}</span><div class="sp"></div><button class="btn sm" data-act="socReqMat" data-id="${p.id}">${ic('book',14)} ${sc('request')}</button>${p.relation==='connected'?html`<button class="btn sm danger" data-act="socUnconnect" data-id="${p.id}">${sc('remove')}</button>`:''}<button class="btn sm danger" data-act="socBlock" data-id="${p.id}">${sc('block')}</button></div>`}</div><div id="pmed"></div>
 ${mine?html`<h3>${sc('profile')}</h3><div class="pn"><input class="inp" id="pf-head" placeholder="${sc('headline')}" value="${p.headline}"><div class="row"><input class="inp" id="pf-spec" placeholder="${sc('specialty')}" value="${p.specialty}"><input class="inp" id="pf-inst" placeholder="${sc('institution')}" value="${p.institution}"></div>
  <input class="inp" id="pf-city" placeholder="${sc('city')}" value="${p.city}"><textarea class="ta" id="pf-bio" rows="3" placeholder="${sc('bio')}">${p.bio}</textarea><input class="inp" id="pf-int" placeholder="${sc('tags')}" value="${(p.interests||[]).join(', ')}">
  <label class="f">${sc('profVis')}</label><select class="sel" id="pf-vis">${['platform','connections','private'].map(v=>html`<option value="${v}" ${p.visibility===v?'selected':''}>${sc('vis_'+v)}</option>`)}</select>
  <div class="row" style="margin-top:8px"><div class="sp"></div><button class="btn pri" data-act="socSaveProfile">${sc('save')}</button></div></div>`:''}
 ${(r.posts||[]).length?html`<h3>${sc('community')}</h3>${r.posts.map(x=>html`<div class="pn"><a href="#/community/${x.id}">${x.title}</a> <span class="mut sm">· ${fday(x.created)}</span></div>`)}`:''}`}

/* ---------- materiais ---------- */
/* ---------- eventos e sala de vídeo ---------- */
const evBadge=e=>e.status==='live'?html`<span class="tag" style="${cs('#e11d48')}">● ${sc('live')}</span>`:e.status==='cancelled'?html`<span class="chip">${sc('cancelled')}</span>`:e.status==='ended'?html`<span class="chip">${sc('ended')}</span>`:'';
const myBadge=e=>e.my?html`<span class="chip">${sc('es_'+e.my.status)}</span>`:'';
const evActions=e=>{const m=e.my&&e.my.status;return html`${e.joinable.ok?html`<a class="btn pri sm" href="#/events/${e.id}/room">${ic('vid',14)} ${sc('enterRoom')}</a>`:''}${!m&&e.status!=='cancelled'&&e.status!=='ended'?html`<button class="btn sm pri" data-act="socEvReg" data-id="${e.id}">${e.approval?sc('requestJoin'):sc('register')}</button>`:''}${m&&m!=='host'&&['approved','requested','waitlist'].includes(m)?html`<button class="btn sm" data-act="socEvUnreg" data-id="${e.id}">${sc('cancelReg')}</button>`:''}`};
async function pgEvent(id){
 const r=await soc('/events/'+id),e=r.event,ppl=(await soc('/people')).people;
 return html`<p><a href="#/events">‹ ${sc('events')}</a></p><div class="pn"><div class="row" style="flex-wrap:wrap;gap:6px"><span class="tag" style="${cs('#7c6cf0')}">${sc('ev_'+e.kind)}</span>${evBadge(e)}${myBadge(e)}</div><div class="evh">${evArt(e,132)}<h2 style="margin:6px 0">${e.title}</h2></div>
 <div class="mut">${fdt(e.starts)} → ${fdt(e.ends)} · ${sc('host')}: ${person(e.host)} · ${e.counts.approved} ${sc('members')}${e.capacity?' / '+e.capacity:''}</div><div style="white-space:pre-wrap;margin:8px 0">${e.description}</div>
 ${e.kind==='cirurgia_ao_vivo'?html`<div class="pn sm" style="background:var(--chip)">🔒 ${sc('privacyAck')}</div>`:''}
 <div class="row" style="gap:6px;flex-wrap:wrap">${e.tags.map(x=>html`<span class="chip">#${x}</span>`)}<div class="sp"></div>${evActions(e)}${!e.joinable.ok&&e.joinable.reason&&e.my&&e.my.status==='approved'?html`<span class="mut sm">${e.joinable.reason}</span>`:''}</div></div>
 ${e.recording_url?html`<p><a class="btn" href="${e.recording_url}" target="_blank" rel="noopener noreferrer">${ic('play',14)} ▶</a></p>`:''}
 ${e.can_manage?evArtTools(e):''}${e.can_manage?html`<h3>${sc('participants')}</h3><div class="pn">${(r.members||[]).map(m=>html`<div class="row" style="padding:4px 0;border-bottom:1px solid var(--bd)"><b style="flex:1">${m.name}</b><span class="chip">${m.role==='attendee'?sc('es_'+m.status):sc(m.role==='host'?'host':'speaker')}</span><span class="mut sm">${m.minutes} ${sc('minutes')}</span>
  ${m.role!=='host'?html`${m.status!=='approved'?html`<button class="btn sm pri" data-act="socEvMember" data-id="${e.id}" data-u="${m.user}" data-a="approve">${sc('approve')}</button>`:html`<button class="btn sm" data-act="socEvMember" data-id="${e.id}" data-u="${m.user}" data-a="speaker">${sc('speaker')}</button>`}<button class="btn sm danger" data-act="socEvMember" data-id="${e.id}" data-u="${m.user}" data-a="${m.status==='requested'?'decline':'remove'}">${m.status==='requested'?sc('decline'):sc('remove')}</button>`:''}</div>`)}
  <div class="row" style="margin-top:8px"><select class="sel" id="ev-inv">${ppl.map(u=>html`<option value="${u.id}">${u.name}</option>`)}</select><button class="btn" data-act="socEvInvite" data-id="${e.id}">${sc('invite')}</button><div class="sp"></div>
  ${e.status!=='cancelled'?html`<button class="btn danger" data-act="socEvCancel" data-id="${e.id}">${sc('cancelEvent')}</button>`:''}</div></div>`:''}`}
async function pgRoom(id){
 const e=(await soc('/events/'+id)).event;
 return html`<p><a href="#/events/${id}">‹ ${e.title}</a></p><div class="pn" style="padding:8px"><div class="row"><b style="flex:1">${ic('vid',16)} ${sc('room')}: ${e.title}</b><span id="roomst" class="chip">…</span><button class="btn sm" data-act="socMic">${ic('mic',14)} ${sc('mic')}</button><button class="btn sm" data-act="socCam">${ic('vid',14)} ${sc('cam')}</button><button class="btn sm danger" data-act="socLeave">${sc('leave')}</button></div>
 <div id="remote" style="display:flex;flex-wrap:wrap;gap:6px;min-height:260px;background:#000;border-radius:12px;margin-top:8px"></div><div id="local" style="width:180px;height:110px;background:#111;border-radius:10px;margin-top:6px"></div></div>
 <div class="pn"><h3 style="margin:0 0 6px">${sc('chat')}</h3><div id="evchat" style="max-height:220px;overflow:auto"></div><div class="row" style="margin-top:6px"><input class="inp" id="ev-msg" style="flex:1" placeholder="${sc('message')}"><button class="btn" data-act="socEvMsg" data-id="${id}" data-k="chat">${sc('send')}</button><button class="btn" data-act="socEvMsg" data-id="${id}" data-k="question">${sc('question')}</button></div></div>`}
const loadScript=src=>new Promise((res,rej)=>{if(document.querySelector&&document.querySelector('script[src="'+src+'"]'))return res();const s=document.createElement('script');s.src=src;s.onload=res;s.onerror=()=>rej(new Error('sdk'));document.head.appendChild(s)});
async function startRoom(id,info){
 const st=document.getElementById('roomst');SOC.room={id,info,timers:[],tracks:[],after:0};
 if(info.provider==='demo'){const R=document.getElementById('remote');if(R)R.innerHTML=info.tiles.map(n=>'<div style="width:240px;height:150px;background:#1e2a5a;color:#fff;border-radius:10px;display:flex;align-items:center;justify-content:center;font-weight:700">'+esc(n)+'</div>').join('');if(st)st.textContent='demonstração'}
 else if(info.provider==='agora'){
  try{await loadScript(info.sdk);const cl=AgoraRTC.createClient({mode:'live',codec:'vp8'});SOC.room.client=cl;await cl.setClientRole(info.role==='publisher'?'host':'audience');
   cl.on('user-published',async(u,mt)=>{await cl.subscribe(u,mt);if(mt==='video'){const d=document.createElement('div');d.id='rv'+u.uid;d.style.cssText='width:320px;height:200px';const R=document.getElementById('remote');R&&R.append(d);u.videoTrack.play(d)}if(mt==='audio')u.audioTrack.play()});
   cl.on('user-unpublished',u=>{const d=document.getElementById('rv'+u.uid);d&&d.remove()});await cl.join(info.appId,info.channel,info.token,info.uid);
   if(info.role==='publisher'){const [mic,cam]=await AgoraRTC.createMicrophoneAndCameraTracks();cam.play('local');await cl.publish([mic,cam]);SOC.room.tracks=[mic,cam]}
   if(st)st.textContent='Agora'}
  catch(e){console.warn('agora',e);try{SOC.room.client&&await SOC.room.client.leave()}catch(x){}toast(sc('fallbackJitsi'));const j=await soc('/events/'+id+'/join',{body:{provider:'jitsi',ack:true}});return startRoom(id,j)}}
 else{await loadScript(info.sdk);SOC.room.api=new JitsiMeetExternalAPI(info.domain,{roomName:info.room,parentNode:document.getElementById('remote'),width:'100%',height:520,userInfo:{displayName:info.displayName},configOverwrite:{prejoinPageEnabled:false}});if(st)st.textContent='Jitsi'}
 SOC.room.timers.push(setInterval(()=>soc('/events/'+id+'/presence',{body:{}}).catch(()=>{}),30000));SOC.room.timers.push(setInterval(()=>chatPoll(id),4000));chatPoll(id)}
async function chatPoll(id){try{const r=await soc('/events/'+id+'/messages?after='+(SOC.room?SOC.room.after:0)),b=document.getElementById('evchat');if(!r.messages.length||!b||!SOC.room)return;SOC.room.after=r.messages[r.messages.length-1].id;b.innerHTML+=r.messages.map(m=>'<div class="sm"><b>'+esc(m.user.name)+'</b>'+(m.kind==='question'?' <span class="chip">?</span>':'')+' '+esc(m.body)+'</div>').join('');b.scrollTop=b.scrollHeight}catch(e){}}
async function socTeardown(){const r=SOC.room;if(!r)return;SOC.room=null;(r.timers||[]).forEach(clearInterval);try{(r.tracks||[]).forEach(t=>{t.stop&&t.stop();t.close&&t.close()});r.client&&await r.client.leave();r.api&&r.api.dispose()}catch(e){}}
async function mountRoom(id){
 let info;try{info=await soc('/events/'+id+'/join',{body:{}})}catch(e){if(e.status===409&&confirm(sc('privacyAck')))info=await soc('/events/'+id+'/join',{body:{ack:true}});else{const b=document.getElementById('remote');if(b)b.innerHTML='<p style="color:#fff;padding:16px">'+esc(e.message)+'</p>';return}}
 await startRoom(id,info)}

/* ---------- painel pessoal ---------- */
async function pgDashboard(R){
 const [tab,sub]=(R.arg||'').split('/'),T=[['','overview','dash'],['notes','notebook','note'],['videos','videos','film'],['materials','savedMats','m_slides'],['questions','myQuestions','chat'],['events','myEvents','cal'],['network','network','users'],['notifications','notifs','bell']],cur={cards:'notes',requests:'notifications'}[tab]||tab||'';
 const head=html`<h2>${ic('dash',22)} ${sc('dashboard')}</h2><div class="dtabs">${T.map(([k,l,i])=>html`<a class="${cur===k?'on':''}" href="#/dashboard${k?'/'+k:''}">${px(i,34,cur===k)}<span>${sc(l)}</span>${k==='notifications'&&SOC.unread?html`<b class="cnt">${SOC.unread}</b>`:''}</a>`)}</div>`;
 const body=await ({'':dOverview,notes:dNotes,cards:dCards,materials:dMaterials,videos:dVideos,requests:dRequests,questions:dQuestions,network:dNetwork,events:dEvents,notifications:dNotifs}[tab||'']||dOverview)(sub,R);
 return html`${head}${body}`}
async function dOverview(){
 const me=await soc('/me');SOC.me=me;const {events}=await soc('/events?when=mine'),{notes}=await soc('/notes'),{cards}=await soc('/cards?due=1'),c=me.counts;
 const box=(n,l,h,i)=>html`<a class="pn" href="${h}" style="text-align:center;display:block">${ic(i,36)}<div style="font-size:26px;font-weight:800">${n}</div><div class="mut">${l}</div></a>`;
 return html`<div class="grid">${box(c.unread,sc('notifs'),'#/dashboard/notifications','bell')}${box(c.cards_due,sc('cards')+' '+sc('due'),'#/dashboard/cards','cards')}${box(notes.length,sc('notes'),'#/dashboard/notes','note')}${box(c.connection_requests+c.requests_in,sc('requests'),'#/dashboard/requests','book')}${box(DB.fav?Object.keys(DB.fav).filter(k=>DB.fav[k]).length:0,sc('favs'),'#/dashboard/videos','bm')}${box(events.length,sc('myEvents'),'#/dashboard/events','cal')}</div>
 <h3>${sc('upcoming')}</h3>${events.filter(e=>e.status!=='ended').slice(0,4).map(evCard).join?events.filter(e=>e.status!=='ended').slice(0,4).map(evCard):''}`}
async function dCards(sub){
 const {decks}=await soc('/decks'),deck=sub&&sub!=='study'?sub:'',{cards}=await soc('/cards?'+new URLSearchParams(sub==='study'?{due:'1'}:deck?{deck}:{}));
 SOC.queue=sub==='study'?cards:null;
 if(sub==='study')return html`<p><a href="#/dashboard/cards">‹ ${sc('cards')}</a></p>${cards.length?html`<div class="pn" style="text-align:center"><div class="mut sm">${cards.length} ${sc('due')}</div><h2 id="cfront" style="margin:12px 0">${cards[0].front}</h2><div id="cback" style="display:none;margin-bottom:12px;white-space:pre-wrap">${cards[0].back}</div>
  <button class="btn pri" id="cshow" data-act="socShow">${sc('showAnswer')}</button><div id="cgrades" class="row" style="display:none;justify-content:center;gap:6px">${['again','hard','good','easy'].map(g=>html`<button class="btn" data-act="socGrade" data-g="${g}" data-id="${cards[0].id}">${sc('g_'+g)}</button>`)}</div></div>`:html`<div class="pn">${sc('noDue')}</div>`}`;
 return html`${nbTabs('cards')}<div class="row" style="flex-wrap:wrap"><button class="btn pri" data-act="go" data-h="dashboard/cards/study">${ic('sim',14)} ${sc('study')}</button><input class="inp" id="dk-name" placeholder="${sc('newDeck')}" style="width:180px"><button class="btn" data-act="socDeck">${ic('plus',14)}</button></div>
 <div class="row soc-tabs" style="flex-wrap:wrap"><a class="chip ${!deck?'on':''}" href="#/dashboard/cards">${sc('all')}</a>${decks.map(d=>html`<a class="chip ${deck==d.id?'on':''}" href="#/dashboard/cards/${d.id}">${d.name} (${d.cards}${d.due?' · '+d.due+' '+sc('due'):''})</a>`)}</div>
 <details class="dt"><summary>${ic('plus',14)} ${sc('cards')}</summary><input class="inp" id="cd-front" placeholder="${sc('front')}"><textarea class="ta" id="cd-back" rows="2" placeholder="${sc('back')}"></textarea><select class="sel" id="cd-deck"><option value="">${sc('none')}</option>${decks.map(d=>html`<option value="${d.id}" ${deck==d.id?'selected':''}>${d.name}</option>`)}</select>
 <div class="row" style="margin-top:6px"><div class="sp"></div><button class="btn pri" data-act="socCard">${sc('save')}</button></div></details>
 ${cards.length?html`<div class="deckg">${cards.map(pcard)}</div>`:empty()}`}
async function dVideos(){const H=(DB.hist||[]).map(h=>getV(h.id)).filter(v=>v&&can.view(v)),F=visible().filter(v=>DB.fav[v.id]);return html`<h3>${sc('favs')}</h3>${gridOf(F)}<h3>${sc('history')}</h3>${gridOf(H)}`}
async function dRequests(){
 const a=(await soc('/requests?box=in')).requests,b=(await soc('/requests?box=out')).requests,mine=(await soc('/materials?mine=1')).materials;
 const row=(r,inbox)=>html`<div class="pn"><div class="row" style="flex-wrap:wrap"><b style="flex:1">${r.title}</b><span class="chip">${r.status}</span><span class="mut sm">${inbox?person(r.from):person(r.to)} · ${fday(r.created)}</span></div>${r.message?html`<div class="sm">${r.message}</div>`:''}${r.reply?html`<div class="sm"><i>${r.reply}</i></div>`:''}
  ${r.answer_material?html`<a class="btn sm" href="/api/social/materials/${r.answer_material}/download">${ic('up',14)} ${sc('download')}</a>`:''}
  ${inbox&&r.status==='pending'?html`<div class="row" style="margin-top:6px;gap:6px;flex-wrap:wrap"><select class="sel" id="rm-${r.id}"><option value="">${sc('none')}</option>${mine.map(m=>html`<option value="${m.id}" ${m.id===r.material_id?'selected':''}>${m.title}</option>`)}</select><button class="btn sm pri" data-act="socReqAct" data-id="${r.id}" data-a="fulfill">${sc('fulfill')}</button><button class="btn sm" data-act="socReqAct" data-id="${r.id}" data-a="decline">${sc('decline')}</button></div>`:''}</div>`;
 return html`<h3>${sc('incoming')}</h3>${a.length?a.map(r=>row(r,true)):empty()}<h3>${sc('outgoing')}</h3>${b.length?b.map(r=>row(r,false)):empty()}`}
async function dQuestions(){const {posts}=await soc('/posts?mine=1');return posts.length?html`${posts.map(postCard)}`:empty()}
async function dNetwork(){
 const c=await soc('/connections');const row=(x,btns)=>html`<div class="pn row">${avatar(x.user,x.name,44)}<a href="#/people/${x.user}" style="flex:1"><b>${x.name}</b></a>${x.message?html`<span class="mut sm">${x.message}</span>`:''}${btns}</div>`;
 return html`<h3>${sc('incoming')}</h3>${c.incoming.length?c.incoming.map(x=>row(x,html`<button class="btn sm pri" data-act="socConnAct" data-id="${x.id}" data-a="accept">${sc('accept2')}</button><button class="btn sm" data-act="socConnAct" data-id="${x.id}" data-a="decline">${sc('decline')}</button>`)):empty()}
 <h3>${sc('connected')} (${c.connected.length})</h3>${c.connected.length?c.connected.map(x=>row(x,'')):empty()}<h3>${sc('outgoing')}</h3>${c.outgoing.length?c.outgoing.map(x=>row(x,html`<span class="chip">${sc('pending')}</span>`)):empty()}
 ${c.blocked.length?html`<h3>${sc('block')}</h3>${c.blocked.map(x=>html`<div class="pn row"><b style="flex:1">${x.name}</b><button class="btn sm" data-act="socUnblock" data-id="${x.user}">${sc('remove')}</button></div>`)}`:''}`}
async function dEvents(){const {events}=await soc('/events?when=mine');return events.length?html`${events.map(evCard)}`:empty()}
/* ---------- montagem das páginas, sino de notificações e atualização periódica ---------- */
const SOCPAGES={community:pgCommunity,people:pgPeople,materials:pgMaterials,events:pgEvents,dashboard:pgDashboard};
function socialPage(R){return html`<div id="soc" data-r="${R.r}"><p class="mut">…</p></div>`}
async function socialMount(R){
 const box=document.getElementById('soc');if(!box)return;
 if(!(SRV.on&&SRV.logged)){box.innerHTML='<div class="pn">'+esc(sc('serverOnly'))+'</div>';return}
 try{if(!SOC.me)SOC.me=await soc('/me');box.innerHTML=(await SOCPAGES[R.r](R)).s;if(typeof matAuto==='function')matAuto();if(R.r==='people'&&R.arg)pmMount(+R.arg);
  if(R.r==='events'&&/\/room$/.test(R.arg))await mountRoom(+R.arg.split('/')[0])}
 catch(e){box.innerHTML='<div class="pn" style="color:var(--danger)">'+esc(e.message||sc('failed'))+'</div>'}}
const socRefresh=()=>socialMount(parseRoute());
function socBell(n){SOC.unread=n;const b=document.getElementById('bdg');if(b){b.textContent=n>99?'99+':n;b.style.display=n?'':'none'}}
async function socPoll(){
 if(!(SRV.on&&SRV.logged))return;
 try{const m=await soc('/me');SOC.me=m;const prev=SOC.seen;socBell(m.counts.unread);
  if(prev!=null&&m.counts.unread>prev){const r=await soc('/notifications?unread=1');if(r.items[0])toast('🔔 '+r.items[0].title)}SOC.seen=m.counts.unread}catch(e){}}
function socStart(){if(SOC.poll)return;stStart();SOC.poll=setInterval(socPoll,20000);socPoll()}
const socNav=()=>SRV.on&&SRV.logged?html`<h4>${sc('community')}</h4><button class="si" data-go="dashboard">${ic('dash',18)}<span>${sc('dashboard')}</span></button><button class="si" data-go="game">${px('trophy',25)}<span>${sc('game')}</span></button><button class="si" data-go="community">${ic('chat',18)}<span>${sc('community')}</span></button><button class="si" data-go="people">${ic('users',18)}<span>${sc('people')}</span></button><button class="si" data-go="materials">${px('m_slides',25)}<span>${sc('materials')}</span></button><button class="si" data-go="events">${ic('cal',18)}<span>${sc('events')}</span></button>`:'';
const socBellBtn=()=>SRV.on&&SRV.logged?html`<button class="ib" data-go="dashboard/notifications" title="${sc('notifs')}" style="position:relative">${ic('bell',20)}<span id="bdg" class="bdg" style="${SOC.unread?'':'display:none'}">${SOC.unread}</span></button>`:'';

/* ---------- ações ---------- */
const SOCACT={
 go:el=>go(el.dataset.h),
 socSearch:()=>go('community?q='+encodeURIComponent(val('sq'))),socSearchMat:()=>go('materials?q='+encodeURIComponent(val('mq'))),socFindPeople:()=>go('people?q='+encodeURIComponent(val('pq'))),socSearchNote:()=>go('dashboard/notes?q='+encodeURIComponent(val('nq'))),
 socPost:async()=>{try{const r=await soc('/posts',{body:{kind:val('sp-kind'),title:val('sp-title'),body:val('sp-body'),tags:val('sp-tags'),visibility:val('sp-vis')}});toast(sc('done'));go('community/'+r.id)}catch(e){socErr(e)}},
 socLike:async el=>{try{await soc('/posts/'+el.dataset.id+'/like',{body:{}});socRefresh()}catch(e){socErr(e)}},
 socComment:async el=>{try{await soc('/posts/'+el.dataset.id+'/comments',{body:{body:val('sc-body')}});socRefresh()}catch(e){socErr(e)}},
 socAccept:async el=>{try{await soc('/posts/'+el.dataset.id+'/accept',{body:{comment_id:+el.dataset.c}});socRefresh()}catch(e){socErr(e)}},
 socDelComment:async el=>{if(!confirm(sc('del')+'?'))return;try{await soc('/comments/'+el.dataset.c,{method:'DELETE'});socRefresh()}catch(e){socErr(e)}},
 socDelPost:async el=>{if(!confirm(sc('del')+'?'))return;try{await soc('/posts/'+el.dataset.id,{method:'DELETE'});go('community')}catch(e){socErr(e)}},
 socReport:async el=>{const w=prompt(sc('reportWhy'));if(!w)return;try{await soc('/posts/'+el.dataset.id+'/report',{body:{reason:w}});toast(sc('done'))}catch(e){socErr(e)}},
 socDraft:async el=>{try{toast('…');const r=await soc('/posts/'+el.dataset.id+'/ai-draft',{body:{}});const b=document.getElementById('sc-body');if(b)b.value=r.draft+'\n\n— '+r.disclaimer;toast(sc('aiNote'))}catch(e){socErr(e)}},
 socConnect:async el=>{try{await soc('/connections',{body:{to:+el.dataset.id}});toast(sc('done'));socRefresh()}catch(e){socErr(e)}},
 socConnAct:async el=>{try{await soc('/connections/'+el.dataset.id+'/respond',{body:{action:el.dataset.a}});socRefresh()}catch(e){socErr(e)}},
 socUnconnect:async el=>{try{const c=await soc('/connections'),x=c.connected.find(k=>k.user===+el.dataset.id);if(x)await soc('/connections/'+x.id,{method:'DELETE'});socRefresh()}catch(e){socErr(e)}},
 socBlock:async el=>{if(!confirm(sc('block')+'?'))return;try{await soc('/block',{body:{user:+el.dataset.id}});go('people')}catch(e){socErr(e)}},
 socUnblock:async el=>{try{await soc('/block',{body:{user:+el.dataset.id,block:false}});socRefresh()}catch(e){socErr(e)}},
 socSaveProfile:async()=>{try{await soc('/profile',{method:'PUT',body:{headline:val('pf-head'),specialty:val('pf-spec'),institution:val('pf-inst'),city:val('pf-city'),bio:val('pf-bio'),interests:val('pf-int'),visibility:val('pf-vis')}});toast(sc('done'))}catch(e){socErr(e)}},
 socUploadMat:async()=>{try{const f=document.getElementById('mt-file'),file=f&&f.files&&f.files[0],kind=!file&&val('mt-url')?'link':val('mt-kind');const r=await soc('/materials',{body:{title:val('mt-title')||(file?file.name.replace(/\.\w+$/,''):''),description:val('mt-desc'),kind,visibility:val('mt-vis'),url:val('mt-url'),tags:val('mt-tags')}});
  if(r.needs_file){if(!file){toast(sc('file'));return}const ext=(file.name.split('.').pop()||'').toLowerCase();await soc('/materials/'+r.id+'/file?ext='+encodeURIComponent(ext)+'&name='+encodeURIComponent(file.name),{method:'PUT',body:file,raw:true})}SOC.mcur=r.id;SOC.mwant=0;toast(sc('done'));socRefresh()}catch(e){socErr(e)}},
 socSaveMat:async el=>{try{await soc('/materials/'+el.dataset.id+'/save',{body:{}});socRefresh()}catch(e){socErr(e)}},
 socDelMat:async el=>{if(!confirm(sc('del')+'?'))return;try{await soc('/materials/'+el.dataset.id,{method:'DELETE'});socRefresh()}catch(e){socErr(e)}},
 socReqMat:async el=>{const msg=prompt(sc('message'));if(msg==null)return;try{await soc('/requests',{body:{to:+el.dataset.id,material_id:el.dataset.m?+el.dataset.m:undefined,title:msg.slice(0,120)||'—',message:msg}});toast(sc('done'))}catch(e){socErr(e)}},
 socReqAct:async el=>{try{await soc('/requests/'+el.dataset.id+'/respond',{body:{action:el.dataset.a,material_id:+val('rm-'+el.dataset.id)||undefined}});socRefresh()}catch(e){socErr(e)}},
 socNote:async()=>{try{await soc('/notes',{body:{title:val('nt-title'),body:val('nt-body'),tags:val('nt-tags'),video_id:val('nt-vid'),t:val('nt-t')===''?undefined:+val('nt-t'),color:val('nt-color'),pinned:chk('nt-pin')}});socRefresh()}catch(e){socErr(e)}},
 socDelNote:async el=>{if(!confirm(sc('del')+'?'))return;try{await soc('/notes/'+el.dataset.id,{method:'DELETE'});socRefresh()}catch(e){socErr(e)}},
 socNoteAI:async el=>{try{toast('…');if(el.dataset.k==='sum'){const r=await soc('/ai/summarize',{body:{note_id:+el.dataset.id}});modal(html`<h3>${sc('summarize')}</h3><p>${r.summary}</p><ul>${r.key_points.map(x=>html`<li>${x}</li>`)}</ul><p class="mut sm">${sc('aiNote')} · ${r.provider}</p><div class="row"><div class="sp"></div><button class="btn pri" data-close>${sc('closeBtn')}</button></div>`)}
   else{const r=await soc('/ai/flashcards',{body:{note_id:+el.dataset.id,n:8,save:true}});toast(r.cards.length+' '+sc('cards')+' · '+sc('aiNote'));go('dashboard/cards')}}catch(e){socErr(e)}},
 socDeck:async()=>{try{await soc('/decks',{body:{name:val('dk-name')}});socRefresh()}catch(e){socErr(e)}},
 socCard:async()=>{try{await soc('/cards',{body:{front:val('cd-front'),back:val('cd-back'),deck_id:val('cd-deck')||undefined}});socRefresh()}catch(e){socErr(e)}},
 socDelCard:async el=>{try{await soc('/cards/'+el.dataset.id,{method:'DELETE'});socRefresh()}catch(e){socErr(e)}},
 socShow:()=>{const b=document.getElementById('cback'),g=document.getElementById('cgrades'),s=document.getElementById('cshow');if(b)b.style.display='';if(g)g.style.display='flex';if(s)s.style.display='none'},
 socGrade:async el=>{try{await soc('/cards/'+el.dataset.id+'/review',{body:{grade:el.dataset.g}});socRefresh()}catch(e){socErr(e)}},
 socReadAll:async()=>{try{const r=await soc('/notifications/read',{body:{all:true}});socBell(r.unread);socRefresh()}catch(e){socErr(e)}},
 socRead:async el=>{try{const r=await soc('/notifications/read',{body:{ids:[+el.dataset.id]}});socBell(r.unread)}catch(e){}const h=(el.getAttribute&&el.getAttribute('href')||'').replace(/^#\/?/,'');if(h)go(h)},
 socEvCreate:async()=>{try{const s=val('ev-start');if(!s)throw new Error(sc('start'));const st=new Date(s).getTime()/1000,r=await soc('/events',{body:{title:val('ev-title'),description:val('ev-desc'),kind:val('ev-kind'),visibility:val('ev-vis'),starts:st,ends:st+(+val('ev-dur')||60)*60,capacity:+val('ev-cap')||0,approval:chk('ev-appr'),consent:chk('ev-consent'),tags:val('ev-tags')}});await evArtAfter(r.id);go('events/'+r.id)}catch(e){socErr(e)}},
 socEvReg:async el=>{try{const r=await soc('/events/'+el.dataset.id+'/register',{body:{}});toast(sc('es_'+r.status));socRefresh()}catch(e){socErr(e)}},
 socEvUnreg:async el=>{try{await soc('/events/'+el.dataset.id+'/register',{method:'DELETE'});socRefresh()}catch(e){socErr(e)}},
 socEvMember:async el=>{try{await soc('/events/'+el.dataset.id+'/members/'+el.dataset.u,{body:{action:el.dataset.a}});socRefresh()}catch(e){socErr(e)}},
 socEvInvite:async el=>{try{await soc('/events/'+el.dataset.id+'/invite',{body:{user:+val('ev-inv')}});toast(sc('done'));socRefresh()}catch(e){socErr(e)}},
 socEvCancel:async el=>{if(!confirm(sc('cancelEvent')+'?'))return;try{await soc('/events/'+el.dataset.id+'/cancel',{body:{}});socRefresh()}catch(e){socErr(e)}},
 socEvMsg:async el=>{try{const b=val('ev-msg');if(!b)return;await soc('/events/'+el.dataset.id+'/messages',{body:{body:b,kind:el.dataset.k}});document.getElementById('ev-msg').value='';chatPoll(+el.dataset.id)}catch(e){socErr(e)}},
 socMic:async()=>{const t=SOC.room&&SOC.room.tracks&&SOC.room.tracks[0];if(t&&t.setEnabled)await t.setEnabled(!t.enabled)},socCam:async()=>{const t=SOC.room&&SOC.room.tracks&&SOC.room.tracks[1];if(t&&t.setEnabled)await t.setEnabled(!t.enabled)},
 socLeave:async()=>{const id=SOC.room&&SOC.room.id;await socTeardown();go(id?'events/'+id:'events')}};
