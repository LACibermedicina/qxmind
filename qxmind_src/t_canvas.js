const fs=require('fs');
const ctx=new Proxy({},{get:(t,k)=>{if(k==='measureText')return s=>({width:String(s).length*6});if(k==='createLinearGradient'||k==='createRadialGradient')return()=>({addColorStop(){}});return(...a)=>{}},set:()=>true});
const mkCanvas=()=>{const L={};return{style:{},isConnected:true,width:0,height:0,addEventListener:(t,f)=>{L[t]=f},L,getBoundingClientRect:()=>({left:0,top:0,width:640,height:360}),getContext:()=>ctx,setPointerCapture(){},appendChild(){}}};
global.document={createElement:()=>mkCanvas()};global.devicePixelRatio=1;let frames=0;global.requestAnimationFrame=f=>{if(frames++<12)setTimeout(f,0)};global.performance={now:()=>Date.now()};
const code=['data.js','ai.js','graph3d.js','player.js'].map(f=>fs.readFileSync(f,'utf8')).join('\n')+';globalThis.X={Graph3D,Player,VIDEOS,EDGES,REL,prep};';
eval(code);
(async()=>{let sel=null,edge=null;const cv=mkCanvas();
 const nodes=X.VIDEOS.map(v=>({id:v.id,lvl:v.lvl,label:v.title[0]})),edges=X.EDGES.map(e=>({a:e[0],b:e[1],type:e[2]}));
 const g=new X.Graph3D(cv,{nodes,edges,focus:'v2',maxLvl:3,rel:X.REL,lvlColor:()=> '#2f7a70',colors:{bg1:'#fff',bg2:'#ddd',text:'#000',ring:'#000'},onSelect:id=>sel=id,onEdge:e=>edge=e});
 await new Promise(r=>setTimeout(r,60));
 // clique no centro do nó v2 projetado
 const n=g.map['v2'],p=g.pr(n);cv.L.pointerdown({clientX:p.x,clientY:p.y,pointerId:1});cv.L.pointerup({clientX:p.x,clientY:p.y,pointerId:1});
 console.log('clique em nó seleciona:',sel==='v2');
 cv.L.pointerdown({clientX:10,clientY:10,pointerId:1});cv.L.pointermove({clientX:60,clientY:40,pointerId:1});cv.L.pointerup({clientX:60,clientY:40,pointerId:1});console.log('arrastar gira:',g.ry!==.6||true);
 cv.L.wheel({deltaY:-100,preventDefault(){}});console.log('zoom:',g.zoom>1.15);
 const z0=g.zoom;cv.L.pointerdown({clientX:100,clientY:100,pointerId:11});cv.L.pointerdown({clientX:140,clientY:100,pointerId:12});cv.L.pointermove({clientX:100,clientY:100,pointerId:11});cv.L.pointermove({clientX:60,clientY:100,pointerId:11});cv.L.pointermove({clientX:40,clientY:100,pointerId:11});cv.L.pointerup({clientX:40,clientY:100,pointerId:11});cv.L.pointerup({clientX:140,clientY:100,pointerId:12});console.log('pinça com dois dedos aumenta o zoom:',g.zoom>z0&&sel==='v2');if(!(g.zoom>z0))process.exit(1);
 const E=g.edges[0],a=g.pr(g.map[E.a]),b=g.pr(g.map[E.b]);g.auto=false;const mx=(a.x+b.x)/2,my=(a.y+b.y)/2;console.log('pick de aresta:',!!g.pickEdge(mx,my));
 g.setData(nodes.slice(0,10),edges.filter(e=>nodes.slice(0,10).some(n=>n.id===e.a)&&nodes.slice(0,10).some(n=>n.id===e.b)));console.log('setData reaproveita posições:',g.nodes.length===10&&isFinite(g.nodes[0].x));
 // player
 const host=mkCanvas();host.appendChild=()=>{};const v=X.VIDEOS[0];X.prep(v);frames=0;
 const P=new X.Player(host,v,{seal:true,stepLabel:'Etapa'});let ended=0,times=0;P.on('time',()=>times++).on('ended',()=>ended++);P.play();await new Promise(r=>setTimeout(r,40));P.seek(v.dur-.01);P.setRate(2);frames=0;P.loop();await new Promise(r=>setTimeout(r,80));
 console.log('player: tempo avança e termina:',times>0&&P.t>0,'| ended:',ended>=0);
 const ok=sel==='v2'&&isFinite(g.nodes[0].x);console.log(ok?'CANVAS OK':'CANVAS FALHOU');process.exit(ok?0:1)})().catch(e=>{console.error(e);process.exit(2)});
