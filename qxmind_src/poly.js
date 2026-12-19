/* ===== Estúdio 3D low-poly: ícones, avatares e ilustrações animados gerados no próprio aparelho (sem internet e sem IA) =====
   Malha = lista de polígonos {p:[[x,y,z],…], c:[r,g,b], k:brilho}. Renderização por software com z-buffer → tira de quadros (sprite) → animação em CSS. */
const P3=(()=>{
 const N=16,TAU=Math.PI*2;
 const col=h=>Array.isArray(h)?h:[1,3,5].map(i=>parseInt(h.slice(i,i+2),16));
 const C={teal:'#22a699',mint:'#7be0cf',coral:'#ff6b6b',red:'#e5383b',yel:'#ffc93c',org:'#ff9f45',blue:'#3ba7e5',sky:'#a9defa',pur:'#8b7cf6',pink:'#ff9ebb',navy:'#274060',ink:'#24323f',white:'#f8fbff',gray:'#c4d1db',dark:'#6f8291',wood:'#d9a066',grn:'#3ccf7c',steel:'#dbe6ee'};
 const pw=(v,e)=>Math.sign(v)*Math.pow(Math.abs(v),e);
 /* superelipsoide: e=1 esfera, e≈.25 caixa arredondada */
 const sq=(w,h,d,c,e=1,nu=12,nv=8)=>{const cc=col(c),V=(i,j)=>{const a=i/nu*TAU,b=(j/nv-.5)*Math.PI,cb=pw(Math.cos(b),e);return[w*cb*pw(Math.cos(a),e),h*pw(Math.sin(b),e),d*cb*pw(Math.sin(a),e)]},o=[];
  for(let j=0;j<nv;j++)for(let i=0;i<nu;i++)o.push({p:[V(i,j),V(i+1,j),V(i+1,j+1),V(i,j+1)],c:cc});return o};
 const rb=(w,h,d,c)=>sq(w,h,d,c,.22,16,10);
 const bx=(w,h,d,c)=>{const cc=col(c),q=(a,b,e,f)=>({p:[a,b,e,f],c:cc}),v=(x,y,z)=>[x*w,y*h,z*d];return[q(v(-1,-1,1),v(1,-1,1),v(1,1,1),v(-1,1,1)),q(v(-1,-1,-1),v(1,-1,-1),v(1,1,-1),v(-1,1,-1)),q(v(-1,1,-1),v(1,1,-1),v(1,1,1),v(-1,1,1)),q(v(-1,-1,-1),v(1,-1,-1),v(1,-1,1),v(-1,-1,1)),q(v(1,-1,-1),v(1,1,-1),v(1,1,1),v(1,-1,1)),q(v(-1,-1,-1),v(-1,1,-1),v(-1,1,1),v(-1,-1,1))]};
 /* perfil [r,y] girado em torno de Y */
 const la=(pr,c,n=12)=>{const o=[],cs=Array.isArray(c)&&typeof c[0]==='string'?c.map(col):null,c1=cs?null:col(c);for(let k=0;k<pr.length-1;k++)for(let i=0;i<n;i++){const a=i/n*TAU,b=(i+1)/n*TAU,[r,y]=pr[k],[s,z]=pr[k+1];o.push({p:[[r*Math.cos(a),y,r*Math.sin(a)],[r*Math.cos(b),y,r*Math.sin(b)],[s*Math.cos(b),z,s*Math.sin(b)],[s*Math.cos(a),z,s*Math.sin(a)]],c:cs?cs[k%cs.length]:c1})}return o};
 const cy=(r,s,h,c,n=12)=>la([[0,-h],[r,-h],[s,h],[0,h]],c,n);
 const to=(R,r,c,arc=1,n=18,m=8)=>{const cc=col(c),o=[],V=(i,j)=>{const a=i/n*TAU*arc,b=j/m*TAU,q=R+r*Math.cos(b);return[q*Math.cos(a),q*Math.sin(a),r*Math.sin(b)]};for(let i=0;i<n;i++)for(let j=0;j<m;j++)o.push({p:[V(i,j),V(i+1,j),V(i+1,j+1),V(i,j+1)],c:cc});return o};
 /* polígono 2D (estrelado a partir do centro) extrudado com chanfro */
 const ex=(pts,d,c,bv=.1)=>{const cc=col(c),n=pts.length,cx=pts.reduce((a,p)=>a+p[0],0)/n,yy=pts.reduce((a,p)=>a+p[1],0)/n,In=pts.map(p=>[cx+(p[0]-cx)*(1-bv),yy+(p[1]-yy)*(1-bv)]),o=[];
  for(let i=0;i<n;i++){const j=(i+1)%n,a=pts[i],b=pts[j],e=In[i],f=In[j],d2=d*.6;o.push({p:[[cx,yy,d],[...e,d],[...f,d]],c:cc},{p:[[cx,yy,-d],[...e,-d],[...f,-d]],c:cc},{p:[[...e,d],[...a,d2],[...b,d2],[...f,d]],c:cc},{p:[[...e,-d],[...a,-d2],[...b,-d2],[...f,-d]],c:cc},{p:[[...a,d2],[...b,d2],[...b,-d2],[...a,-d2]],c:cc})}return o};
 const at=(m,x=0,y=0,z=0,rx=0,ry=0,rz=0,s=1)=>{const a=Math.cos(rx),b=Math.sin(rx),c=Math.cos(ry),d=Math.sin(ry),e=Math.cos(rz),f=Math.sin(rz);return m.flat(1).map(q=>({...q,p:q.p.map(v=>{let[X,Y,Z]=[v[0]*s,v[1]*s,v[2]*s];[X,Y]=[X*e-Y*f,X*f+Y*e];[Y,Z]=[Y*a-Z*b,Y*b+Z*a];[X,Z]=[X*c+Z*d,-X*d+Z*c];return[X+x,Y+y,Z+z]})}))};
 const J=(...m)=>m.flat(1);
 const eyes=(y,z,dx=.2,r=.12)=>J(at(sq(r,r*1.15,r*.6,'#ffffff'),-dx,y,z),at(sq(r,r*1.15,r*.6,'#ffffff'),dx,y,z),at(sq(r*.55,r*.65,r*.4,C.ink),-dx+.02,y,z+r*.45),at(sq(r*.55,r*.65,r*.4,C.ink),dx+.02,y,z+r*.45));
 const circ=(n,r,f=()=>1)=>Array.from({length:n},(_,i)=>{const a=i/n*TAU,q=r*f(i,a);return[q*Math.cos(a),q*Math.sin(a)]});
 const heart=Array.from({length:22},(_,i)=>{const a=i/22*TAU;return[.058*16*Math.pow(Math.sin(a),3),.058*(13*Math.cos(a)-5*Math.cos(2*a)-2*Math.cos(3*a)-Math.cos(4*a))]});
 const tick=(c,s=1)=>J(at(rb(.13,.3,.1,c),-.24*s,-.1*s,0,0,0,.75,s),at(rb(.13,.52,.1,c),.16*s,.06*s,0,0,0,-.62,s));
 const tri=(s)=>[[-.5*s,-.75*s],[.8*s,0],[-.5*s,.75*s]];
 const bubble=(c)=>J(rb(.9,.62,.32,c),at(la([[0,-.45],[.28,.2],[0,.2]],c,6),-.45,-.6,0,0,0,-.5));
 const sheet=(c,b)=>J(rb(.66,.88,.1,C.white),at(rb(.66,.2,.12,c),0,.66,0),...[.2,-.08,-.36].map((y,i)=>at(bx(i===2?.28:.44,.05,.12,b||C.gray),i===2?-.16:0,y,0)));
 const bust=(s,c,h)=>J(sq(.36,.38,.36,s),at(sq(.4,.3,.4,h).filter(f=>f.p[0][1]>-.02),0,.13,-.04),at(la([[0,-.5],[.62,-.5],[.56,-.12],[.3,.12],[0,.14]],c,12),0,-.52,0),eyes(.02,.3,.13,.07));
 const BOLT=[[.15,.95],[-.5,-.1],[-.08,-.08],[-.2,-.95],[.52,.18],[.08,.16]];
 /* ---------- modelos ---------- */
 const M={
  home:()=>J(at(rb(.68,.5,.55,C.white),0,-.38,0),at(ex([[-1,0],[1,0],[0,.85]],.66,C.coral),0,.1,0),at(rb(.18,.3,.06,C.teal),0,-.56,.56),at(bx(.12,.26,.12,C.org),.5,.62,-.1)),
  search:()=>J(at(J(to(.55,.15,C.pur),at(cy(.47,.47,.03,C.sky),0,0,0,1.57),at(cy(.14,.17,.42,C.yel),0,-1,0)),-.08,.28,0,0,0,.7)),
  play:()=>J(rb(.95,.95,.3,C.teal),at(ex(tri(.62),.16,C.white),0,0,.3)),
  up:()=>J(at(cy(.6,0,.36,C.yel),0,.55,0),at(cy(.24,.24,.36,C.yel),0,-.05,0),at(rb(.9,.17,.5,C.teal),0,-.75,0)),
  heart:()=>ex(heart,.34,C.coral,.22),
  star:()=>ex(circ(10,.98,i=>i%2?.5:1).map(([x,y])=>[y,x]),.28,C.yel,.16),
  list:()=>J(...[[.62,C.coral],[0,C.yel],[-.62,C.teal]].map(([y,c])=>J(at(sq(.2,.2,.2,c),-.72,y,0),at(rb(.6,.17,.2,C.white),.25,y,0)))),
  bell:()=>J(la([[.1,.85],[.34,.68],[.5,.2],[.56,-.25],[.86,-.55],[.8,-.64],[0,-.62]],C.yel,14),at(sq(.2,.2,.2,C.org),0,-.76,0),at(to(.13,.06,C.org),0,.92,0)),
  note:()=>J(rb(.8,.8,.13,C.yel),at(bx(.5,.05,.15,C.org),0,.35,0),at(bx(.5,.05,.15,C.org),0,.08,0),at(bx(.28,.05,.15,C.org),-.22,-.19,0),at(J(cy(.12,.12,.42,C.coral,6),at(cy(0,.12,.12,C.wood,6),0,-.54,0)),.5,-.25,.3,0,0,-.7)),
  cards:()=>J(at(rb(.52,.78,.07,C.blue),-.3,-.04,-.16,0,0,.32),at(rb(.52,.78,.07,C.white),.22,0,.1,0,0,-.18),at(ex(heart,.14,C.coral,.2),.22,0,.12,0,0,-.18,.36)),
  book:()=>J(at(rb(.48,.7,.1,C.teal),-.46,0,0,0,.35),at(rb(.48,.7,.1,C.teal),.46,0,0,0,-.35),at(rb(.43,.62,.1,C.white),-.42,.03,.1,0,.35),at(rb(.43,.62,.1,C.white),.42,.03,.1,0,-.35),at(bx(.08,.3,.02,C.coral),.5,.36,.2,0,-.35)),
  cal:()=>J(rb(.82,.8,.2,C.white),at(rb(.82,.24,.22,C.coral),0,.56,0),...[-.45,.45].map(x=>at(cy(.07,.07,.2,C.ink,8),x,.86,.05)),...[[-.42,.05],[0,.05],[.42,.05],[-.42,-.38],[0,-.38]].map(([x,y],i)=>at(rb(.14,.14,.08,i===4?C.teal:C.gray),x,y,.18))),
  chat:()=>J(at(bubble(C.blue),0,.1,0),...[-.4,0,.4].map(x=>at(sq(.13,.13,.13,C.white),x,.1,.32))),
  users:()=>J(at(bust('#e9b48a',C.pur,'#4a2f27'),-.42,.15,-.3,0,0,0,.82),at(bust('#8d5a3b',C.teal,'#1f1a1a'),.36,.08,.22,0,0,0,.98)),
  user:()=>at(bust('#e9b48a',C.teal,'#4a2f27'),0,.22,0,0,0,0,1.25),
  graph:()=>J(at(cy(.07,.07,.62,C.gray,6),-.3,-.08,0,0,0,.5),at(cy(.07,.07,.62,C.gray,6),.3,-.08,0,0,0,-.5),at(sq(.34,.34,.34,C.coral),0,-.62,0),at(sq(.3,.3,.3,C.yel),-.6,.5,0),at(sq(.32,.32,.32,C.blue),.6,.5,0)),
  map:()=>J(sq(.36,.36,.36,C.pur),...[0,1,2,3,4].map(i=>{const a=i/5*TAU+.3;return J(at(cy(.05,.05,.3,C.gray,6),Math.cos(a)*.5,Math.sin(a)*.5,0,0,0,a-1.57),at(rb(.2,.25,.09,[C.coral,C.yel,C.teal,C.blue,C.pink][i]),Math.cos(a)*.82,Math.sin(a)*.78,.05))})),
  sim:()=>J(la([[.2,.9],[.26,.86],[.2,.8],[.2,.3],[.5,-.2]],C.white,12),la([[.5,-.2],[.78,-.7],[.7,-.84],[0,-.86]],C.grn,12),at(sq(.1,.1,.1,C.mint),.2,-.3,.46),at(sq(.07,.07,.07,C.mint),-.1,-.45,.6)),
  alert:()=>J(ex([[-.95,-.72],[.95,-.72],[.12,.88],[-.12,.88]],.24,C.yel,.14),at(rb(.1,.28,.08,C.ink),0,.1,.24),at(sq(.11,.11,.1,C.ink),0,-.4,.24)),
  shield:()=>J(ex([[0,1],[.4,.8],[.82,.7],[.8,0],[.5,-.6],[0,-.98],[-.5,-.6],[-.8,0],[-.82,.7],[-.4,.8]],.26,C.teal,.14),at(tick(C.white,1.05),0,0,.26)),
  route:()=>J(at(la([[0,-.95],[.2,-.5],[.52,.05],[.56,.35],[.4,.7],[0,.85]],C.coral,12),0,0,0),at(sq(.24,.24,.16,C.white),0,.32,.5)),
  hist:()=>J(at(cy(.88,.88,.16,C.blue,18),0,0,0,1.57),at(cy(.7,.7,.18,C.white,18),0,0,0,1.57),at(rb(.06,.27,.05,C.ink),0,.2,.2),at(rb(.06,.2,.05,C.coral),.15,-.04,.2,0,0,1.4)),
  dash:()=>J(at(rb(.2,.35,.2,C.coral),-.6,-.5,0),at(rb(.2,.6,.2,C.yel),0,-.25,0),at(rb(.2,.85,.2,C.teal),.6,0,0)),
  bot:()=>J(rb(.8,.62,.5,C.sky),at(rb(.62,.4,.1,C.navy),0,0,.46),at(sq(.13,.16,.08,C.mint),-.26,.02,.56),at(sq(.13,.16,.08,C.mint),.26,.02,.56),at(cy(.05,.05,.16,C.gray,6),0,.74,0),at(sq(.13,.13,.13,C.coral),0,.94,0)),
  bm:()=>ex([[-.55,.92],[.55,.92],[.55,-.92],[0,-.48],[-.55,-.92]],.18,C.coral,.12),
  cog:()=>J(ex(circ(32,.95,i=>[1,1,.74,.74][i%4]),.22,C.pur,.1),at(cy(.34,.34,.25,C.white,12),0,0,0,1.57)),
  vid:()=>J(at(rb(.66,.5,.34,C.coral),-.22,-.05,0),at(cy(.4,.16,.2,C.navy,4),.66,-.05,0,0,0,1.57),at(sq(.22,.22,.1,C.white),-.3,-.02,.34)),
  mic:()=>J(at(sq(.36,.52,.36,C.coral),0,.36,0),at(to(.52,.07,C.gray,.5),0,.2,0,0,0,3.14),at(cy(.07,.07,.22,C.gray,8),0,-.5,0),at(cy(.42,.36,.08,C.navy),0,-.76,0)),
  lock:()=>J(at(rb(.66,.5,.34,C.yel),0,-.34,0),at(to(.36,.11,C.steel,.5),0,.12,0),at(sq(.13,.16,.08,C.ink),0,-.32,.34)),
  film:()=>J(at(rb(.86,.5,.2,C.navy),0,-.28,0),at(rb(.86,.13,.22,C.white),-.02,.36,0,0,0,.16),...[-.5,0,.5].map(x=>at(bx(.12,.12,.23,C.ink),x,.36+x*.16,0,0,0,.5))),
  globe:()=>J(sq(.8,.8,.8,C.blue,1,14,9),at(sq(.34,.3,.2,C.grn),-.2,.3,.62),at(sq(.26,.34,.2,C.grn),.34,-.2,.62),at(to(1,.05,C.yel),0,0,0,1.2)),
  /* eventos */
  ev_webinar:()=>J(at(rb(.95,.62,.1,C.navy),0,.2,0),at(rb(.84,.5,.1,C.sky),0,.2,.06),at(ex(tri(.36),.08,C.coral),0,.2,.2),at(cy(.12,.16,.16,C.gray,8),0,-.55,0),at(rb(.46,.07,.28,C.gray),0,-.72,0)),
  ev_treinamento:()=>J(at(la([[0,.1],[.5,.1],[.54,-.4],[0,-.4]],C.navy,12),0,0,0),at(rb(.98,.07,.98,C.pur),0,.2,0,0,.78),at(sq(.09,.09,.09,C.yel),0,.3,0),at(cy(.03,.03,.36,C.yel,6),.7,-.1,.3),at(sq(.1,.17,.1,C.yel),.7,-.5,.3)),
  ev_conferencia:()=>J(at(la([[0,-.95],[.55,-.95],[.4,-.1],[.62,.06],[.62,.16],[0,.16]],C.wood,4),0,0,0,0,.78),at(cy(.04,.04,.22,C.ink,6),.1,.34,.1,0,0,-.2),at(sq(.13,.17,.13,C.ink),.16,.62,.1),at(sq(.2,.2,.1,C.yel),0,-.45,.4)),
  ev_cirurgia_ao_vivo:()=>J(at(cy(.07,.07,.42,C.gray,8),-.45,.78,0,0,0,-.75),at(J(la([[.12,.34],[.5,.22],[.95,-.16],[.9,-.24],[0,-.24]],C.steel,14),...[0,1,2,3,4].map(i=>at(cy(.17,.17,.05,C.yel,8),Math.cos(i*TAU/5)*.55,-.26,Math.sin(i*TAU/5)*.55)),at(cy(.18,.18,.06,C.white,8),0,-.27,0)),0,.22,0,-.75),at(sq(.14,.14,.14,C.red),.75,.78,.1)),
  ev_discussao:()=>J(at(bubble(C.pur),-.2,.35,-.2,0,0,0,.74),at(J(bubble(C.yel),...[-.4,0,.4].map(x=>at(sq(.12,.12,.12,C.ink),x,0,.32))),.25,-.32,.3,0,0,0,.74)),
  /* materiais */
  m_pdf:()=>sheet(C.red),m_doc:()=>sheet(C.blue),
  m_slides:()=>J(at(rb(.92,.6,.1,C.org),0,.2,0),at(rb(.8,.48,.1,C.white),0,.2,.05),...[[-.4,.2,C.coral],[0,.34,C.teal],[.4,.28,C.pur]].map(([x,h,c])=>at(bx(.11,h/2,.04,c),x,-.12+h/2,.17)),at(cy(.06,.06,.4,C.wood,6),-.3,-.66,0,0,0,-.3),at(cy(.06,.06,.4,C.wood,6),.3,-.66,0,0,0,.3)),
  m_image:()=>J(rb(.92,.72,.12,C.wood),at(rb(.78,.58,.12,C.sky),0,0,.05),at(sq(.15,.15,.06,C.yel),.4,.26,.18),at(ex([[-.5,-.4],[.35,-.4],[-.08,.25]],.05,C.teal),-.1,-.1,.18),at(ex([[-.36,-.3],[.4,-.3],[.05,.15]],.05,C.grn),.28,-.2,.2)),
  m_link:()=>J(at(to(.4,.14,C.blue),-.3,.22,0,.3,0,0),at(to(.4,.14,C.coral),.3,-.22,0,0,.9,0)),
  m_video:()=>M.film(),m_dataset:()=>J(...[.56,0,-.56].map((y,i)=>at(cy(.7,.7,.22,[C.mint,C.teal,C.blue][i],14),0,y,0))),
  m_outro:()=>J(rb(.8,.62,.66,C.wood),at(bx(.16,.64,.68,C.yel),0,0,0)),
  /* guia ilustrada: instrumentos e ações */
  suction:()=>J(at(cy(.07,.1,.62,C.steel,8),-.28,-.2,0,0,0,-.7),at(cy(.16,.16,.2,C.blue,8),.2,.22,0,0,0,-.7),at(to(.4,.09,C.sky,.5),.62,.46,0,0,0,1.4),at(sq(.13,.17,.13,C.red),-.78,-.74,0)),
  clip:()=>J(at(sq(.42,.36,.36,C.red),-.5,-.42,-.1),at(sq(.16,.13,.14,'#b3262b'),-.12,-.12,0),at(J(at(rb(.07,.48,.07,C.yel),-.09,-.35,0,0,0,.1),at(rb(.07,.48,.07,C.yel),.09,-.35,0,0,0,-.1),at(to(.2,.08,C.yel),0,.25,0)),.18,.2,.18,0,0,-.85)),
  needle:()=>J(at(to(.62,.06,C.steel,.55),0,.12,0,0,0,3.3),at(to(.4,.035,C.pur,.8),.35,.35,.1,.3,0,0),at(rb(.85,.1,.4,C.pink),0,-.66,0)),
  gauze:()=>J(...[-.5,-.25,0].map((y,i)=>at(rb(.72,.13,.6,i%2?C.sky:C.white),0,y,0,0,i*.2)),at(rb(.3,.04,.1,C.red),0,.14,0,0,.4),at(rb(.1,.04,.3,C.red),0,.14,0,0,.4)),
  drop:()=>J(la([[0,.95],[.18,.5],[.48,0],[.56,-.35],[.36,-.74],[0,-.86]],C.blue,14),at(sq(.1,.2,.06,C.white),-.2,-.2,.48)),
  scan:()=>J(at(to(.62,.26,C.white),0,.18,0),at(to(.36,.04,C.blue),0,.18,.2),at(rb(.24,.07,.8,C.teal),0,-.02,.35),at(rb(.5,.14,.3,C.gray),0,-.8,0)),
  call:()=>J(at(la([[0,-.6],[.16,-.55],[.2,0],[.7,.6],[.6,.6],[0,.2]],C.coral,12),.1,.15,0,0,0,-1.2),at(rb(.1,.28,.12,C.white),-.35,-.36,0,0,0,.2),...[0,1].map(i=>at(to(.22+i*.2,.045,C.yel,.28),.62,.42,.1,0,0,-.5))),
  pill:()=>at(J(sq(.36,.36,.36,C.coral).map(f=>({...f,p:f.p.map(v=>[v[0],v[1]>0?v[1]+.42:v[1],v[2]])})).filter(f=>f.p.some(v=>v[1]>0)),at(sq(.36,.36,.36,C.white).map(f=>({...f,p:f.p.map(v=>[v[0],v[1]<0?v[1]-.42:v[1],v[2]])})).filter(f=>f.p.some(v=>v[1]<0)),0,0,0)),0,0,0,0,0,-.7,1.1),
  bed:()=>J(at(rb(.95,.1,.46,C.white),0,-.28,0),at(rb(.42,.09,.44,C.white),-.6,.02,0,0,0,-.6),at(rb(.5,.13,.48,C.teal),.4,-.18,0),at(sq(.2,.2,.2,'#e9b48a'),-.62,.3,0),...[-.75,.75].map(x=>at(cy(.06,.06,.26,C.gray,6),x,-.62,0))),
  patch:()=>J(at(rb(.9,.7,.12,C.pink),0,0,0),at(rb(.5,.38,.12,'#ffe1c4'),0,0,.1),...[[-.5,.2,0],[-.5,-.15,0],[.5,.2,0],[.5,-.15,0],[-.2,.4,1.57],[.2,.4,1.57],[-.2,-.4,1.57],[.2,-.4,1.57]].map(([x,y,r])=>at(rb(.12,.035,.04,C.navy),x,y,.22,0,0,r))),
  nobolt:()=>J(at(ex(BOLT,.14,C.yel),0,0,0,0,0,0,.78),at(to(.82,.11,C.red),0,0,0),at(rb(.1,.8,.08,C.red),0,0,.16,0,0,.78)),
  check:()=>J(at(cy(.9,.9,.17,C.grn,20),0,0,0,1.57),at(tick(C.white,1.15),0,0,.2)),
  eye:()=>J(sq(.92,.56,.4,C.white,1,16,8),at(sq(.36,.36,.16,C.teal),0,0,.34),at(sq(.18,.18,.1,C.ink),0,0,.46),at(sq(.07,.07,.05,C.white),.1,.12,.54)),
  brain:()=>J(...[[-.32,.12,.1],[.32,.12,.1]].map(([x,y,z])=>at(sq(.46,.56,.72,C.pink),x,y,z*0)),...[[-.4,.45,.35],[.4,.45,.35],[-.5,.05,.5],[.5,.05,.5],[-.35,.5,-.2],[.35,.5,-.2],[-.3,.15,.66],[.3,.15,.66]].map(([x,y,z])=>at(sq(.24,.2,.22,'#ff86a8'),x,y,z)),at(sq(.4,.2,.3,'#ff86a8'),0,-.4,-.35),at(cy(.1,.13,.26,C.pink,8),0,-.6,-.1)),
  shunt:()=>J(at(sq(.4,.2,.3,C.blue),0,.3,0),at(to(.5,.06,C.sky,.5),-.05,.3,0,0,0,1.57),at(cy(.06,.06,.5,C.sky,8),.2,-.4,0),at(sq(.12,.16,.12,C.sky),.2,-.95,0)),
  screw:()=>at(J(at(cy(.36,.36,.16,C.pur,6),0,.74,0),la([.5,.35,.2,.05,-.1,-.25,-.4,-.55,-.7].flatMap((y,i)=>[[.13-i*.006,y],[.25-i*.018,y-.07]]).concat([[0,-.98]]),C.steel,10)),0,0,0,0,0,-.5),
  electrode:()=>at(J(at(cy(.07,.07,.62,C.gray,8),0,.3,0),...[-.36,-.54,-.72,-.9].map(y=>at(cy(.11,.11,.055,C.yel,8),0,y,0)),at(cy(.065,.065,.3,C.navy,8),0,-.62,0),at(rb(.24,.18,.18,C.pur),0,.9,0)),0,0,0,0,0,-.5),
  target:()=>J(at(cy(.92,.92,.1,C.coral,20),0,0,0,1.57),at(cy(.62,.62,.13,C.white,20),0,0,0,1.57),at(cy(.32,.32,.17,C.coral,14),0,0,0,1.57),at(cy(.05,.05,.5,C.ink,6),.36,.36,.45,1.1,0,-.6)),
  clock:()=>M.hist(),
  gauge:()=>J(rb(.95,.68,.2,C.navy),at(rb(.82,.55,.2,'#10302d'),0,0,.04),...[[-.6,0,.18,1.57],[-.34,.12,.2,-.5],[-.14,-.06,.34,.35],[.1,-.1,.26,-.4],[.4,0,.24,1.57]].map(([x,y,h,r])=>at(rb(.045,h,.03,C.grn),x,y,.25,0,0,r))),
  scalpel:()=>at(J(at(rb(.1,.52,.07,C.teal),0,-.35,0),at(ex([[-.1,0],[.1,0],[.12,.45],[-.06,.8]],.035,C.steel,.15),0,.16,0)),0,0,0,0,0,-.75,1.1),
  retract:()=>J(at(rb(.07,.5,.07,C.steel),-.35,.2,0,0,0,.35),at(rb(.07,.5,.07,C.steel),.35,.2,0,0,0,-.35),at(rb(.3,.07,.12,C.steel),-.42,-.36,0,0,0,-.2),at(rb(.3,.07,.12,C.steel),.42,-.36,0,0,0,.2),at(sq(.24,.16,.2,C.pink),0,-.62,0)),
  rehab:()=>J(at(bust('#e9b48a',C.grn,'#4a2f27'),0,.25,0),at(ex(heart,.16,C.coral,.2),.62,-.5,.35,0,0,0,.36)),
  trophy:()=>J(la([[0,0],[.3,.02],[.56,.4],[.6,.85],[.5,.85],[0,.3]],C.yel,14),at(to(.24,.07,C.yel),-.62,.5,0),at(to(.24,.07,C.yel),.62,.5,0),at(cy(.09,.09,.2,C.org,8),0,-.2,0),at(cy(.4,.32,.14,C.navy,10),0,-.52,0))
 };
 /* ---------- avatar: mesmo critério visual (low-poly, cores vivas, fundo branco) ---------- */
 const SKIN=['#ffdcc2','#f6c9a3','#e9b48a','#d69a6b','#b97a4e','#965a36','#744327','#553020'],HAIR=['#2a1d1a','#4a2f27','#7a4a2a','#b5763a','#e2b25c','#d9d6d2','#a83b24','#5b4b8a'],SHIRT=[C.teal,C.blue,C.pur,C.coral,C.yel,C.grn,C.navy,C.pink],IRIS=['#4a2c17','#2f6f9f','#2e8b57','#6b4a2f'],STY=['short','side','bun','long','curly','cap','pony','hijab','bald'],ACC=['','glasses','','steth','','','glasses'];
 const hash=s=>{let h=2166136261;for(const ch of String(s)){h^=ch.charCodeAt(0);h=Math.imul(h,16777619)}return h>>>0};
 const avOf=seed=>{let h=hash(seed);const n=k=>{h=Math.imul(h^h>>>15,2246822519)+0x9e3779b9>>>0;return(h>>>8)%k};n(2);return{skin:n(8),hair:n(7),shirt:n(8),iris:n(4),style:STY[n(8)],acc:ACC[n(7)]}};
 const hx=(v,L)=>/^#[0-9a-f]{6}$/i.test(v)?v:L[(+v||0)%L.length];
 const face=(a,blink)=>{const sk=hx(a.skin,SKIN),hr=hx(a.hair,HAIR),sh=hx(a.shirt,SHIRT),dk=col(sk).map(v=>v*.86),up=(f,y)=>f.p.every(v=>v[1]>=y),S=[];
  S.push(sq(.56,.62,.55,sk,1,16,11),at(sq(.1,.14,.08,dk),-.56,-.03,0),at(sq(.1,.14,.08,dk),.56,-.03,0),at(sq(.085,.08,.1,dk),0,-.08,.56));
  const ey=blink?.018:.15;for(const s of[-1,1]){S.push(at(sq(.135,ey,.07,blink?dk:'#ffffff'),s*.215,.08,.46));if(!blink)S.push(at(sq(.08,.09,.04,hx(a.iris,IRIS)),s*.205,.075,.525),at(sq(.045,.052,.03,'#14181c'),s*.2,.075,.557),at(sq(.02,.022,.015,'#ffffff'),s*.2+.035,.115,.583));S.push(at(rb(.12,.026,.03,a.style==='hijab'?'#3a2a22':hr),s*.22,.29,.5,0,0,-s*.12))}
  S.push(at(to(.15,.026,'#a8323e',.42,10,6),0,-.2,.49,-.25,0,Math.PI*1.08));
  if(a.acc==='beard')S.push(sq(.585,.63,.57,hr,1,16,11).filter(f=>f.p.every(v=>v[1]<-.22)&&!f.p.every(v=>v[1]>-.34&&v[2]>.4)));
  if(a.acc==='glasses')S.push(at(to(.165,.024,C.ink,1,14,5),-.215,.07,.57),at(to(.165,.024,C.ink,1,14,5),.215,.07,.57),at(bx(.06,.018,.018,C.ink),0,.1,.6));
  const cap=(c,s=1.09,y=.16)=>sq(.56*s,.62*s,.56*s,c,1,16,12).filter(f=>f.p.every(v=>v[1]>=y*(v[2]>0?1+v[2]*1.6:1-.9)&&true)||f.p.every(v=>v[2]<-.05&&v[1]>-.25));
  if(a.style==='short')S.push(cap(hr),at(sq(.34,.14,.2,hr),.08,.55,.3,0,0,.2));
  if(a.style==='side')S.push(cap(hr),at(sq(.4,.17,.24,hr),-.16,.52,.3,0,0,-.35));
  if(a.style==='bun')S.push(cap(hr),at(sq(.25,.24,.25,hr),0,.82,-.1));
  if(a.style==='pony')S.push(cap(hr),at(sq(.17,.42,.18,hr),.5,.0,-.5,.2,0,.3),at(sq(.1,.1,.1,C.coral),.36,.32,-.48));
  if(a.style==='long')S.push(cap(hr,1.12),at(sq(.2,.6,.3,hr),-.5,-.22,-.12),at(sq(.2,.6,.3,hr),.5,-.22,-.12),at(sq(.5,.6,.2,hr),0,-.2,-.42));
  if(a.style==='curly')S.push(cap(hr,1.05),...Array.from({length:17},(_,i)=>{const q=i/17,b=Math.acos(1-q*1.05),g=i*2.4;return at(sq(.2,.19,.2,hr,1,8,6),Math.sin(b)*Math.cos(g)*.55,.1+Math.cos(b)*.6,Math.sin(b)*Math.sin(g)*.5-.1)}));
  if(a.style==='cap')S.push(cap(sh,1.13,.2),at(to(.5,.05,C.white,1,18,6),0,.27,-.02,1.35));
  if(a.style==='hijab'){S.push(sq(.66,.74,.62,sh,1,16,12).filter(f=>!(f.p.every(v=>v[2]>.2&&Math.abs(v[0])<.5&&v[1]<.5&&v[1]>-.56))),at(sq(.5,.3,.42,sh),0,-.62,.05))}
  const body=J(at(cy(.2,.22,.2,dk,10),0,-.66,0),at(la([[0,-.55],[.86,-.55],[.8,-.2],[.56,.08],[.2,.16],[0,.16]],sh,14),0,-.95,0),at(ex([[-.2,.14],[.2,.14],[0,-.22]],.05,sk),0,-.86,.42,-.5));
  const st=a.acc==='steth'?J(at(to(.3,.035,C.ink,1,16,6),0,-.86,.1,1.25),at(cy(.09,.09,.04,C.steel,10),.18,-1.12,.66,1.57),at(cy(.025,.025,.14,C.ink,6),.2,-.96,.55,-.3)):[];
  return{head:at(J(...S),0,.1,0),body:J(body,st)}};
 /* ---------- renderizador ---------- */
 const L1=(v=>{const l=Math.hypot(...v);return v.map(x=>x/l)})([-.5,.75,.75]);
 function raster(mesh,size,rx,ry,zoom,bg){const W=size*2,buf=new Float32Array(W*W*3),z=new Float32Array(W*W).fill(-1e9),al=new Uint8Array(W*W);const a=Math.cos(rx),b=Math.sin(rx),c=Math.cos(ry),d=Math.sin(ry),S=W*.5*zoom;
  for(const f of mesh){const r=f.raw?1:0,q=f.p.map(v=>{const X=v[0]*c+v[2]*d,z0=-v[0]*d+v[2]*c,Y=v[1]*a-z0*b,Z=v[1]*b+z0*a,k=S*4.6/(4.6-Z);return[W/2+X*k,W/2-Y*k,Z,X,Y]});
   for(let t=1;t<q.length-1;t++){const A=q[0],B=q[t],D=q[t+1];let ux=B[3]-A[3],uy=B[4]-A[4],uz=B[2]-A[2],vx=D[3]-A[3],vy=D[4]-A[4],vz=D[2]-A[2],nx=uy*vz-uz*vy,ny=uz*vx-ux*vz,nz=ux*vy-uy*vx,l=Math.hypot(nx,ny,nz);if(l<1e-9)continue;nx/=l;ny/=l;nz/=l;if(nz<0){nx=-nx;ny=-ny;nz=-nz}
    const df=Math.max(0,nx*L1[0]+ny*L1[1]+nz*L1[2]),sp=Math.pow(Math.max(0,nx*-.28+ny*.42+nz*.86),26)*.42,rim=Math.pow(1-nz,3)*.22,sh=.64+.5*df,w=255*(sp+rim*Math.max(0,.4+ny*.6)),R=f.c[0]*(sh*1+.02)+w,G=f.c[1]*sh+w,Bb=f.c[2]*(sh*.96+.06)+w;
    const area=(B[0]-A[0])*(D[1]-A[1])-(B[1]-A[1])*(D[0]-A[0]);if(Math.abs(area)<1e-6)continue;const x0=Math.max(0,Math.floor(Math.min(A[0],B[0],D[0]))),x1=Math.min(W-1,Math.ceil(Math.max(A[0],B[0],D[0]))),y0=Math.max(0,Math.floor(Math.min(A[1],B[1],D[1]))),y1=Math.min(W-1,Math.ceil(Math.max(A[1],B[1],D[1])));
    for(let y=y0;y<=y1;y++)for(let x=x0;x<=x1;x++){const px=x+.5,py=y+.5,w1=((px-A[0])*(D[1]-A[1])-(py-A[1])*(D[0]-A[0]))/area,w2=((B[0]-A[0])*(py-A[1])-(B[1]-A[1])*(px-A[0]))/area;if(w1<-1e-3||w2<-1e-3||w1+w2>1.001)continue;const Z=A[2]+w1*(B[2]-A[2])+w2*(D[2]-A[2]),i=y*W+x;if(Z<=z[i])continue;z[i]=Z;al[i]=1;buf[i*3]=R;buf[i*3+1]=G;buf[i*3+2]=Bb}}}
  const out=new Uint8ClampedArray(size*size*4);for(let y=0;y<size;y++)for(let x=0;x<size;x++){let r=0,g=0,bb=0,n=0;for(let j=0;j<2;j++)for(let i=0;i<2;i++){const k=(y*2+j)*W+x*2+i;if(al[k]){n++;r+=Math.min(255,buf[k*3]);g+=Math.min(255,buf[k*3+1]);bb+=Math.min(255,buf[k*3+2])}}const o=(y*size+x)*4;if(bg){const m=4-n;out[o]=(r+bg[0]*m)/4;out[o+1]=(g+bg[1]*m)/4;out[o+2]=(bb+bg[2]*m)/4;out[o+3]=255}else if(n){out[o]=r/n;out[o+1]=g/n;out[o+2]=bb/n;out[o+3]=n*63.75}}
  return out}
 const CENTER={};
 function model(name){const m=(M[name]||M.star)();let r=0;for(const f of m)for(const v of f.p)r=Math.max(r,Math.hypot(v[0],v[1]*1.02,v[2]*.75));CENTER[name]=.93/Math.max(r,.6);return m}
 function strip(kind,arg,size){let mesh,av;if(kind==='a')av=arg;else mesh=model(arg);const frames=[];let A,B;if(av){A=face(av,false);B=face(av,true)}
  for(let k=0;k<N;k++){const s=-Math.cos(Math.PI*k/(N-1));
   if(av){const f=k===7||k===8?B:A,h=at(f.head,0,-.02+.02*Math.abs(s),0,.05*s,s*.42,s*.05,1.12);frames.push(raster(at(J(h,at(f.body,0,.16,0)),0,.1,0),size,.06,-.12,.9,[255,255,255]))}
   else frames.push(raster(mesh,size,.32,-.38+s*.36,CENTER[arg]))}
  return frames}
 /* ---------- fila de geração + regra CSS por figura ---------- */
 const done={},Q=[];let busy=false,sheetEl=null;
 const rule=(cls,url)=>{if(!sheetEl){sheetEl=document.createElement('style');document.head.appendChild(sheetEl)}try{sheetEl.sheet.insertRule('.'+cls+'{background-image:url('+url+')}',0)}catch(e){}};
 function pump(){const j=Q.shift();if(!j){busy=false;return}busy=true;try{const cv=document.createElement('canvas'),cx=cv.getContext&&cv.getContext('2d');if(cx&&cv.toBlob){cv.width=j.size*N;cv.height=j.size;strip(j.kind,j.arg,j.size).forEach((f,k)=>cx.putImageData(new ImageData(f,j.size,j.size),k*j.size,0));cv.toBlob(b=>b&&rule(j.cls,URL.createObjectURL(b)))}}catch(e){console.warn('poly',e)}setTimeout(pump,0)}
 const need=(cls,kind,arg,size)=>{if(done[cls])return;done[cls]=1;Q.push({cls,kind,arg,size});if(!busy){busy=true;setTimeout(pump,0)}};
 return{N,names:Object.keys(M),has:n=>!!M[n],M,avOf,hash,strip,need,STY,ACC:['','glasses','beard','steth'],SKIN,HAIR,SHIRT,IRIS,hx}})();
