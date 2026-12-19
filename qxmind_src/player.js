/* ===== Renderizador procedural (demonstração), overlays in situ e controlador do player ===== */
const srand=s=>{let a=s>>>0||1;return()=>{a=(a+0x6D2B79F5)|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}};
const GEOM={};
function geom(v){if(GEOM[v.id+v.seed])return GEOM[v.id+v.seed];const r=srand(v.seed*97+3),m=v.motif,G={gyri:[],vessels:[],nerves:[],planes:[],tumor:[],bones:[]};
 for(let i=0;i<16;i++){const a=r()*6.283,rad=.12+r()*.55,pts=[];for(let k=0;k<5;k++)pts.push([Math.cos(a+k*.35)*(rad+r()*.08)*1.25,Math.sin(a+k*.35)*(rad+r()*.08)*.95]);G.gyri.push(pts)}
 const root=[.05+r()*.1,.12+r()*.08];for(let b=0;b<4;b++){const a=-.6+b*1.3+r()*.4,pts=[root.slice()];for(let k=1;k<=4;k++)pts.push([root[0]+Math.cos(a+k*.15)*k*.17,root[1]+Math.sin(a+k*.15)*k*.15-k*.02]);G.vessels.push(pts)}
 G.nerves.push([[-.62,.5],[-.4,.38],[-.2,.28],[.02,.22]]);G.planes.push([[-.45,-.1],[-.1,-.32],[.3,-.28],[.5,.05],[.2,.3],[-.2,.28],[-.45,-.1]]);
 const tc=[.25+r()*.1,-.15+r()*.1];for(let k=0;k<9;k++){const a=k/9*6.283,rr=.16+r()*.05;G.tumor.push([tc[0]+Math.cos(a)*rr*1.2,tc[1]+Math.sin(a)*rr])}
 for(let i=0;i<5;i++)G.bones.push([0,-.62+i*.31]);
 return GEOM[v.id+v.seed]=G}
