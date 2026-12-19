/* ===== Grafo 3D interativo (canvas 2D com projeção em perspectiva) ===== */
function layout3d(nodes,edges,iters=320,seed=7,plane=false){
 let s=seed;const rnd=()=>{s=(s*16807)%2147483647;return s/2147483647};
 nodes.forEach((n,i)=>{const u=rnd()*2-1,a=rnd()*6.283,r=Math.sqrt(1-u*u);n.x=130*r*Math.cos(a);n.y=130*u;n.z=plane?0:130*r*Math.sin(a);n.vx=n.vy=n.vz=0});
 const idx=Object.fromEntries(nodes.map((n,i)=>[n.id,i]));const E=edges.filter(e=>idx[e.a]!=null&&idx[e.b]!=null);
 for(let it=0;it<iters;it++){const cool=1-it/iters;
  for(let i=0;i<nodes.length;i++)for(let j=i+1;j<nodes.length;j++){const A=nodes[i],B=nodes[j];let dx=A.x-B.x,dy=A.y-B.y,dz=A.z-B.z,d2=dx*dx+dy*dy+dz*dz+.01,d=Math.sqrt(d2),f=(plane?9500:3600)/d2;dx/=d;dy/=d;dz/=d;A.vx+=dx*f;A.vy+=dy*f;A.vz+=dz*f;B.vx-=dx*f;B.vy-=dy*f;B.vz-=dz*f}
  for(const e of E){const A=nodes[idx[e.a]],B=nodes[idx[e.b]];let dx=B.x-A.x,dy=B.y-A.y,dz=B.z-A.z,d=Math.sqrt(dx*dx+dy*dy+dz*dz)+.01,f=.03*(d-95);dx/=d;dy/=d;dz/=d;A.vx+=dx*f;A.vy+=dy*f;A.vz+=dz*f;B.vx-=dx*f;B.vy-=dy*f;B.vz-=dz*f}
  for(const n of nodes){n.vx-=n.x*.012;n.vy-=n.y*.012;n.vz-=n.z*.012;n.x+=n.vx*.5*cool;n.y+=n.vy*.5*cool;n.z+=n.vz*.5*cool;n.vx*=.8;n.vy*=.8;n.vz*=.8}}
 return nodes}
function projectPoint(p,rx,ry,zoom,W,H){const cy=Math.cos(ry),sy=Math.sin(ry),cx=Math.cos(rx),sx=Math.sin(rx);
 let x=p.x*cy+p.z*sy,z=-p.x*sy+p.z*cy,y=p.y*cx-z*sx;z=p.y*sx+z*cx;const f=520/(520+z),sc=f*zoom;return{x:W/2+x*sc,y:H/2+y*sc,z,sc:f}}
