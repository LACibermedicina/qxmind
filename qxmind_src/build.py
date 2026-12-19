import json,os
HERE=os.path.dirname(os.path.abspath(__file__))
def r(f): return open(os.path.join(HERE,f),encoding='utf-8').read()
fav=r('favicon.svg')
css=r('style.css')
parts=['data.js','ai.js','graph3d.js','player.js','core.js','poly.js','i18n.js','app1.js','app2.js','social.js','studio.js','game.js','map.js','app3.js']
js='const FAV_SVG='+json.dumps(fav)+';\n'+'\n'.join(r(p) for p in parts)
assert '</script' not in js
favuri='data:image/svg+xml;utf8,'+__import__('urllib.parse').parse.quote(fav)
page=f'''<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>QXMind · Educação cirúrgica</title>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#2f7a70">
<link rel="icon" type="image/svg+xml" href="{favuri}">
<style>{css}</style></head><body><div id="app"></div>
<script>(()=>{{
{js}
}})();</script></body></html>'''
open(os.path.join(HERE,'qx_learn.html'),'w',encoding='utf-8').write(page)
open(os.path.join(HERE,'bundle.js'),'w',encoding='utf-8').write('(()=>{\n'+js+'\n})();')
print(len(page)//1024,'KB')

# ---- versão para o servidor (CSP exige scripts externos) + PWA ----
P=os.path.join(HERE,'..','static')+os.sep
open(P+'learn.js','w',encoding='utf-8').write(open(os.path.join(HERE,'bundle.js'),encoding='utf-8').read())
open(P+'learn.css','w',encoding='utf-8').write(css)
open(P+'learn.html','w',encoding='utf-8').write('''<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>QXMind · Educação cirúrgica</title>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#2f7a70"><meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="QXMind">
<link rel="manifest" href="/static/learn.webmanifest"><link rel="icon" type="image/svg+xml" href="/static/icons/icon.svg"><link rel="icon" type="image/png" sizes="32x32" href="/static/icons/favicon-32.png"><link rel="apple-touch-icon" href="/static/icons/apple-touch-180.png">
<link rel="stylesheet" href="/static/learn.css"></head><body><div id="app"></div><script src="/static/learn.js"></script><script src="/static/pwa.js"></script></body></html>''')
print('versão do servidor gerada')

# ---- app mobile (Capacitor): mesma galeria, local, com a integração nativa ----
W=os.path.join(HERE,'..','apps','mobile','www','index.html')
if os.path.isdir(os.path.dirname(W)):
    open(W,'w',encoding='utf-8').write(page.replace('</script></body></html>','</script><script src="native.js"></script></body></html>'))
    print('app mobile gerado')

# ---- pré-visualização em um arquivo só (servidor simulado em memória; não vai no pacote de instalação) ----
open(os.path.join(HERE,'qx_preview.html'),'w',encoding='utf-8').write(page.replace('<div id="app"></div>','<div id="app"></div>\n<script>'+r('preview_mock.js')+'</script>'))
