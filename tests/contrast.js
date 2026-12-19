() => { // contraste real (WCAG) de todo texto de botão, etiqueta e link-botão visível
 const P=c=>{const m=c.match(/[\d.]+/g);return m?[+m[0],+m[1],+m[2],m[3]==null?1:+m[3]]:[0,0,0,0]},mix=(a,b)=>[0,1,2].map(i=>a[i]*a[3]+b[i]*(1-a[3])).concat(1);
 const L=c=>{const f=v=>{v/=255;return v<=.03928?v/12.92:((v+.055)/1.055)**2.4};return .2126*f(c[0])+.7152*f(c[1])+.0722*f(c[2])};
 const bg=e=>{const st=[];for(let n=e;n;n=n.parentElement){const s=getComputedStyle(n),b=P(s.backgroundColor);if(b[3]>0)st.push(b);if(b[3]===1)break}let c=[255,255,255,1];while(st.length)c=mix(st.pop(),c);return c};
 const out=[];for(const e of document.querySelectorAll('button,.btn,.chip,.tag,.lv,.tab,.seg>*,.si,.dk,.nbt,.gtag,.cnt')){const r=e.getBoundingClientRect(),t=(e.innerText||'').trim();if(!t||!r.width||!r.height)continue;const s=getComputedStyle(e);if(s.visibility==='hidden'||e.disabled)continue;let o=1;for(let n=e;n;n=n.parentElement)o*=+getComputedStyle(n).opacity;const B=bg(e);let F=P(s.color);F[3]*=o;F=mix(F,B);const a=L(F),b=L(B),c=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);if(c<4.5)out.push(c.toFixed(2)+' '+(e.className||e.tagName)+' "'+t.slice(0,28)+'"')}
 return [...new Set(out)]}