function stepAt(v,t){const S=v.steps||[];for(let i=0;i<S.length;i++)if(t<S[i].t1)return i;return Math.max(0,S.length-1)}
function path(c,pts,cx,cy,R,close){c.beginPath();pts.forEach((p,i)=>{const x=cx+p[0]*R,y=cy+p[1]*R;if(i===0)c.moveTo(x,y);else{const q=pts[i-1],mx=cx+(q[0]+p[0])/2*R,my=cy+(q[1]+p[1])/2*R;c.quadraticCurveTo(cx+q[0]*R,cy+q[1]*R,mx,my)}});if(close)c.closePath()}
const OVC={vessel:'#ff4d6d',nerve:'#ffd23f',plane:'#4cc9f0',tumor:'#b388ff'};
function drawScene(c,W,H,v,t,o={}){
 const i=stepAt(v,t),s=v.steps[i]||{t0:0,t1:1,ov:[]},p=Math.min(1,Math.max(0,(t-s.t0)/((s.t1-s.t0)||1))),G=geom(v),cx=W/2,cy=H/2,R=Math.min(W,H)*.42,pulse=.5+.5*Math.sin(t*2.4);
 const bg=c.createLinearGradient(0,0,W,H);bg.addColorStop(0,'#0b1d26');bg.addColorStop(1,'#10343a');c.fillStyle=bg;c.fillRect(0,0,W,H);
 c.save();c.beginPath();c.arc(cx,cy,R*1.02,0,6.283);c.clip();
 const m=v.motif,fg=c.createRadialGradient(cx,cy-R*.2,R*.1,cx,cy,R*1.05);
 if(m==='spine'){fg.addColorStop(0,'#c9d6dc');fg.addColorStop(1,'#6b8794')}else if(m==='ventricle'||m==='dbs'){fg.addColorStop(0,'#bcd3de');fg.addColorStop(1,'#4d6f84')}else{fg.addColorStop(0,'#e6b9b0');fg.addColorStop(1,'#a8726f')}
 c.fillStyle=fg;c.fillRect(cx-R,cy-R,R*2,R*2);
 if(m==='brain'||m==='tumor'){c.lineWidth=Math.max(1.5,R*.012);c.strokeStyle='rgba(120,60,60,.35)';G.gyri.forEach(g=>{path(c,g,cx,cy,R,false);c.stroke()});c.strokeStyle='rgba(70,30,35,.55)';c.lineWidth=R*.022;path(c,[[-.7,.1],[-.3,.05],[.1,.14],[.55,.02]],cx,cy,R,false);c.stroke()}
 if(m==='tumor'){const g=c.createRadialGradient(cx+G.tumor[0][0]*R*0,cy,2,cx+.25*R,cy-.15*R,R*.3);g.addColorStop(0,'rgba(150,110,190,.85)');g.addColorStop(1,'rgba(120,80,170,.25)');c.fillStyle=g;path(c,G.tumor,cx,cy,R,true);c.fill()}
 if(m==='spine'){const vert=Math.floor(v.steps.length>3&&i>=1?1:0);G.bones.forEach((b,k)=>{const y=cy+b[1]*R*.95,w=R*(.36-.02*Math.abs(k-2)),h=R*.2;c.fillStyle='#e8dfc9';c.strokeStyle='#b9ab8a';c.lineWidth=2;rr(c,cx-w,y-h/2,w*2,h,h*.3);c.fill();c.stroke();c.fillStyle='#7b9bb0';c.fillRect(cx-w*.8,y+h/2+1,w*1.6,R*.05);if(i>=2&&i<4&&(k===1||k===3)){c.strokeStyle='#9aa6ad';c.lineWidth=R*.03;[-1,1].forEach(sg=>{c.beginPath();c.moveTo(cx+sg*w*.55,y-h*.4);c.lineTo(cx+sg*w*.2,y+h*.9);c.stroke()})}});c.fillStyle='rgba(90,120,150,.55)';c.fillRect(cx-R*.05,cy-R*.95,R*.1,R*1.9)}
 if(m==='ventricle'||m==='dbs'){c.fillStyle='rgba(20,50,70,.85)';[-1,1].forEach(sg=>{path(c,[[sg*.05,-.3],[sg*.28,-.28],[sg*.42,-.05],[sg*.36,.2],[sg*.15,.28],[sg*.06,.05],[sg*.05,-.3]],cx,cy,R,true);c.fill()});c.fillStyle='rgba(20,50,70,.9)';c.fillRect(cx-R*.04,cy-R*.08,R*.08,R*.34)}
 G.vessels.forEach((vs,k)=>{c.strokeStyle='rgba(150,30,45,.75)';c.lineWidth=R*(.02+.008*Math.sin(t*3+k));path(c,vs,cx,cy,R,false);c.stroke()});
 /* instrumento */
 const path0=[[.95,.9],[.6,.55],[.15,.2]],ex=lerp(path0[0][0],path0[2][0],ease(p))+Math.sin(t*3)*.01,ey=lerp(path0[0][1],path0[2][1],ease(p))+Math.cos(t*2.6)*.01;
 c.strokeStyle='#d9dde0';c.lineCap='round';c.lineWidth=R*.045;c.beginPath();c.moveTo(cx+1.4*R,cy+1.3*R);c.lineTo(cx+ex*R,cy+ey*R);c.stroke();c.strokeStyle='#8f9aa1';c.lineWidth=R*.016;c.beginPath();c.moveTo(cx+1.4*R,cy+1.3*R);c.lineTo(cx+ex*R,cy+ey*R);c.stroke();
 const gl=c.createRadialGradient(cx+ex*R,cy+ey*R,1,cx+ex*R,cy+ey*R,R*.1);gl.addColorStop(0,'rgba(255,255,255,'+(.5+.3*pulse)+')');gl.addColorStop(1,'rgba(255,255,255,0)');c.fillStyle=gl;c.fillRect(cx+ex*R-R*.12,cy+ey*R-R*.12,R*.24,R*.24);
 /* overlays in situ (demonstração do SAM-Med: estruturas destacadas por etapa) */
 if(o.overlay!==false){const ov=s.ov||[];c.lineJoin='round';c.font='600 '+Math.max(11,R*.07)+'px system-ui';
  const mark=(key,pts,close,lbl)=>{c.save();c.strokeStyle=OVC[key];c.shadowColor=OVC[key];c.shadowBlur=14;c.lineWidth=R*.028;if(key==='plane')c.setLineDash([R*.05,R*.04]);if(key==='tumor'){c.fillStyle=OVC[key]+'55';path(c,pts,cx,cy,R,true);c.fill()}else path(c,pts,cx,cy,R,close);c.stroke();c.restore();c.fillStyle=OVC[key];const a=pts[Math.floor(pts.length/2)];c.fillText(lbl,cx+a[0]*R+8,cy+a[1]*R-8)};
  if(ov.includes('vessel'))G.vessels.forEach((vs,k)=>mark('vessel',vs,false,k===0?(o.lbl&&o.lbl.vessel)||'Vasos':''));if(ov.includes('nerve'))mark('nerve',G.nerves[0],false,(o.lbl&&o.lbl.nerve)||'Nervo');if(ov.includes('plane'))mark('plane',G.planes[0],true,(o.lbl&&o.lbl.plane)||'Plano de dissecção');if(ov.includes('tumor'))mark('tumor',G.tumor,true,(o.lbl&&o.lbl.tumor)||'Lesão')}
 c.restore();c.strokeStyle='rgba(255,255,255,.18)';c.lineWidth=2;c.beginPath();c.arc(cx,cy,R*1.02,0,6.283);c.stroke();
 /* HUD */
 c.fillStyle='rgba(0,0,0,.45)';rr(c,12,12,Math.min(W*.6,330),30,8);c.fill();c.fillStyle='#fff';c.font='600 '+Math.max(11,Math.min(14,W/45))+'px system-ui';c.textAlign='left';c.fillText((o.stepLabel||'Etapa')+' '+(i+1)+'/'+v.steps.length+' · '+(s.title||'').slice(0,34),22,32);
 c.fillStyle='rgba(0,0,0,.45)';rr(c,W-92,12,80,30,8);c.fill();c.fillStyle='#8be9d0';c.font='700 12px system-ui';c.textAlign='center';c.fillText('4K · 60fps',W-52,32);c.textAlign='left';
 if(o.seal)drawSeal(c,W,H,v);
 if(o.sub){const L=(v.tr||[]).filter(x=>x.t<=t).slice(-1)[0];if(L&&t-L.t<6){c.font='600 '+Math.max(13,Math.min(20,W/38))+'px system-ui';const tw=Math.min(W*.9,c.measureText(L.text).width+28);c.fillStyle='rgba(0,0,0,.65)';rr(c,W/2-tw/2,H-(o.seal?96:70),tw,34,8);c.fill();c.fillStyle='#fff';c.textAlign='center';c.fillText(fit(c,L.text,tw-24),W/2,H-(o.seal?73:47));c.textAlign='left'}}}
