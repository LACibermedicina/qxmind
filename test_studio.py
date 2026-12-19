#!/usr/bin/env python3
"""Avatares, presença, prévia de materiais, imagem de eventos (logomarca segura e IA), caixa de notificações e transcrição — contra o servidor real, com IA e site falsos."""
import base64, http.client, http.server, io, json, os, shutil, sqlite3, subprocess, sys, tempfile, threading, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "tests")); sys.path.insert(0, HERE)
import fakes, vsi_studio as VT
PORT = 18993; FAILS = 0
def ok(c, l, x=""):
    global FAILS
    print("  " + ("OK    " if c else "FALHA ") + l + (("  " + str(x)[:200]) if not c else ""))
    FAILS += 0 if c else 1
def call(m, p, b=None, s=None, raw=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=60); h = {}
    if s: h["Cookie"], h["X-CSRF-Token"] = s
    d = raw if raw is not None else json.dumps(b).encode() if b is not None else None
    if d is not None: h["Content-Type"] = "application/json" if raw is None else "application/octet-stream"
    c.request(m, p, d, h); r = c.getresponse(); body = r.read()
    return r.status, (json.loads(body) if body[:1] in b"{[" and "json" in (r.getheader("Content-Type") or "") else body), r
PNG = base64.b64decode(fakes.PNG)

print("== Busca segura de logomarca")
for u in ("http://127.0.0.1/x", "http://localhost/", "http://169.254.169.254/latest/meta-data", "http://10.0.0.5/", "http://[::1]/", "file:///etc/passwd", "http://user:pw@example.com/", "http://127.0.0.1:22/"):
    try: VT.safe_get(u, 1000, timeout=2); ok(False, "recusa " + u)
    except (ValueError, OSError) as e: ok(isinstance(e, ValueError), "recusa " + u, repr(e))
class Site(http.server.BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def do_GET(s):
        if s.path == "/vai": s.send_response(302); s.send_header("Location", "/pagina"); s.end_headers(); return
        b = b'<html><head><link rel="icon" href="/i.svg"><meta property="og:image" content="/og.png"></head><img class="site-logo" src="/logo.png"></html>' if s.path == "/pagina" else PNG if s.path.endswith(".png") else b"<svg onload=alert(1)>"
        s.send_response(200); s.send_header("Content-Length", str(len(b))); s.end_headers(); s.wfile.write(b)
web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=web.serve_forever, daemon=True).start(); W = "http://127.0.0.1:%d" % web.server_address[1]
VT.ALLOW_PRIVATE[0] = True
ok(VT.find_logo(W + "/vai") == PNG, "segue o redirecionamento e acha a logomarca da página")
ok(VT.find_logo(W + "/i.svg") is None, "SVG (que pode conter script) não é aceito como imagem")
VT.ALLOW_PRIVATE[0] = False

print("== Prévia de documentos")
tmp = tempfile.mkdtemp(prefix="stu_")
def zf(name, files):
    b = io.BytesIO(); z = zipfile.ZipFile(b, "w"); [z.writestr(k, v) for k, v in files.items()]; z.close(); p = os.path.join(tmp, name); open(p, "wb").write(b.getvalue()); return p, b.getvalue()
p, _ = zf("a.docx", {"word/document.xml": '<w:document><w:body><w:p><w:r><w:t>Primeiro &amp; único</w:t></w:r></w:p><w:p><w:r><w:t xml:space="preserve">Segundo</w:t></w:r></w:p></w:body></w:document>'})
ok(VT.doc_preview(p, ".docx")["pages"][0]["text"] == "Primeiro & único\nSegundo", "docx: parágrafos", VT.doc_preview(p, ".docx"))
pp, ppb = zf("a.pptx", {"ppt/slides/slide2.xml": "<a:p><a:t>Dois</a:t></a:p>", "ppt/slides/slide10.xml": "<a:p><a:t>Dez</a:t></a:p>", "ppt/slides/slide1.xml": "<a:p><a:t>Um</a:t></a:p><a:p><a:t>corpo</a:t></a:p>"})
ok([x["title"] for x in VT.doc_preview(pp, ".pptx")["pages"]] == ["Um", "Dois", "Dez"], "pptx: slides na ordem certa")
p, _ = zf("a.xlsx", {"xl/sharedStrings.xml": "<sst><si><t>Caso</t></si></sst>", "xl/worksheets/sheet1.xml": '<sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1"><v>12</v></c></row></sheetData>'})
ok(VT.doc_preview(p, ".xlsx")["rows"] == [["Caso", "12"]], "xlsx: primeira planilha")
open(os.path.join(tmp, "x.docx"), "wb").write(b"nao e zip"); ok(VT.doc_preview(os.path.join(tmp, "x.docx"), ".docx")["type"] == "none", "arquivo corrompido não derruba o servidor")