function distSeg(px,py,ax,ay,bx,by){const dx=bx-ax,dy=by-ay,l=dx*dx+dy*dy||1;let t=((px-ax)*dx+(py-ay)*dy)/l;t=Math.max(0,Math.min(1,t));const x=ax+t*dx,y=ay+t*dy;return Math.hypot(px-x,py-y)}
class Graph3D{
 constructor(cv,o){this.cv=cv;this.o=o;this.rx=-.35;this.ry=.6;this.zoom=1.15;this.auto=true;this.sel=null;this.hover=null;this.selEdge=null;this.drag=null;this.t0=performance.now();this.alive=true;this.flat=!!o.flat;this.m=this.flat?1:0;this.px=0;this.py=0;this.nd=null;this.setData(o.nodes,o.edges);this.bind();this.resize();this.loop()}
 setData(nodes,edges){const old=Object.fromEntries((this.nodes||[]).map(n=>[n.id,n]));this.nodes=nodes.map(n=>({...n,...(old[n.id]?{x:old[n.id].x,y:old[n.id].y,z:old[n.id].z}:{})}));this.edges=edges.slice();const fresh=this.nodes.some(n=>n.x==null);if(fresh){this.nodes.forEach(n=>{if(n.x!=null)n._fix=1});layout3d(this.nodes.filter(n=>n.x==null||true),this.edges,260)}this.map=Object.fromEntries(this.nodes.map(n=>[n.id,n]));const q=this.nodes.map(n=>({id:n.id}));layout3d(q,this.edges,300,11,true);q.forEach(n=>{const k=this.map[n.id];k.x2=n.x;k.y2=n.y})}
 setFlat(f){this.flat=f;this.px=this.py=0}
 resize(){const r=this.cv.getBoundingClientRect(),d=Math.min(2,devicePixelRatio||1);this.W=r.width||600;this.H=r.height||420;this.cv.width=this.W*d;this.cv.height=this.H*d;this.d=d}
 bind(){const c=this.cv;let moved=0,pd=0;this.ptrs=new Map();
  c.addEventListener('pointerdown',e=>{this.ptrs.set(e.pointerId,{x:e.clientX,y:e.clientY});this.drag={x:e.clientX,y:e.clientY};moved=0;pd=0;this.auto=false;if(this.flat){const r=c.getBoundingClientRect();this.nd=this.pickNode(e.clientX-r.left,e.clientY-r.top)}c.setPointerCapture&&c.setPointerCapture(e.pointerId)});
  c.addEventListener('pointermove',e=>{const r=c.getBoundingClientRect(),mx=e.clientX-r.left,my=e.clientY-r.top;if(this.ptrs.has(e.pointerId))this.ptrs.set(e.pointerId,{x:e.clientX,y:e.clientY});
   if(this.ptrs.size>=2){const[p,q]=[...this.ptrs.values()],d=Math.hypot(p.x-q.x,p.y-q.y);if(pd)this.zoom=Math.max(.5,Math.min(3,this.zoom*d/pd));pd=d;moved+=10;return}
   if(this.drag){const dx=e.clientX-this.drag.x,dy=e.clientY-this.drag.y;moved+=Math.abs(dx)+Math.abs(dy);if(this.flat){const z=this.zoom*.82,t=this.nd;if(t){t.x2+=dx/z/1.25;t.y2+=dy/z;this.over=this.o.onConnect?this.nodes.find(n=>n!==t&&Math.hypot(this.pr(n).x-mx,this.pr(n).y-my)<this.rad(n,this.pr(n))+8):null}else{this.px+=dx/z/1.25;this.py+=dy/z}}else{this.ry+=dx*.008;this.rx+=dy*.008}this.drag={x:e.clientX,y:e.clientY}}else{this.hover=this.pickNode(mx,my);c.style.cursor=this.hover?'pointer':'grab'}});
  const up=e=>{const r=c.getBoundingClientRect(),mx=e.clientX-r.left,my=e.clientY-r.top,was=this.ptrs.size;this.ptrs.delete(e.pointerId);pd=0;if(this.ptrs.size)return;this.drag=null;const nd=this.nd,ov=this.over;this.nd=this.over=null;if(nd&&ov&&moved>8){nd.x2+=60;this.o.onConnect(nd.id,ov.id);return}if(moved<6&&was<2){const n=this.pickNode(mx,my);if(n){this.sel=n.id;this.selEdge=null;this.o.onSelect&&this.o.onSelect(n.id)}else{const ed=this.pickEdge(mx,my);if(ed){this.selEdge=ed;this.sel=null;this.o.onEdge&&this.o.onEdge(ed)}}}};
  c.addEventListener('pointerup',up);c.addEventListener('pointercancel',e=>{this.ptrs.delete(e.pointerId);this.drag=null});
  c.addEventListener('wheel',e=>{e.preventDefault();this.zoom=Math.max(.5,Math.min(3,this.zoom*(e.deltaY<0?1.1:.91)))},{passive:false});
  c.addEventListener('dblclick',()=>{this.auto=!this.auto})}
 pr(n){const p=projectPoint(n,this.rx,this.ry,this.zoom,this.W,this.H);if(!this.m)return p;const k=this.m,e=k*k*(3-2*k),z=this.zoom*.82,x=this.W/2+(n.x2+this.px)*z*1.25,y=this.H/2+(n.y2+this.py)*z;return{x:p.x+(x-p.x)*e,y:p.y+(y-p.y)*e,z:p.z*(1-e),sc:p.sc+(1-p.sc)*e}}
 rad(n,p){return(7+(n.lvl||1)*1.6)*p.sc*this.zoom}
 pickNode(mx,my){let best=null,bz=1e9;for(const n of this.nodes){const p=this.pr(n);if(Math.hypot(mx-p.x,my-p.y)<=Math.max(10,this.rad(n,p))+3&&p.z<bz){best=n;bz=p.z}}return best}
 pickEdge(mx,my){let best=null,bd=7;for(const e of this.edges){const A=this.map[e.a],B=this.map[e.b];if(!A||!B)continue;const a=this.pr(A),b=this.pr(B),d=distSeg(mx,my,a.x,a.y,b.x,b.y);if(d<bd){bd=d;best=e}}return best}
 loop(){if(!this.alive||!this.cv.isConnected){this.alive=false;return}if(this.auto&&!this.drag&&!this.flat)this.ry+=.003;const tg=this.flat?1:0;if(this.m!==tg)this.m=Math.abs(tg-this.m)<.04?tg:this.m+Math.sign(tg-this.m)*.04;this.draw();requestAnimationFrame(()=>this.loop())}
 draw(){const c=this.cv.getContext('2d'),W=this.W,H=this.H,d=this.d,o=this.o,col=o.colors;c.setTransform(d,0,0,d,0,0);c.clearRect(0,0,W,H);
  const g=c.createRadialGradient(W/2,H/2,20,W/2,H/2,Math.max(W,H)*.7);g.addColorStop(0,col.bg1);g.addColorStop(1,col.bg2);c.fillStyle=g;c.fillRect(0,0,W,H);
  const P={};this.nodes.forEach(n=>P[n.id]=this.pr(n));
  const maxLvl=o.maxLvl||5,dim=n=>n.lvl>maxLvl;
  for(const e of this.edges){const A=this.map[e.a],B=this.map[e.b];if(!A||!B)continue;const a=P[A.id],b=P[B.id],z=(a.z+b.z)/2,al=Math.max(.15,Math.min(.95,.8-z/500)),sel=this.selEdge&&this.selEdge.a===e.a&&this.selEdge.b===e.b&&this.selEdge.type===e.type;
   c.strokeStyle=o.rel[e.type].color;c.globalAlpha=sel?1:al*(dim(A)||dim(B)?.35:1);c.lineWidth=(sel?4:2)*Math.max(.6,(a.sc+b.sc)/2);c.beginPath();c.moveTo(a.x,a.y);c.lineTo(b.x,b.y);c.stroke();
   const ang=Math.atan2(b.y-a.y,b.x-a.x),rb=this.rad(B,b)+3,ax=b.x-Math.cos(ang)*rb,ay=b.y-Math.sin(ang)*rb,s=7*Math.max(.7,b.sc);c.fillStyle=o.rel[e.type].color;c.beginPath();c.moveTo(ax,ay);c.lineTo(ax-Math.cos(ang-.4)*s,ay-Math.sin(ang-.4)*s);c.lineTo(ax-Math.cos(ang+.4)*s,ay-Math.sin(ang+.4)*s);c.closePath();c.fill()}
  c.globalAlpha=1;const order=[...this.nodes].sort((a,b)=>P[b.id].z-P[a.id].z);
  for(const n of order){const p=P[n.id],r=this.rad(n,p),al=Math.max(.35,Math.min(1,.95-p.z/600))*(dim(n)?.35:1),on=n===this.over||n.id===this.sel||(this.hover&&n.id===this.hover.id)||n.id===o.focus;
   c.globalAlpha=al;c.fillStyle=o.lvlColor(n.lvl);c.beginPath();c.arc(p.x,p.y,r,0,6.283);c.fill();c.lineWidth=on?3:1.2;c.strokeStyle=on?col.ring:'rgba(255,255,255,.55)';c.stroke();
   if(n.id===o.focus){c.beginPath();c.arc(p.x,p.y,r+5,0,6.283);c.strokeStyle=col.ring;c.lineWidth=1.5;c.stroke()}
   c.globalAlpha=Math.min(1,al+.1);if(on||this.flat||p.z<40||this.nodes.length<10){c.fillStyle=col.text;c.font=(on?'700 ':'500 ')+Math.max(10,12*p.sc)+'px system-ui,sans-serif';c.textAlign='center';const t=n.label.length>26?n.label.slice(0,25)+'…':n.label;c.fillText(t,p.x,p.y+r+13*p.sc)}}
  c.globalAlpha=1}
 destroy(){this.alive=false}}