const lerp=(a,b,t)=>a+(b-a)*t,ease=t=>t*t*(3-2*t);
function fit(c,s,w){if(c.measureText(s).width<=w)return s;while(s.length>4&&c.measureText(s+'…').width>w)s=s.slice(0,-1);return s+'…'}
function rr(c,x,y,w,h,r){c.beginPath();c.moveTo(x+r,y);c.arcTo(x+w,y,x+w,y+h,r);c.arcTo(x+w,y+h,x,y+h,r);c.arcTo(x,y+h,x,y,r);c.arcTo(x,y,x+w,y,r);c.closePath()}
function drawSeal(c,W,H,v){const s=Math.max(26,H*.065),x=12,y=H-s-14;c.fillStyle=v.seal==='revoked'?'#e11d48':'#2f7a70';c.strokeStyle='#fff';c.lineWidth=2;rr(c,x,y,s*3.4,s,s/2);c.fill();c.stroke();c.strokeStyle='#fff';c.lineWidth=3;c.lineCap='round';c.beginPath();c.moveTo(x+s*.3,y+s*.52);c.lineTo(x+s*.46,y+s*.68);c.lineTo(x+s*.74,y+s*.34);c.stroke();c.fillStyle='#fff';c.font='700 '+s*.42+'px system-ui';c.textAlign='left';c.fillText(v.seal==='revoked'?'SELO REVOGADO':'QXMind',x+s*.95,y+s*.65)}
/* vídeo descritivo: cartões de texto com legenda */
function drawDesc(c,W,H,v,t,o={}){const i=stepAt(v,t),s=v.steps[i]||{title:'',lines:[],t0:0,t1:1},p=(t-s.t0)/((s.t1-s.t0)||1);
 const bg=c.createLinearGradient(0,0,W,H);bg.addColorStop(0,'#10343a');bg.addColorStop(1,'#0b1d26');c.fillStyle=bg;c.fillRect(0,0,W,H);
 c.fillStyle='rgba(255,255,255,.05)';c.beginPath();c.arc(W*.85,H*.2,H*.5,0,6.283);c.fill();
 c.fillStyle='#8be9d0';c.font='700 '+Math.max(12,W/46)+'px system-ui';c.textAlign='left';c.fillText((o.stepLabel||'Etapa')+' '+(i+1)+' / '+v.steps.length,W*.07,H*.17);
 c.fillStyle='#fff';c.font='800 '+Math.max(20,W/22)+'px system-ui';wrap(c,s.title,W*.07,H*.3,W*.86,Math.max(26,W/19),2);
 c.font='500 '+Math.max(14,W/42)+'px system-ui';c.fillStyle='#d6e7e4';let y=H*.5;(s.lines||[]).forEach((l,k)=>{const al=Math.min(1,Math.max(0,(p*(s.lines.length+1)-k)*1.2));c.globalAlpha=al;y=wrap(c,'• '+l,W*.07,y,W*.86,Math.max(20,W/34),3)+8;c.globalAlpha=1});
 (s.tips||[]).slice(0,1).forEach(tp=>{c.fillStyle='rgba(76,201,240,.16)';rr(c,W*.07,H*.83,W*.86,H*.1,10);c.fill();c.fillStyle='#4cc9f0';c.font='600 '+Math.max(11,W/55)+'px system-ui';c.fillText('Dica: '+fit(c,tp,W*.78),W*.09,H*.89)});
 c.fillStyle='rgba(255,255,255,.2)';c.fillRect(0,H-4,W*(t/v.dur),4);if(o.seal)drawSeal(c,W,H,v)}
