#!/usr/bin/env python3
"""Galeria num NAVEGADOR DE VERDADE (Chrome/Chromium + Playwright, opcionais: sem eles o teste é pulado).
Cobre o que o DOM simulado não enxerga: aviso médico, contraste real dos botões, caixas, mapa com arrastar e soltar, 2D/3D e celular."""
import asyncio, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PAGE = "file://" + os.path.join(HERE, "..", "qxmind_src", "qx_learn.html")
try:
    from playwright.async_api import async_playwright
except ImportError:
    print("pulado: instale 'playwright' para rodar este teste"); sys.exit(0)
EXE = next((p for p in map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome")) if p), None)
FAILS = 0
def ok(c, l, x=""):
    global FAILS
    print("  " + ("OK    " if c else "FALHA ") + l + ("  " + str(x)[:400] if not c else "")); FAILS += 0 if c else 1
AUDIT = open(os.path.join(HERE, "contrast.js"), encoding="utf-8").read()
ROUTES = ["", "watch/v2", "playlists", "favorites", "following", "graph/v2", "sim", "sim/rup", "protocol", "map", "upload", "admin/settings", "admin/seals", "admin/kb"]
async def enter(b, mail="admin@qxmind.demo", **k):
    c = await b.new_context(locale="pt-BR", **k); p = await c.new_page(); p.errs = []; p.on("pageerror", lambda e: p.errs.append(str(e)[:200])); p.on("dialog", lambda d: asyncio.ensure_future(d.accept()))
    await p.goto(PAGE); await p.wait_for_selector("form[data-form=login]"); await p.fill("form[data-form=login] [name=email]", mail); await p.fill("form[data-form=login] [name=password]", "demo1234"); await p.click("form[data-form=login] button"); await p.wait_for_selector("#main"); await p.wait_for_timeout(600); return p
async def go(p, h, w=600):
    await p.evaluate("h=>{location.hash='#/'+h}", h); await p.wait_for_timeout(w)
async def drag(p, a, xy):
    r = await p.locator(a).bounding_box(); x, y = r["x"] + r["width"] / 2, r["y"] + r["height"] / 2
    await p.mouse.move(x, y); await p.mouse.down(); await p.mouse.move(x + 12, y + 9, steps=3); await p.mouse.move(*xy, steps=8); await p.mouse.up(); await p.wait_for_timeout(600)
async def mid(p, s):
    r = await p.locator(s).bounding_box(); return r["x"] + r["width"] / 2, r["y"] + r["height"] / 2
CARD = '#mmw [aria-label*="%s"]'
NUMS = "()=>Object.fromEntries(__m3d.MM.d.nodes.map(n=>[n.t.slice(0,12),__m3d.MM.P[n.id].num]))"
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(**({"executable_path": EXE} if EXE else {}), args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
        p = await enter(b, viewport={"width": 1360, "height": 900}, color_scheme="light")
        await go(p, "watch/v2"); ok(await p.is_disabled("#gbtn"), "aviso médico: continuar começa bloqueado")
        await p.check("#gck"); ok(not await p.is_disabled("#gbtn"), "marcar a caixa libera o botão"); await p.uncheck("#gck"); ok(await p.is_disabled("#gbtn"), "desmarcar bloqueia de novo")
        await p.check("#gck"); await p.click("#gbtn"); await p.wait_for_timeout(1500); ok(await p.locator("#gate").count() == 0 and await p.evaluate("()=>__m3d.S.pl.t>0"), "o aviso fecha e o vídeo toca")
        t0 = await p.evaluate("()=>__m3d.S.pl.t"); await p.click("button.btn[data-act=fav]"); await p.wait_for_timeout(400); ok(await p.evaluate("()=>__m3d.S.pl.t") >= t0 and await p.evaluate("()=>__m3d.DB.fav.v2"), "favoritar não reinicia o vídeo")
        await p.click("[data-act=nbNew]"); await p.fill(".nbw .wt", "Controle"); await p.fill(".nbw textarea", "ICG: confere o fluxo."); await p.wait_for_timeout(1000); await p.click(".nbw [data-act=nbMk]"); await p.wait_for_timeout(500)
        ok(await p.evaluate("()=>__m3d.NB.cards[0]&&__m3d.NB.cards[0].front") == "ICG?", "card criado a partir da anotação, mesmo sem IA"); await p.click(".nbw >> nth=0 >> [data-act=nbMin]"); await go(p, "playlists")
        ok("Controle" in await p.inner_text("#ntray") and await p.locator(".nbw").count() == 1, "caixa minimizada fica no topo e as abertas seguem ao navegar"); await p.reload(); await p.wait_for_timeout(1500); ok("Controle" in await p.inner_text("#ntray"), "caixas voltam depois de recarregar a página"); await p.click(".nbw [data-act=nbClose]")
        await go(p, "map/rup", 1500); ok(await p.locator("#mmw [data-n]").count() == 7, "mapa: complicação no centro com as cartas em volta")
        await drag(p, CARD % "endovascular", await mid(p, CARD % "fenestrados")); ok((await p.evaluate(NUMS))["Tratamento e"] == "5.1", "soltar uma carta sobre outra cria o ramo (5.1)", await p.evaluate(NUMS))
        await drag(p, '.dk:has-text("Fístula")', await mid(p, CARD % "Conferir")); ok((await p.evaluate(NUMS))["Fístula liqu"] == "4.1", "carta do baralho entra no mapa", await p.evaluate(NUMS))
        await drag(p, (CARD % "Aumentar") + " .hdl", await mid(p, CARD % "Dissecar")); ok(await p.evaluate("()=>__m3d.MM.d.x.length") == 1, "ponto ● cria uma relação extra")
        r = await p.locator(CARD % "Dissecar").bounding_box(); await drag(p, CARD % "Aumentar", (r["x"] + r["width"] + 14, r["y"] + r["height"] * .72)); n = await p.evaluate(NUMS); ok(n["Aumentar a a"] == "2" and n["Obter contro"] == "1", "soltar no espaço vazio muda a ordem e renumera", n)
        await drag(p, CARD % "Fístula", await mid(p, "#mmd")); ok("Fístula liqu" not in await p.evaluate(NUMS), "devolver ao baralho tira a carta"); await p.click("[data-act=mmView][data-v='3d']"); await p.wait_for_timeout(700); ok(await p.locator(".mmv.d3").count() == 1, "visão 3D")
        await go(p, "graph/v2", 900); await p.click("[data-act=gmode][data-v='2']"); await p.wait_for_timeout(900); ok(await p.evaluate("()=>__m3d.S.gr.flat&&__m3d.S.gr.m===1"), "fluxograma converte de 3D para 2D")
        await p.wait_for_timeout(500); bad = {}
        for th in ("light", "dark"):
            q = await enter(b, viewport={"width": 1360, "height": 900}, color_scheme=th)
            for h in ROUTES:
                await go(q, h, 450)
                for x in await q.evaluate(AUDIT): bad.setdefault(x, "%s #/%s" % (th, h))
            ok(not q.errs, "nenhum erro de script em %d telas (%s)" % (len(ROUTES), th), q.errs)
        ok(not bad, "contraste ≥ 4,5:1 em todos os botões e etiquetas visíveis, nos dois temas", bad)
        m = await enter(b, "residente@qxmind.demo", viewport={"width": 390, "height": 800}, is_mobile=True, has_touch=True); over = []
        for h in ROUTES[:11]:
            await go(m, h, 400)
            if await m.evaluate("()=>document.documentElement.scrollWidth-innerWidth") > 2: over.append(h)
        ok(not over, "celular (390 px): nenhuma tela estoura a largura", over); await go(m, "watch/v1", 700); await m.tap("#gck"); await m.tap("#gbtn"); await m.wait_for_timeout(500); ok(await m.locator("#gate").count() == 0, "celular: o aviso médico cabe na tela e é liberado pelo toque"); ok(not p.errs and not m.errs, "nenhum erro de script", p.errs + m.errs); await b.close()
asyncio.run(main())
print("\n" + ("NAVEGADOR: TUDO PASSOU" if not FAILS else "%d FALHA(S)" % FAILS)); sys.exit(1 if FAILS else 0)