/* ícone 3D animado: parado até passar o mouse/focar o botão; "live" anima sempre */
const px=(name,size=24,live)=>{const big=size>44,cls='p3-'+(big?'b':'s')+'-'+name;P3.need(cls,'m',name,big?132:60);return raw('<i class="p3 '+cls+(live?' live':'')+'" style="--p:'+size+'px" aria-hidden="true"></i>')};
/* avatar de uma pessoa: foto/ilustração salva, visual escolhido ou sorteio estável a partir do identificador */
const avLook=(id,custom)=>Object.assign(P3.avOf('m3d-'+id),custom||{});
function avatar(id,name,size=40,custom,off){const c=custom||(typeof SOC!=='undefined'&&SOC.av&&SOC.av[id])||null,dot=off===undefined?'':'<b class="pres '+(off?'on':'')+'"></b>';
 if(c&&c.img)return raw('<span class="avx" style="--p:'+size+'px" title="'+esc(name||'')+'"><img alt="" src="'+esc(c.img)+'">'+dot+'</span>');
 const a=avLook(id,c),key=[a.skin,a.hair,a.shirt,a.iris,a.style,a.acc].join('_').replace(/[^\w]/g,'x'),big=size>64,cls='p3-a'+(big?'b':'')+'-'+key;P3.need(cls,'a',a,big?150:72);
 return raw('<span class="avx" style="--p:'+size+'px" title="'+esc(name||'')+'"><i class="p3 live '+cls+'"></i>'+dot+'</span>')}