function wrap(c,text,x,y,w,lh,max){const words=text.split(' ');let line='',n=0;for(const wd of words){const tst=line+wd+' ';if(c.measureText(tst).width>w&&line){c.fillText(line,x,y);y+=lh;line=wd+' ';if(++n>=max)return y}else line=tst}c.fillText(line,x,y);return y+lh}
const THUMBS={};
function thumb(v){if(v.thumb)return v.thumb;if(THUMBS[v.id+v.seed])return THUMBS[v.id+v.seed];try{const cv=document.createElement('canvas');cv.width=480;cv.height=270;const c=cv.getContext('2d');prepSteps(v);(v.kind==='desc'?drawDesc:drawScene)(c,480,270,v,Math.min(v.dur*.45,v.dur-1),{overlay:false,seal:false});return THUMBS[v.id+v.seed]=cv.toDataURL('image/jpeg',.78)}catch(e){return''}}
function prepSteps(v){return prep(v)}
/* ---- controlador do player ---- */
class Player{
 constructor(host,v,o){this.v=v;this.o=o||{};this.host=host;this.rate=1;this.t=0;this.paused=true;this.cbs={};this.overlay=true;this.subs=true;prep(v);
  this.cv=document.createElement('canvas');this.cv.className='pcv';host.appendChild(this.cv);
  if(v.kind==='file'&&v.src){this.vid=document.createElement('video');this.vid.className='pcv';this.vid.playsInline=true;this.vid.preload='metadata';this.vid.src=v.src;this.cv.style.display='none';host.appendChild(this.vid);
   this.vid.addEventListener('timeupdate',()=>{this.t=this.vid.currentTime;this.emit('time')});this.vid.addEventListener('ended',()=>{this.paused=true;this.emit('ended')});this.vid.addEventListener('loadedmetadata',()=>{if(isFinite(this.vid.duration)&&this.vid.duration>0){this.v.dur=this.vid.duration;this.emit('meta')}});
   if(/\.m3u8(\?|$)/.test(v.src)&&!this.vid.canPlayType('application/vnd.apple.mpegurl'))loadHls(this.vid,v.src)}
  this.last=performance.now();this.alive=true;this.size();this.loop()}
 on(k,f){this.cbs[k]=f;return this}emit(k){this.cbs[k]&&this.cbs[k](this.t)}
 size(){const r=this.host.getBoundingClientRect(),d=Math.min(2,devicePixelRatio||1);this.W=Math.max(320,r.width);this.H=Math.max(180,r.height);this.cv.width=this.W*d;this.cv.height=this.H*d;this.cv.style.width='100%';this.cv.style.height='100%';this.d=d}
 play(){if(this.t>=this.v.dur-.05)this.seek(0);this.paused=false;if(this.vid)this.vid.play().catch(()=>{});this.last=performance.now();this.emit('state')}
 pause(){this.paused=true;if(this.vid)this.vid.pause();this.emit('state')}
 toggle(){this.paused?this.play():this.pause()}
 seek(t){this.t=Math.max(0,Math.min(this.v.dur,t));if(this.vid)this.vid.currentTime=this.t;this.emit('time');this.emit('seek')}
 setRate(r){this.rate=r;if(this.vid)this.vid.playbackRate=r}
 loop(){if(!this.alive||!this.host.isConnected){this.alive=false;return}const now=performance.now(),dt=(now-this.last)/1000;this.last=now;
  if(!this.paused&&!this.vid){this.t+=dt*this.rate;if(this.t>=this.v.dur){this.t=this.v.dur;this.paused=true;this.emit('ended');this.emit('state')}this.emit('time')}
  if(!this.vid){const c=this.cv.getContext('2d');c.setTransform(this.d,0,0,this.d,0,0);(this.v.kind==='desc'?drawDesc:drawScene)(c,this.W,this.H,this.v,this.t,{overlay:this.overlay,sub:this.subs,seal:this.o.seal,stepLabel:this.o.stepLabel,lbl:this.o.lbl})}
  requestAnimationFrame(()=>this.loop())}
 destroy(){this.alive=false;if(this.vid){this.vid.pause();this.vid.removeAttribute('src');this.vid.load()}}}
function loadHls(video,src){const go=()=>{if(window.Hls&&Hls.isSupported()){const h=new Hls();h.loadSource(src);h.attachMedia(video)}};if(window.Hls)return go();const s=document.createElement('script');s.src='https://cdnjs.cloudflare.com/ajax/libs/hls.js/1.5.17/hls.min.js';s.onload=go;document.head.appendChild(s)}