AI = fakes.AIFake(); data = os.path.join(tmp, "data"); spec = os.path.join(tmp, "i.json")
json.dump({"admin_name": "Admin", "admin_email": "admin@x.com", "admin_password": "senha-admin-forte-1", "base_url": "http://127.0.0.1:%d" % PORT}, open(spec, "w"))
env = dict(os.environ); [env.pop(k) for k in list(env) if k.startswith(("GEMINI", "GOOGLE_API", "OPENAI", "AI_INT", "SMTP", "AGORA", "ANTHROPIC", "POLLINATIONS"))]
srv = subprocess.Popen([sys.executable, os.path.join(HERE, "vsi_server.py"), "--port", str(PORT), "--data", data, "--unattended", spec], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, env=env, cwd=HERE)
def login(e, p):
    s, j, r = call("POST", "/api/auth/login", {"email": e, "password": p}); return r.getheader("Set-Cookie").split(";")[0], j["csrf"]
try:
    for _ in range(300):
        if os.path.exists(os.path.join(data, "INSTALL_REPORT.json")): break
        time.sleep(.3)
    A = login("admin@x.com", "senha-admin-forte-1")
    for n, e in (("Alice", "alice@x.com"), ("Bob", "bob@x.com"), ("Carla", "carla@x.com")): call("POST", "/api/admin/users", {"name": n, "email": e, "password": "senha-temp-123"}, A)
    U = {u["email"][:-6]: u["id"] for u in call("GET", "/api/admin/users", None, A)[1]["users"]}
    call("PUT", "/api/admin/users/%d" % U["alice"], {"learn_role": "author"}, A)
    L, B, C = login("alice@x.com", "senha-temp-123"), login("bob@x.com", "senha-temp-123"), login("carla@x.com", "senha-temp-123")

    print("== Avatares")
    ok(call("GET", "/api/social/avatars")[0] == 401, "exige login")
    s, j, _ = call("PUT", "/api/social/avatar", {"skin": 3, "hair": "#AABBCC", "style": "curly", "acc": "<x>", "shirt": 99, "file": "/etc/passwd"}, B)
    ok(j["avatar"] == {"skin": 3, "hair": "#aabbcc", "style": "curly"}, "só valores permitidos são gravados", j)
    ok(call("GET", "/api/social/avatars", None, L)[1]["avatars"][str(U["bob"])]["style"] == "curly", "os colegas veem o avatar escolhido")
    call("PUT", "/api/social/profile", {"headline": "R3"}, B); ok(str(U["bob"]) in call("GET", "/api/social/avatars", None, L)[1]["avatars"], "editar o perfil não apaga o avatar")
    s, j, _ = call("POST", "/api/social/avatar/ai", {"description": "x"}, B); ok(s == 503 and "avatar 3D" in j["error"], "sem IA cadastrada: mensagem clara e avatar 3D continua", (s, j))
    call("PUT", "/api/admin/integrations", {"values": {"GEMINI_API_KEY": "FAKE-G1", "GEMINI_BASE_URL": AI.base, "OPENAI_API_KEY": "FAKE-O1", "OPENAI_BASE_URL": AI.base + "/v1"}}, A)
    s, j, _ = call("POST", "/api/social/avatar/ai", {"description": "jaleco azul", "style": "bun"}, B); ok(s == 200 and j["provider"] == "gemini" and "file" not in j["avatar"], "ilustração por IA (sem expor o caminho do arquivo)", (s, j))
    s, b, r = call("GET", j["avatar"]["img"], None, L); ok(s == 200 and b == PNG and r.getheader("Content-Type") == "image/png", "imagem do avatar servida")

    print("== Presença")
    call("POST", "/api/social/connections", {"to": U["alice"]}, B); cid = call("GET", "/api/social/connections", None, L)[1]["incoming"][0]["id"]
    ok(call("GET", "/api/social/online", None, B)[1]["friends"] == [], "pedido pendente ainda não mostra presença")
    ok(call("GET", "/api/social/online", None, L)[1]["incoming"][0]["name"] == "Bob", "pedido recebido aparece no painel")
    call("POST", "/api/social/connections/%d/respond" % cid, {"action": "accept"}, L); call("GET", "/api/social/online", None, L)
    j = call("GET", "/api/social/online", None, B)[1]; ok(j["online"] == 1 and j["friends"][0]["name"] == "Alice" and j["friends"][0]["online"], "amigo online aparece", j)
    ok(call("GET", "/api/social/online", None, C)[1]["friends"] == [], "quem não é conexão não vê presença")

    print("== Materiais")
    mid = call("POST", "/api/social/materials", {"title": "Aula", "kind": "slides", "visibility": "connections"}, L)[1]["id"]; call("PUT", "/api/social/materials/%d/file?ext=pptx&name=a.pptx" % mid, None, L, ppb)
    ok(call("GET", "/api/social/materials/%d/preview" % mid, None, B)[1]["pages"][0]["title"] == "Um", "prévia dos slides para a conexão")
    ok(call("GET", "/api/social/materials/%d/preview" % mid, None, C)[0] == 404, "quem não pode ver o material não recebe a prévia")
    im = call("POST", "/api/social/materials", {"title": "Foto", "kind": "image", "visibility": "platform"}, L)[1]["id"]; call("PUT", "/api/social/materials/%d/file?ext=png&name=a.png" % im, None, L, PNG)
    call("GET", "/api/social/materials/%d/download?inline=1" % im, None, B); n0 = [m for m in call("GET", "/api/social/materials", None, B)[1]["materials"] if m["id"] == im][0]["downloads"]
    call("GET", "/api/social/materials/%d/download" % im, None, B); n1 = [m for m in call("GET", "/api/social/materials", None, B)[1]["materials"] if m["id"] == im][0]["downloads"]
    ok((n0, n1) == (0, 1), "abrir a prévia não conta como download", (n0, n1))

    print("== Notificações: novas, histórico, etiquetas e busca")
    call("POST", "/api/social/requests", {"to": U["alice"], "title": "Atlas de anatomia", "message": "para a aula de quinta"}, B)
    j = call("GET", "/api/social/inbox?group=materiais", None, L)[1]; it = j["items"][0]
    ok(it["request"]["status"] == "pending" and it["request"]["who"]["name"] == "Bob" and not it["request"]["mine"], "pedido de material vem com os dados para responder ali mesmo", it)
    ok(call("GET", "/api/social/inbox?q=atlas", None, L)[1]["items"] and not call("GET", "/api/social/inbox?q=inexistente", None, L)[1]["items"], "busca por palavra-chave")
    ok(j["groups"].get("rede") == 1, "contagem por etiqueta", j["groups"])
    call("POST", "/api/social/notifications/read", {"ids": [it["id"]]}, L)
    ok(all(x["id"] != it["id"] for x in call("GET", "/api/social/inbox", None, L)[1]["items"]) and any(x["id"] == it["id"] for x in call("GET", "/api/social/inbox?state=history", None, L)[1]["items"]), "lida sai das novas e vai para o histórico")
    call("POST", "/api/social/requests/%d/respond" % it["request"]["id"], {"action": "fulfill", "material_id": mid}, L)
    j = call("GET", "/api/social/inbox?group=materiais", None, B)[1]["items"][0]; ok(j["request"]["answer_material"] == mid and j["request"]["mine"], "quem pediu recebe o material na notificação")

    print("== Imagem dos eventos")
    t = time.time(); ev = call("POST", "/api/social/events", {"title": "Webinar", "kind": "webinar", "starts": t + 9e4, "ends": t + 93600, "visibility": "platform"}, L)[1]["id"]
    ok(call("GET", "/api/social/events/%d" % ev, None, B)[1]["event"]["image"] is None, "sem imagem: a interface usa o ícone 3D")
    ok(call("POST", "/api/social/events/%d/art" % ev, {"mode": "ai"}, B)[0] == 404, "só quem organiza muda a imagem")
    s, j, _ = call("POST", "/api/social/events/%d/art" % ev, {"mode": "auto", "url": W + "/pagina"}, L); ok(s == 200 and j["image"] is None, "endereço interno é ignorado (proteção SSRF) e mantém o ícone", j)
    AI.mode[("gemini", "FAKE-G1")] = "500"; s, j, _ = call("POST", "/api/social/events/%d/art" % ev, {"mode": "ai"}, L); ok(s == 200 and j["provider"] == "openai", "Gemini fora do ar: a ilustração sai pela OpenAI", (s, j)); AI.mode.clear()
    ok(call("GET", j["image"], None, B)[1] == PNG, "imagem servida aos participantes")
    ok(call("PUT", "/api/social/events/%d/image" % ev, None, L, b"<svg onload=alert(1)></svg>")[0] == 400, "envio que não é imagem é recusado")
    ok(call("PUT", "/api/social/events/%d/image" % ev, None, L, PNG)[1]["source"] == "upload", "envio de imagem própria")
    call("POST", "/api/social/events/%d/art" % ev, {"mode": "none"}, L); ok(call("GET", "/api/social/events/%d" % ev, None, B)[1]["event"]["image"] is None and len([f for f in os.listdir(os.path.join(data, "uploads", "social")) if f.startswith("ev")]) == 0, "voltar ao ícone apaga o arquivo")

    print("== Transcrição automática do áudio")
    vid = os.path.join(tmp, "v.mp4"); subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=160x90:duration=3", "-f", "lavfi", "-i", "sine=duration=3", "-shortest", vid], check=True)
    ok(call("GET", "/api/learn/transcribe", None, L)[1]["available"], "recurso disponível com chave cadastrada")
    call("PUT", "/api/learn/files/cteste1?ext=mp4", None, L, open(vid, "rb").read())
    ok(call("POST", "/api/learn/files/cteste1/transcribe", {}, L)[0] == 400, "sem autorização explícita o áudio não é enviado")
    ok(call("POST", "/api/learn/files/cteste1/transcribe", {"consent": True}, B)[0] == 404, "outro usuário não transcreve o vídeo")
    def run():
        call("POST", "/api/learn/files/cteste1/transcribe", {"consent": True}, L)
        for _ in range(100):
            j = call("GET", "/api/learn/files/cteste1/transcribe", None, L)[1]
            if j["state"] != "run": return j
            time.sleep(.2)
    j = run(); ok(j["state"] == "ok" and j["provider"] == "gemini" and j["lines"][0]["text"].startswith("Incisão") and j["lines"][1]["t"] == 2, "falas com o instante de cada uma", j)
    AI.mode[("gemini", "FAKE-G1")] = "403"; j = run(); ok(j["provider"] == "openai" and j["lines"][0]["t"] == 0, "contingência para a OpenAI", j); AI.mode.clear()
    ok(call("GET", "/api/learn/files/cteste1/transcribe", None, B)[0] == 404, "a transcrição só é lida por quem enviou")

    print("== Mapas de complicações e migração")
    call("PUT", "/api/learn/user", {"data": {"maps": {"m1": {"id": "m1", "nodes": []}}, "invasor": 1}}, B); j = call("GET", "/api/learn/state", None, B)[1]["user"]["data"]; ok("m1" in j["maps"] and "invasor" not in j, "mapas pessoais guardados na conta")
    db = sqlite3.connect(":memory:"); db.execute("CREATE TABLE profiles(user_id INTEGER)"); db.execute("CREATE TABLE social_events(id INTEGER)"); VT.migrate(db); VT.migrate(db)
    ok("avatar" in [r[1] for r in db.execute("PRAGMA table_info(profiles)")] and "image" in [r[1] for r in db.execute("PRAGMA table_info(social_events)")], "banco da versão 1.0 é atualizado sem perder dados")
finally:
    srv.terminate(); srv.wait(timeout=10); shutil.rmtree(tmp, ignore_errors=True)
print("\n" + ("TODOS OS TESTES PASSARAM" if not FAILS else "%d FALHA(S)" % FAILS)); sys.exit(1 if FAILS else 0)
