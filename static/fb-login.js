/* QXMind — login pelo Firebase Authentication (SDK local em /static/vendor/firebase). O servidor confere o token e abre a sessão. */
window.QXFB=(function(){let ready=null;
const MSG={'auth/unauthorized-domain':'Este domínio não está autorizado no Firebase (Authentication → Settings → Authorized domains).','auth/operation-not-allowed':'Este provedor não está ativado no Firebase (Authentication → Sign-in method).','auth/account-exists-with-different-credential':'Este e-mail já entrou por outro provedor. Use o mesmo de antes.','auth/network-request-failed':'Sem conexão com o Firebase. Tente de novo.','auth/internal-error':'Falha ao falar com o Firebase. Confira apiKey e authDomain em Integrações e a conexão.','auth/invalid-api-key':'apiKey do Firebase inválida (Painel → Integrações).'};
function load(src){return new Promise((ok,no)=>{const s=document.createElement('script');s.src=src;s.onload=ok;s.onerror=()=>no(new Error('Não foi possível carregar o Firebase'));document.head.appendChild(s)})}
function init(cfg){if(!ready)ready=(async()=>{if(!window.firebase||!firebase.auth){await load('/static/vendor/firebase/firebase-app-compat.js');await load('/static/vendor/firebase/firebase-auth-compat.js')}const app=firebase.apps.length?firebase.app():firebase.initializeApp(cfg);const a=app.auth();try{await a.setPersistence(firebase.auth.Auth.Persistence.SESSION)}catch(e){}return a})();return ready}
function prov(id){const A=firebase.auth;let p;if(id==='google'){p=new A.GoogleAuthProvider();p.setCustomParameters({prompt:'select_account'})}else if(id==='apple'){p=new A.OAuthProvider('apple.com');p.addScope('email');p.addScope('name')}else if(id==='microsoft')p=new A.OAuthProvider('microsoft.com');else if(id==='github'){p=new A.GithubAuthProvider();p.addScope('user:email')}else throw new Error('Provedor desconhecido');return p}
function friendly(e){return new Error((e&&MSG[e.code])||(e&&e.message)||'Falha ao entrar')}
async function finish(a,next){const u=a.currentUser;if(!u)return false;const tok=await u.getIdToken(true);
 const r=await fetch('/api/auth/firebase',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({id_token:tok,next})});
 const j=await r.json().catch(()=>({}));try{await a.signOut()}catch(e){}if(!r.ok)throw new Error(j.error||('Erro '+r.status));location.href=j.next||'/';return true}
async function signIn(cfg,id,next){const a=await init(cfg);
 try{await a.signInWithPopup(prov(id))}catch(e){const c=e&&e.code;if(c==='auth/popup-blocked'||c==='auth/operation-not-supported-in-this-environment'){sessionStorage.setItem('qxfb',next);await a.signInWithRedirect(prov(id));return false}
  if(c==='auth/popup-closed-by-user'||c==='auth/cancelled-popup-request'||c==='auth/user-cancelled')return false;throw friendly(e)}
 return finish(a,next)}
async function resume(cfg){const next=sessionStorage.getItem('qxfb');if(!next)return false;sessionStorage.removeItem('qxfb');const a=await init(cfg);try{await a.getRedirectResult()}catch(e){throw friendly(e)}return finish(a,next)}
/* desenha os botões numa caixa e liga os cliques; show(msg) mostra erros na tela de login */
async function mount(box,next,label,show,cb){let j;try{j=await (await fetch('/api/auth/oauth/providers',{credentials:'same-origin'})).json()}catch(e){return}if(cb)try{cb(j)}catch(e){}
 const ico=id=>(j.icons||{})[id]?'<img class="sso-i" src="/static/brand/sso/'+id+'.svg" alt="" width="20" height="20">':'';const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 box.innerHTML=(j.providers||[]).map(p=>p.via==='firebase'?'<button type="button" class="sso-b sso-'+esc(p.id)+'" data-fb="'+esc(p.id)+'">'+ico(p.id)+'<span>'+esc(label)+' '+esc(p.name)+'</span></button>':'<a class="sso-b sso-'+esc(p.id)+'" href="/api/auth/oauth/'+esc(p.id)+'/start?next='+next+'">'+ico(p.id)+'<span>'+esc(label)+' '+esc(p.name)+'</span></a>').join('');
 if(!j.firebase)return;box.querySelectorAll('[data-fb]').forEach(b=>b.onclick=async()=>{b.disabled=true;show('');try{await signIn(j.firebase,b.dataset.fb,next)}catch(e){show(e.message)}finally{b.disabled=false}});
 try{await resume(j.firebase)}catch(e){show(e.message)}}
return{signIn,resume,mount}})();