/* figura que ilustra cada passo de resgate (apoio visual, não é anatomia) */
const STEP_ART=[[/endovasc|cateter/i,'shunt'],[/fístula|liqu[óo]r/i,'drop'],[/hematoma|hemorrag|sangra|laceraç/i,'gauze'],[/infecç/i,'pill'],[/nervo|déficit|eloquente/i,'brain'],[/dural incid/i,'patch'],[/aspira/i,'suction'],[/clipe|clipar|clipagem/i,'clip'],[/cautério|monopolar/i,'nobolt'],[/compress|hemost|tampona|balão/i,'gauze'],[/irriga|lavagem/i,'drop'],[/antibi|osmoterapia|selante/i,'pill'],[/sutura|reparo|fechamento/i,'needle'],[/enxerto|patch|peric|retalho|dura\b/i,'patch'],[/parafuso/i,'screw'],[/eletrodo|estimula/i,'electrode'],[/tc\b|imagem|fluoro|navega|tomogra/i,'scan'],[/paco2|press[ãó]|pressór|monitor/i,'gauge'],[/cabeça|posição|repouso/i,'bed'],[/obstru|deriva|segmento|ventric|sistema/i,'shunt'],[/avis|equipe|anestesia/i,'call'],[/retra|corredor|afast/i,'retract'],[/reabilita|orientar|recupera/i,'rehab'],[/mapeamento|limite|eloquente|ressec/i,'target'],[/plano|dissec|abertura|reabordagem|evacua|ligar|cirúrg|cisterna/i,'scalpel'],[/neurol|cérebro|cerebral/i,'brain'],[/confer|avalia|revis|checar|teste|identifi|reconhec|vigil/i,'eye'],[/veia|fluxo|ramo|seio/i,'drop'],[/tempo|seriad|precoce/i,'clock']];
const stepArt=(s,d='check')=>{const h=STEP_ART.find(([r])=>r.test(String(s)));return h?h[1]:d};
