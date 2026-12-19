#!/usr/bin/env python3
"""Rede social: servidor real + provedores FALSOS (IA, SMTP). Perfis, conexões, comunidade, materiais, pedidos, anotações, cards,
IA com contingência, eventos com sala de vídeo (token Agora), lembretes, notificações, e-mail e moderação."""
import http.client, json, os, shutil, subprocess, sys, tempfile, time, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "tests"))
import fakes, vsi_video as VV
PORT = 18990; FAILS = 0; CERT = "b" * 32; APPID = "a" * 32
def ok(c, label, extra=""):
    global FAILS
    print(("  OK   " if c else "  FALHA ") + label + ("  " + str(extra) if extra != "" else "")); FAILS += (not c)
class Client:
    def __init__(s, port=PORT): s.ck, s.csrf, s.port = None, None, port
    def call(s, m, p, body=None, raw=None, hdr=None):
        c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=120); h = dict(hdr or {})
        if s.ck: h["Cookie"] = s.ck
        if s.csrf: h["X-CSRF-Token"] = s.csrf
        d = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        if d is not None: h["Content-Type"] = "application/octet-stream" if raw is not None else "application/json"; h["Content-Length"] = str(len(d))
        c.request(m, p, d, h); r = c.getresponse(); b = r.read(); sc = r.getheader("Set-Cookie")
        if sc and "Max-Age=0" not in sc: s.ck = sc.split(";")[0]
        try: return r.status, json.loads(b)
        except ValueError: return r.status, b
    def login(s, email, pw):
        st, j = s.call("POST", "/api/auth/login", {"email": email, "password": pw}); assert st == 200, j; s.csrf = j["csrf"]; return j["user"]
tmp = tempfile.mkdtemp(prefix="soc_"); data = os.path.join(tmp, "data"); spec = os.path.join(tmp, "i.json")
json.dump({"admin_name": "Admin", "admin_email": "admin@x.com", "admin_password": "senha-admin-forte-1", "base_url": "http://127.0.0.1:%d" % PORT}, open(spec, "w"))
env = dict(os.environ, VSI_SOCIAL_TICK="1"); [env.pop(k) for k in list(env) if k.startswith(("GEMINI", "OPENAI", "SMTP", "AGORA", "ANTHROPIC", "POLLINATIONS"))]
srv = subprocess.Popen([sys.executable, os.path.join(HERE, "vsi_server.py"), "--port", str(PORT), "--data", data, "--unattended", spec], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, cwd=HERE)
AI = fakes.AIFake(); SM = fakes.SMTPFake()
try:
    A = Client()
    for _ in range(300):
        try:
            if os.path.exists(os.path.join(data, "INSTALL_REPORT.json")): break
        except OSError: pass
        time.sleep(0.3)
    A.login("admin@x.com", "senha-admin-forte-1")
    U = {}
    for key, name, lr in (("alice", "Alice Autora", "author"), ("bob", "Bruno Residente", None), ("carol", "Carla Interna", None), ("dan", "Daniel Professor", "prof")):
        A.call("POST", "/api/admin/users", {"name": name, "email": key + "@x.com", "password": "senha-temp-123"})
    users = {u["email"]: u for u in A.call("GET", "/api/admin/users")[1]["users"]}
    C = {}
    for key, lr in (("alice", "author"), ("bob", None), ("carol", None), ("dan", "prof")):
        if lr: A.call("PUT", "/api/admin/users/%d" % users[key + "@x.com"]["id"], {"learn_role": lr})
        C[key] = Client(); C[key].login(key + "@x.com", "senha-temp-123"); U[key] = users[key + "@x.com"]["id"]
    al, bo, ca, da = C["alice"], C["bob"], C["carol"], C["dan"]
    print("== Integrações (administrador): cofre, teste de credenciais, e-mail e vídeo")
    ok(bo.call("GET", "/api/admin/integrations")[0] == 403, "só o administrador vê as integrações")
    s, j = A.call("GET", "/api/admin/integrations"); ok(s == 200 and not j["ai"]["any"] and not j["mail"]["configured"] and j["video"]["providers"] == ["jitsi"], "instalação nova: sem IA nem e-mail, vídeo só com a reserva Jitsi")
    s, j = bo.call("POST", "/api/social/ai/ask", {"question": "oi"}); ok(s == 503 and "credenciais" in j["error"], "IA sem credenciais → mensagem clara (503), sem tentar rede")
    VALS = {"GEMINI_API_KEY": "FAKE-G1-secreta-aaaa", "GEMINI_BASE_URL": AI.base, "OPENAI_API_KEY": "FAKE-O1-secreta-bbbb", "OPENAI_BASE_URL": AI.base + "/openai/v1", "POLLINATIONS_API_KEY": "sk_FAKEP-secreta-cccc",
            "POLLINATIONS_BASE_URL": AI.base + "/pollen/v1", "ANTHROPIC_API_KEY": "FAKE-C1-secreta-dddd", "ANTHROPIC_BASE_URL": AI.base, "SMTP_HOST": "127.0.0.1", "SMTP_PORT": str(SM.port), "SMTP_SECURE": "false",
            "SMTP_USER": "u@exemplo.com", "SMTP_PASS": "senha-do-teste", "MAIL_FROM": "QXMind <info@exemplo.com>", "AGORA_APP_ID": APPID, "AGORA_APP_CERTIFICATE": CERT}
    s, j = A.call("PUT", "/api/admin/integrations", {"values": VALS}); body = json.dumps(j)
    ok(s == 200 and j["ai"]["any"] and j["mail"]["configured"] and j["video"]["providers"] == ["agora", "jitsi"], "credenciais gravadas no cofre")
    ok(not any(v in body for v in ("FAKE-G1-secreta", "FAKE-O1-secreta", "sk_FAKEP-secreta", "FAKE-C1-secreta", "senha-do-teste", CERT)), "nenhum valor secreto volta pela API (só máscaras)")
    ok(oct(os.stat(os.path.join(data, "secrets.json")).st_mode & 0o777) == "0o600", "cofre com permissão 0600")
    AI.mode[("gemini", "FAKE-G1-secreta-aaaa")] = "500"
    s, j = A.call("POST", "/api/admin/integrations/test", {"target": "ai"}); by = {x["provider"]: x for x in j["ai"]}
    ok(by["gemini"]["ok"] is False and by["openai"]["ok"] and by["pollinations"]["ok"] and by["claude"]["ok"] and "FAKE-G1" not in json.dumps(j), "teste de credenciais: cada IA chamada de verdade; Gemini com falha, as outras ok")
    AI.mode.clear()
    s, j = A.call("POST", "/api/admin/integrations/test", {"target": "mail", "to": "destino@x.com"}); ok(j["mail"][0]["ok"] and j["mail_send"]["ok"] and any(m["To"] == "destino@x.com" for m in SM.inbox), "teste de e-mail: conecta, autentica e envia uma mensagem de verdade")
    s, j = A.call("POST", "/api/admin/integrations/test", {"target": "video"}); ok(all(x["ok"] for x in j["video"]) and "token" in j["video"][0]["detail"], "teste de vídeo: token Agora gerado e conferido; Jitsi como reserva")
    s, j = A.call("POST", "/api/admin/integrations/import", {"text": "# meu .env\nJITSI_DOMAIN=jitsi.exemplo.org\nDESCONHECIDA=1\nexport MAIL_FROM='Equipe <info@exemplo.com>'\n"}); ok(j["imported"] == ["JITSI_DOMAIN", "MAIL_FROM"], "importa um .env colado no painel (só nomes conhecidos)")
    A.call("PUT", "/api/admin/integrations", {"values": {"JITSI_DOMAIN": "", "MAIL_FROM": "QXMind <info@exemplo.com>"}})
    st, hd = 0, {}
    cn = http.client.HTTPConnection("127.0.0.1", PORT); cn.request("GET", "/"); rr = cn.getresponse(); csp = rr.getheader("Content-Security-Policy"); rr.read()
    pp = rr.getheader("Permissions-Policy"); ok("camera=(self" in pp and "microphone=(self" in pp and "geolocation=()" in pp and "camera=()" not in pp, "política de permissões libera câmera e microfone só para a plataforma e o domínio do Jitsi", pp)
    ok("download.agora.io" in csp and "*.agora.io" in csp and "meet.jit.si" in csp and "unsafe-eval" not in csp and "script-src 'self' https://cdnjs" in csp, "CSP libera só Agora e Jitsi para a videochamada (sem unsafe-eval)")

    print("== Perfis, pessoas e conexões")
    s, j = bo.call("GET", "/api/social/me"); ok(s == 200 and j["counts"]["unread"] == 0 and j["role"] == "other" and not j["can_create_events"] and j["ai"] and j["video"][0] == "agora", "painel: contadores, papel, IA e vídeo disponíveis")
    s, j = al.call("PUT", "/api/social/profile", {"headline": "Neurocirurgiã vascular", "specialty": "Neurocirurgia vascular", "institution": "Hospital Exemplo", "city": "São Paulo", "bio": "Ensino clipagem.", "interests": ["aneurisma", "pterional"], "visibility": "platform"}); ok(s == 200 and j["profile"]["specialty"] == "Neurocirurgia vascular", "perfil salvo")
    s, j = bo.call("GET", "/api/social/people?q=vascular"); ok([p["name"] for p in j["people"]] == ["Alice Autora"] and j["people"][0]["relation"] == "none", "busca de pessoas por especialidade")
    s, j = bo.call("POST", "/api/social/connections", {"to": U["alice"], "message": "Gostaria de aprender com você"}); ok(s == 200 and j["status"] == "pending", "pedido de conexão")
    ok(bo.call("POST", "/api/social/connections", {"to": U["alice"]})[0] == 409, "pedido repetido é recusado")
    s, j = al.call("GET", "/api/social/notifications"); n = [x for x in j["items"] if x["kind"] == "connection_request"]; ok(len(n) == 1 and "Bruno" in n[0]["title"] and j["unread"] == 1, "alice recebe a notificação do pedido")
    s, j = al.call("GET", "/api/social/connections"); cid = j["incoming"][0]["id"]; ok(j["incoming"][0]["name"] == "Bruno Residente", "pedido recebido listado")
    ok(ca.call("POST", "/api/social/connections/%d/respond" % cid, {"action": "accept"})[0] == 404, "outra pessoa não responde ao pedido")
    ok(al.call("POST", "/api/social/connections/%d/respond" % cid, {"action": "accept"})[0] == 200, "alice aceita")
    s, j = bo.call("GET", "/api/social/people/%d" % U["alice"]); ok(j["profile"]["relation"] == "connected" and j["connections"] == 1, "bruno vê a alice como conectada")
    ok(any(x["kind"] == "connection_accepted" for x in bo.call("GET", "/api/social/notifications")[1]["items"]), "bruno é avisado da aceitação")
    al.call("PUT", "/api/social/profile", {"headline": "x", "visibility": "private"}); ok(ca.call("GET", "/api/social/people/%d" % U["alice"])[0] == 404 and "Alice Autora" not in json.dumps(ca.call("GET", "/api/social/people")[1]), "perfil privado some do diretório e da página")
    al.call("PUT", "/api/social/profile", {"headline": "Neurocirurgiã vascular", "specialty": "Neurocirurgia vascular", "visibility": "connections"}); s, j = ca.call("GET", "/api/social/people/%d" % U["alice"]); ok(j["profile"].get("restricted") and "bio" not in j["profile"], "perfil só para conexões mostra apenas o nome")
    al.call("PUT", "/api/social/profile", {"headline": "Neurocirurgiã vascular", "specialty": "Neurocirurgia vascular", "visibility": "platform"})
    ca.call("POST", "/api/social/block", {"user": U["dan"]}); ok(da.call("POST", "/api/social/connections", {"to": U["carol"]})[0] == 403, "bloqueio impede pedido de conexão")
    ca.call("POST", "/api/social/block", {"user": U["dan"], "block": False})

    print("== Comunidade: dúvidas, solicitações, comentários, respostas aceitas e denúncias")
    s, j = bo.call("POST", "/api/social/posts", {"kind": "question", "title": "Como posicionar para pterional?", "body": "Cabeça a 30 graus?", "tags": ["pterional", "posicionamento"], "visibility": "platform"}); pid = j["id"]; ok(s == 200, "bruno publica uma dúvida")
    ok(bo.call("POST", "/api/social/posts", {"kind": "announcement", "title": "Aviso", "body": ""})[0] == 403, "só professor/autor/admin publica aviso")
    ok(bo.call("POST", "/api/social/posts", {"kind": "question", "title": "", "body": "x"})[0] == 400, "título obrigatório")
    ok(len(ca.call("GET", "/api/social/posts?kind=question")[1]["posts"]) == 1, "qualquer usuário vê dúvidas da plataforma")
    s, j = bo.call("POST", "/api/social/posts", {"kind": "share", "title": "Só para conexões", "body": "x", "visibility": "connections"}); pc = j["id"]
    ok(not any(p["id"] == pc for p in ca.call("GET", "/api/social/posts")[1]["posts"]) and any(p["id"] == pc for p in al.call("GET", "/api/social/posts")[1]["posts"]) and ca.call("GET", "/api/social/posts/%d" % pc)[0] == 404, "publicação 'só conexões' fica oculta de quem não é conectado")
    s, j = al.call("POST", "/api/social/posts/%d/comments" % pid, {"body": "Cabeça a 30° e rotação de 20° para o lado oposto."}); cm = j["id"]; ok(s == 200, "alice responde")
    ok(any(x["kind"] == "post_comment" for x in bo.call("GET", "/api/social/notifications")[1]["items"]), "autor da dúvida é avisado")
    ok(ca.call("POST", "/api/social/posts/%d/accept" % pid, {"comment_id": cm})[0] == 403, "só o autor aceita a resposta")
    ok(bo.call("POST", "/api/social/posts/%d/accept" % pid, {"comment_id": cm})[0] == 200, "bruno aceita a resposta")
    s, j = bo.call("GET", "/api/social/posts/%d" % pid); ok(j["post"]["status"] == "answered" and j["post"]["comments"][0]["accepted"], "dúvida marcada como respondida")
    ok(any(x["kind"] == "post_answered" for x in al.call("GET", "/api/social/notifications")[1]["items"]), "alice é avisada de que a resposta foi aceita")
    s, j = ca.call("POST", "/api/social/posts/%d/like" % pid); ok(j["liked"] and j["likes"] == 1 and not ca.call("POST", "/api/social/posts/%d/like" % pid)[1]["liked"], "curtir e descurtir")
    ok(ca.call("DELETE", "/api/social/posts/%d" % pid)[0] == 404, "outro usuário não apaga a publicação")
    kc = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)   # uma única conexão reutilizada (como o navegador)
    kc.request("POST", "/api/social/posts/%d/like" % pid, json.dumps({"x": "y" * 500}), {"Cookie": bo.ck, "X-CSRF-Token": bo.csrf, "Content-Type": "application/json"}); kc.getresponse().read()
    kc.request("POST", "/api/social/posts/%d/like" % pid, json.dumps({"x": "y" * 500}), {"Cookie": bo.ck, "Content-Type": "application/json"}); r403 = kc.getresponse(); r403.read()
    kc.request("GET", "/api/social/people", headers={"Cookie": bo.ck}); r2 = kc.getresponse(); b2 = r2.read()
    ok(r403.status == 403 and r2.status == 200 and b"people" in b2, "conexão reutilizada: corpo não lido (endpoint que o ignora ou recusado por CSRF) não corrompe a próxima requisição (antes dava erro 501)")
    bo.call("POST", "/api/social/posts/%d/like" % pid)   # desfaz a curtida extra do teste
    mm = al.call("POST", "/api/social/materials", {"title": "Teste keep-alive", "kind": "doc"})[1]["id"]; kc2 = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30); hh = {"Cookie": al.ck, "X-CSRF-Token": al.csrf, "Content-Type": "application/octet-stream"}
    kc2.request("PUT", "/api/social/materials/%d/file?ext=txt" % mm, b"conteudo" * 1000, hh); ru = kc2.getresponse(); ru.read()
    kc2.request("GET", "/api/social/materials", headers={"Cookie": al.ck}); rl = kc2.getresponse(); rl.read()
    ok(ru.status == 200 and rl.status == 200, "envio de arquivo seguido de outra requisição na mesma conexão (corpo totalmente lido não é lido de novo)")
    al.call("DELETE", "/api/social/materials/%d" % mm)
    ok(ca.call("POST", "/api/social/posts/%d/report" % pid, {"reason": "spam"})[0] == 200, "denúncia registrada")
    s, j = A.call("GET", "/api/admin/social/reports"); ok(len(j["reports"]) == 1 and j["reports"][0]["post"]["title"].startswith("Como posicionar"), "administrador vê a denúncia")
    ok(any(x["kind"] == "report_new" for x in A.call("GET", "/api/social/notifications")[1]["items"]), "administrador é notificado da denúncia")
    A.call("POST", "/api/admin/social/reports/%d" % j["reports"][0]["id"], {"action": "dismiss"})
    s, j = bo.call("POST", "/api/social/posts", {"kind": "request", "title": "Procuro atlas de anatomia da fissura silviana", "body": "Alguém tem?"}); rq = j["id"]
    ok(dan_ok := da.call("POST", "/api/social/posts/%d/comments" % rq, {"body": "Tenho um PDF, vou compartilhar."})[0] == 200, "solicitação pública recebe resposta")

    print("== Materiais e pedidos de material")
    s, j = al.call("POST", "/api/social/materials", {"title": "Aula de clipagem", "description": "Slides", "kind": "slides", "tags": ["clipagem"], "visibility": "platform"}); mid = j["id"]; ok(s == 200 and j["needs_file"], "material criado (aguardando arquivo)")
    PDF = b"%PDF-1.4 fake " + bytes(range(200)) * 50
    s, j = al.call("PUT", "/api/social/materials/%d/file?ext=pdf&name=Aula+clipagem" % mid, raw=PDF); ok(s == 200 and j["size"] == len(PDF) and len(j["sha256"]) == 64 and j["filename"].endswith(".pdf"), "arquivo enviado (SHA-256 e tamanho conferidos)")
    ok(al.call("PUT", "/api/social/materials/%d/file?ext=exe" % mid, raw=b"MZ")[0] == 400 and al.call("PUT", "/api/social/materials/%d/file?ext=html" % mid, raw=b"<script>")[0] == 400, "extensões perigosas (exe, html) são recusadas")
    ok(bo.call("PUT", "/api/social/materials/%d/file?ext=pdf" % mid, raw=b"x")[0] == 404, "só o dono envia arquivo")
    s, j = bo.call("GET", "/api/social/materials/%d/download" % mid); ok(s == 200 and j == PDF, "outro usuário baixa o material público")
    s, j = bo.call("GET", "/api/social/materials/%d/download" % mid, hdr={"Range": "bytes=0-9"}); ok(s == 206 and j == PDF[:10], "download com Range")
    ok(bo.call("GET", "/api/social/materials?q=clipagem")[1]["materials"][0]["downloads"] == 2, "contagem de downloads")
    ok(bo.call("POST", "/api/social/materials/%d/save" % mid)[1]["saved"] and len(bo.call("GET", "/api/social/materials?saved=1")[1]["materials"]) == 1, "salvar na lista de estudo")
    s, j = al.call("POST", "/api/social/materials", {"title": "Interno", "kind": "doc", "visibility": "private"}); priv = j["id"]; al.call("PUT", "/api/social/materials/%d/file?ext=txt" % priv, raw=b"segredo")
    ok(bo.call("GET", "/api/social/materials/%d/download" % priv)[0] == 404 and priv not in [m["id"] for m in bo.call("GET", "/api/social/materials")[1]["materials"]], "material privado: invisível para os outros")
    s, j = al.call("POST", "/api/social/materials", {"title": "Só conexões", "kind": "doc", "visibility": "connections"}); con = j["id"]; al.call("PUT", "/api/social/materials/%d/file?ext=txt" % con, raw=b"conexoes")
    ok(bo.call("GET", "/api/social/materials/%d/download" % con)[0] == 200 and ca.call("GET", "/api/social/materials/%d/download" % con)[0] == 404, "material 'só conexões': conectado baixa, outro não")
    ok(al.call("POST", "/api/social/materials", {"title": "Link ruim", "kind": "link", "url": "javascript:alert(1)"})[0] == 400, "link com esquema perigoso é recusado")
    s, j = al.call("POST", "/api/social/materials", {"title": "Diretrizes", "kind": "link", "url": "https://exemplo.org/diretrizes"}); ok(s == 200 and not j["needs_file"], "material do tipo link")
    s, j = ca.call("POST", "/api/social/requests", {"to": U["alice"], "material_id": con, "message": "Posso receber?"}); rid = j["id"]; ok(s == 200, "carla pede o material restrito da alice")
    ok(any(x["kind"] == "material_request" for x in al.call("GET", "/api/social/notifications")[1]["items"]), "alice é notificada do pedido")
    ok(al.call("POST", "/api/social/requests/%d/respond" % rid, {"action": "fulfill", "material_id": con, "message": "Aqui está"})[0] == 200, "alice atende o pedido anexando o material")
    ok(ca.call("GET", "/api/social/materials/%d/download" % con)[0] == 200, "a solicitante passa a poder baixar esse material (sem ampliar a visibilidade dele)")
    ok(ca.call("GET", "/api/social/materials/%d/download" % priv)[0] == 404 and any(x["kind"] == "request_response" for x in ca.call("GET", "/api/social/notifications")[1]["items"]), "outros materiais continuam restritos; carla foi avisada")
    ok(bo.call("DELETE", "/api/social/materials/%d" % mid)[0] == 404 and al.call("DELETE", "/api/social/materials/%d" % mid)[0] == 200 and bo.call("GET", "/api/social/materials/%d/download" % mid)[0] == 404, "só o dono apaga (arquivo removido)")

    print("== Anotações, cards de estudo (repetição espaçada) e IA com contingência")
    s, j = bo.call("POST", "/api/social/notes", {"title": "Fissura silviana", "body": "Separa o lobo temporal do frontal. A artéria cerebral média corre na fissura.", "tags": ["anatomia"], "video_id": "v1", "t": 95}); nid = j["id"]; ok(s == 200, "anotação criada (ligada ao vídeo e ao instante)")
    ok(bo.call("PUT", "/api/social/notes/%d" % nid, {"title": "Fissura silviana", "body": "texto novo", "pinned": True, "color": "yellow"})[0] == 200 and bo.call("GET", "/api/social/notes?q=novo")[1]["notes"][0]["pinned"], "editar, fixar e buscar")
    ok(ca.call("PUT", "/api/social/notes/%d" % nid, {"body": "x"})[0] == 404 and ca.call("DELETE", "/api/social/notes/%d" % nid)[0] == 404 and ca.call("GET", "/api/social/notes")[1]["notes"] == [], "anotações são privadas de cada usuário")
    bo.call("PUT", "/api/social/notes/%d" % nid, {"title": "Fissura silviana", "body": "Separa o lobo temporal do frontal. A artéria cerebral média corre na fissura."})
    s, j = bo.call("POST", "/api/social/ai/summarize", {"note_id": nid}); ok(s == 200 and j["summary"] and j["key_points"] and j["provider"] == "gemini", "IA resume a anotação (Gemini primeiro)")
    AI.mode[("gemini", "FAKE-G1-secreta-aaaa")] = "500"
    s, j = bo.call("POST", "/api/social/ai/ask", {"question": "O que é a fissura silviana?"}); ok(s == 200 and j["provider"] == "openai" and "disclaimer" in j, "Gemini fora → OpenAI responde (contingência), com aviso de conteúdo gerado por IA")
    AI.mode[("openai", "FAKE-O1-secreta-bbbb")] = "500"; AI.mode[("pollinations", "sk_FAKEP-secreta-cccc")] = "500"
    s, j = bo.call("POST", "/api/social/ai/ask", {"question": "outra pergunta"}); ok(s == 200 and j["provider"] == "claude", "Gemini, OpenAI e Pollinations fora → Claude (última contingência)")
    AI.mode[("claude", "FAKE-C1-secreta-dddd")] = "500"; s, j = bo.call("POST", "/api/social/ai/ask", {"question": "mais uma"}); ok(s == 503 and "FAKE" not in json.dumps(j), "todos fora → 503 amigável, sem vazar chaves")
    AI.mode.clear()
    s, j = bo.call("POST", "/api/social/decks", {"name": "Neuroanatomia"}); deck = j["id"]
    s, j = bo.call("POST", "/api/social/ai/flashcards", {"note_id": nid, "n": 5, "save": True, "deck_id": deck}); ok(s == 200 and len(j["cards"]) == 2 and len(j["ids"]) == 2, "IA gera flashcards a partir da anotação e salva no baralho", "" if s == 200 else str((s, j))[:200])
    s, j = bo.call("GET", "/api/social/cards?deck=%d&due=1" % deck); cards = j["cards"]; ok(len(cards) == 2 and all(c["source"] == "ai" for c in cards), "cards novos já vencem para revisão")
    cid1 = cards[0]["id"]; t0 = time.time()
    s, j = bo.call("POST", "/api/social/cards/%d/review" % cid1, {"grade": "good"}); ok(j["box"] == 2 and 0.9 * 86400 < j["due"] - t0 < 1.1 * 86400, "acertou → caixa 2, volta em ~1 dia")
    s, j = bo.call("POST", "/api/social/cards/%d/review" % cid1, {"grade": "easy"}); ok(j["box"] == 4 and 6.5 * 86400 < j["due"] - t0 < 7.5 * 86400, "muito fácil → sobe 2 caixas (7 dias)")
    s, j = bo.call("POST", "/api/social/cards/%d/review" % cid1, {"grade": "again"}); ok(j["box"] == 1 and j["due"] - t0 < 700, "errou → volta à caixa 1 (10 min)")
    ok(len(bo.call("GET", "/api/social/cards?deck=%d&due=1" % deck)[1]["cards"]) == 1 and bo.call("POST", "/api/social/cards/%d/review" % cid1, {"grade": "x"})[0] == 400, "revisão validada (o card errado só volta em 10 min; o outro segue pendente)")
    ok(ca.call("POST", "/api/social/cards/%d/review" % cid1, {"grade": "good"})[0] == 404, "cards são privados")
    s, j = bo.call("GET", "/api/social/decks"); ok(j["decks"][0]["cards"] == 2 and j["decks"][0]["due"] == 1, "baralhos com contagem de cards e pendências")
    s, j = bo.call("POST", "/api/social/posts/%d/ai-draft" % pid); ok(s == 200 and j["draft"] and "revise" in j["disclaimer"].lower(), "rascunho de resposta por IA (não é publicado sozinho)")
    s, j = A.call("GET", "/api/admin/integrations"); ok(next(p for p in j["ai"]["providers"] if p["provider"] == "gemini")["err"] >= 1, "painel mostra falhas e uso por provedor")

    print("== Eventos, inscrição, aprovação, sala de vídeo e lembretes")
    now = time.time()
    ok(bo.call("POST", "/api/social/events", {"title": "X", "starts": now + 7200, "ends": now + 10800})[0] == 403, "só professor/autor/admin organiza eventos")
    s, j = al.call("POST", "/api/social/events", {"title": "Webinar: clipagem de aneurismas", "description": "Passo a passo", "kind": "webinar", "starts": now + 7200, "ends": now + 10800, "approval": True, "tags": ["clipagem"]}); web = j.get("id"); ok(s == 200, "alice cria um webinar com aprovação de participantes", "" if s == 200 else str(j))
    ok(al.call("POST", "/api/social/events", {"title": "Y", "starts": now + 10, "ends": now + 5, "kind": "webinar"})[0] == 400 and al.call("POST", "/api/social/events", {"title": "Y", "starts": now + 10, "ends": now + 100000, "kind": "webinar"})[0] == 400, "datas incoerentes e duração acima de 12 h são recusadas")
    s, j = bo.call("POST", "/api/social/events/%d/register" % web); ok(j["status"] == "requested", "bruno pede para participar (aguarda aprovação)")
    ok(any(x["kind"] == "event_requested" for x in al.call("GET", "/api/social/notifications")[1]["items"]), "organizadora é notificada")
    ok(bo.call("POST", "/api/social/events/%d/members/%d" % (web, U["bob"]), {"action": "approve"})[0] == 403, "participante não se aprova sozinho")
    ok(al.call("POST", "/api/social/events/%d/members/%d" % (web, U["bob"]), {"action": "approve"})[0] == 200, "alice aprova")
    ok(any(x["kind"] == "event_approved" for x in bo.call("GET", "/api/social/notifications")[1]["items"]), "bruno é notificado da aprovação")
    s, j = bo.call("POST", "/api/social/events/%d/join" % web, {}); ok(s == 403 and "abre" in j["error"], "antes do horário a sala não abre", j.get("error"))
    s, j = al.call("GET", "/api/social/events/%d" % web); ok(s == 200 and any(m["name"] == "Bruno Residente" and m["status"] == "approved" for m in j["members"]), "organizadora vê a lista de participantes; outros não")
    ok("members" not in bo.call("GET", "/api/social/events/%d" % web)[1], "participante não vê a lista completa")
    # evento já na janela de entrada, com vagas limitadas
    s, j = al.call("POST", "/api/social/events", {"title": "Treinamento: posicionamento", "kind": "treinamento", "starts": now + 300, "ends": now + 4000, "capacity": 1}); tr = j["id"]
    ok(bo.call("POST", "/api/social/events/%d/register" % tr)[1]["status"] == "approved" and ca.call("POST", "/api/social/events/%d/register" % tr)[1]["status"] == "waitlist", "capacidade 1: bruno entra, carla vai para a lista de espera")
    s, j = bo.call("POST", "/api/social/events/%d/join" % tr, {}); info = VV.parse_token(j["token"], CERT) if s == 200 else {}
    ok(s == 200 and j["provider"] == "agora" and j["role"] == "subscriber" and info.get("channel") == j["channel"] and set(info["privileges"]) == {1} and CERT not in json.dumps(j) and j["appId"] == APPID, "bruno entra como espectador: token Agora válido só para entrar; o certificado não vai ao navegador")
    s, j2 = al.call("POST", "/api/social/events/%d/join" % tr, {}); inf2 = VV.parse_token(j2["token"], CERT); ok(s == 200 and j2["role"] == "publisher" and set(inf2["privileges"]) == {1, 2, 3, 4} and j2["channel"] == j["channel"] and j2["uid"] != j["uid"], "alice entra como transmissora (áudio/vídeo/dados), na mesma sala")
    ok(al.call("GET", "/api/social/events/%d" % tr)[1]["event"]["status"] == "live", "evento passa a 'ao vivo' quando a organizadora entra")
    s, j = ca.call("POST", "/api/social/events/%d/join" % tr, {}); ok(s == 403 and "aprovado" in j["error"], "quem está na lista de espera não entra na sala")
    s, j = bo.call("POST", "/api/social/events/%d/join" % tr, {"provider": "jitsi"}); ok(s == 200 and j["provider"] == "jitsi" and j["room"] == j2["channel"], "contingência manual para Jitsi (mesma sala)")
    bo.call("DELETE", "/api/social/events/%d/register" % tr)
    ok(ca.call("GET", "/api/social/events/%d" % tr)[1]["event"]["my"]["status"] == "approved" and any(x["kind"] == "event_waitlist" for x in ca.call("GET", "/api/social/notifications")[1]["items"]), "bruno cancela → carla sobe da lista de espera e é notificada")
    s, j = bo.call("POST", "/api/social/events/%d/messages" % tr, {"body": "Olá"}); ok(s == 403, "quem cancelou não participa do chat")
    # cirurgia ao vivo
    ok(al.call("POST", "/api/social/events", {"title": "Cirurgia ao vivo", "kind": "cirurgia_ao_vivo", "starts": now + 300, "ends": now + 3600})[0] == 400, "cirurgia ao vivo exige confirmar o consentimento do paciente")
    s, j = al.call("POST", "/api/social/events", {"title": "Cirurgia ao vivo: clipagem", "kind": "cirurgia_ao_vivo", "consent": True, "starts": now + 300, "ends": now + 3600}); lv = j["id"]
    bo.call("POST", "/api/social/events/%d/register" % lv)
    s, j = bo.call("POST", "/api/social/events/%d/join" % lv, {}); ok(s == 409 and "privacidade" in j["error"], "espectador precisa aceitar o aviso de privacidade")
    s, j = bo.call("POST", "/api/social/events/%d/join" % lv, {"ack": True}); ok(s == 200 and "pacientes" in j["notice"], "com o aceite, entra; o aviso de privacidade acompanha a sala")
    time.sleep(1.3); bo.call("POST", "/api/social/events/%d/presence" % lv)
    s, j = bo.call("POST", "/api/social/events/%d/messages" % lv, {"body": "Qual o ângulo do clipe?", "kind": "question"}); ok(s == 200, "pergunta durante a transmissão")
    al.call("POST", "/api/social/events/%d/messages" % lv, {"body": "Bem-vindos"})
    s, j = al.call("GET", "/api/social/events/%d/messages" % lv); ok([m["kind"] for m in j["messages"]] == ["question", "chat"] and j["messages"][0]["user"]["name"] == "Bruno Residente", "chat e perguntas visíveis para quem participa")
    last = j["messages"][0]["id"]; ok(len(bo.call("GET", "/api/social/events/%d/messages?after=%d" % (lv, last))[1]["messages"]) == 1, "leitura incremental do chat (?after=)")
    ok(dan_ := da.call("GET", "/api/social/events/%d/messages" % lv)[0] == 403, "quem não está inscrito não lê o chat")
    s, j = al.call("GET", "/api/social/events/%d/attendance" % lv); ok(s == 200 and next(a for a in j["attendance"] if a["name"] == "Bruno Residente")["minutes"] > 0 and bo.call("GET", "/api/social/events/%d/attendance" % lv)[0] == 403, "frequência por minutos para o organizador")
    s, j = al.call("POST", "/api/social/events", {"title": "Reunião fechada", "kind": "discussao", "visibility": "invite", "starts": now + 7200, "ends": now + 9000}); inv = j["id"]
    ok(ca.call("GET", "/api/social/events/%d" % inv)[0] == 404 and ca.call("POST", "/api/social/events/%d/register" % inv)[0] == 404, "evento só por convite fica invisível")
    al.call("POST", "/api/social/events/%d/invite" % inv, {"user": U["carol"], "role": "speaker"}); ok(ca.call("GET", "/api/social/events/%d" % inv)[1]["event"]["my"]["role"] == "speaker" and any(x["kind"] == "event_invite" for x in ca.call("GET", "/api/social/notifications")[1]["items"]), "convite: carla passa a ver, como palestrante, e é notificada")
    ok(al.call("PUT", "/api/social/events/%d" % web, {"title": "Webinar: clipagem de aneurismas", "kind": "webinar", "starts": now + 9000, "ends": now + 12600, "approval": True})[0] == 200 and any("reagendado" in x["title"] for x in bo.call("GET", "/api/social/notifications")[1]["items"]), "reagendar avisa os aprovados")
    ok(al.call("POST", "/api/social/events/%d/cancel" % web)[0] == 200 and any(x["kind"] == "event_cancelled" for x in bo.call("GET", "/api/social/notifications")[1]["items"]), "cancelar avisa os participantes")
    ok(bo.call("POST", "/api/social/events/%d/join" % web, {})[0] == 403, "evento cancelado não abre sala")
    s, j = bo.call("GET", "/api/social/events?when=upcoming"); ok(web not in [e["id"] for e in j["events"]] and tr in [e["id"] for e in j["events"]], "lista de próximos eventos")
    # lembretes automáticos (laço de fundo, 1 s nos testes)
    s, j = al.call("POST", "/api/social/events", {"title": "Aula em 50 minutos", "kind": "treinamento", "starts": now + 3000, "ends": now + 6000}); rem = j["id"]
    bo.call("POST", "/api/social/events/%d/register" % rem)
    s, j = al.call("POST", "/api/social/events", {"title": "Aula amanhã", "kind": "treinamento", "starts": now + 43200, "ends": now + 46000}); rem24 = j["id"]; bo.call("POST", "/api/social/events/%d/register" % rem24)
    got = []
    for _ in range(20):
        got = [x["title"] for x in bo.call("GET", "/api/social/notifications")[1]["items"] if x["kind"] == "event_reminder"]
        if any("Em 1 hora" in t for t in got) and any("Amanhã" in t for t in got): break
        time.sleep(0.5)
    ok(any("Em 1 hora: Aula em 50" in t for t in got) and any("Amanhã: Aula amanhã" in t for t in got), "lembretes automáticos de 1 hora e de 24 horas")
    n1 = len([x for x in bo.call("GET", "/api/social/notifications")[1]["items"] if x["kind"] == "event_reminder"]); time.sleep(2.5)
    ok(len([x for x in bo.call("GET", "/api/social/notifications")[1]["items"] if x["kind"] == "event_reminder"]) == n1, "cada lembrete é enviado uma única vez")

    print("== Notificações internas e e-mail")
    s, j = bo.call("GET", "/api/social/notifications?unread=1"); un = j["unread"]; ok(un > 3 and all(not x["read"] for x in j["items"]), "notificações não lidas")
    ids = [x["id"] for x in j["items"][:2]]; s, j = bo.call("POST", "/api/social/notifications/read", {"ids": ids}); ok(j["unread"] == un - 2, "marcar como lidas")
    ok(ca.call("POST", "/api/social/notifications/read", {"ids": [ids[0]]})[1]["unread"] >= 0 and bo.call("GET", "/api/social/me")[1]["counts"]["unread"] == un - 2, "ninguém marca notificação alheia")
    ok(bo.call("POST", "/api/social/notifications/read", {"all": True})[1]["unread"] == 0, "marcar tudo como lido")
    for _ in range(30):
        subj = [m["Subject"] for m in SM.inbox if m["To"] == "alice@x.com"]
        if any("quer se conectar" in x for x in subj): break
        time.sleep(0.4)
    ok(any("quer se conectar" in x for x in subj), "e-mail de pedido de conexão entregue (SMTP falso)", subj[:1])
    mm = next(m for m in SM.inbox if m["To"] == "alice@x.com" and "quer se conectar" in m["Subject"]); ok(mm["From"] == "QXMind <info@exemplo.com>" and "learn.html" in mm.get_body(("plain",)).get_content(), "e-mail com remetente configurado e link para a plataforma")
    q0 = lambda: (lambda q: q["sent"] + q["pending"] + q["failed"])(A.call("GET", "/api/admin/integrations")[1]["mail"]["queue"])
    bo.call("PUT", "/api/social/profile", {"visibility": "platform", "notif_prefs": {"event_approved": {"email": False}}})
    s, j = al.call("POST", "/api/social/events", {"title": "Evento com aprovação", "kind": "webinar", "starts": now + 20000, "ends": now + 23000, "approval": True}); ev = j["id"]
    bo.call("POST", "/api/social/events/%d/register" % ev); ca.call("POST", "/api/social/events/%d/register" % ev)
    base = q0(); al.call("POST", "/api/social/events/%d/members/%d" % (ev, U["bob"]), {"action": "approve"}); ok(q0() == base, "preferência do usuário: bruno desligou o e-mail de aprovação → só notificação interna")
    al.call("POST", "/api/social/events/%d/members/%d" % (ev, U["carol"]), {"action": "approve"}); ok(q0() == base + 1, "carla manteve o padrão → e-mail enfileirado")

    print("== Moderação, certificado e backup")
    s, j = A.call("GET", "/api/admin/selftest?full=0"); g = {i["id"]: i for i in j["results"] if i["group"] == "Integrações"}
    ok(j["certified"] and g["ai"]["status"] == "ok" and "4" in g["ai"]["detail"] and g["mail"]["status"] == "ok" and g["video"]["status"] == "ok" and g["secrets_perm"]["status"] == "ok", "certificado do servidor inclui IA com 4 provedores, e-mail, vídeo e cofre", g["ai"]["detail"][:60])
    s, j = A.call("POST", "/api/admin/backups", None); files = os.listdir(os.path.join(data, "backups")); ok(any(f.endswith(".secrets.json") for f in files), "backup inclui o cofre de credenciais (restauração completa)")
    ok(oct(os.stat(os.path.join(data, "backups", [f for f in files if f.endswith(".secrets.json")][0])).st_mode & 0o777) == "0o600", "cópia do cofre com 0600")
    s, j = A.call("POST", "/api/social/posts", {"kind": "announcement", "title": "Manutenção", "body": "Sábado"}); ok(s == 200, "administrador publica aviso")
finally:
    srv.terminate(); srv.wait(timeout=10)
print("== Linha de comando: importar .env e testar integrações (servidor parado)")
envf = os.path.join(tmp, "x.env"); open(envf, "w").write("GEMINI_API_KEY=FAKE-CLI-KEY-111111\nGEMINI_BASE_URL=%s\nOPENAI_API_KEY=FAKE-O-CLI-222222\nOPENAI_BASE_URL=%s/openai/v1\nSMTP_HOST=127.0.0.1\nSMTP_PORT=%d\nSMTP_SECURE=false\nSMTP_USER=u@exemplo.com\nSMTP_PASS=senha-do-teste\n" % (AI.base, AI.base, SM.port))
d2 = os.path.join(tmp, "d2"); os.makedirs(d2)
r = subprocess.run([sys.executable, os.path.join(HERE, "vsi_server.py"), "--import-env", envf, "--data", d2], capture_output=True, text=True, cwd=HERE, env=env)
ok(r.returncode == 0 and "GEMINI_API_KEY" in r.stdout and "FAKE-CLI" not in r.stdout and oct(os.stat(os.path.join(d2, "secrets.json")).st_mode & 0o777) == "0o600", "--import-env guarda no cofre (0600) e não imprime os valores")
r = subprocess.run([sys.executable, os.path.join(HERE, "vsi_server.py"), "--test-integrations", "--data", d2], capture_output=True, text=True, cwd=HERE, env=env)
ok(r.returncode == 0 and "✓ Gemini" in r.stdout and "✓ OpenAI" in r.stdout and "– Pollinations" in r.stdout and "✓ principal" in r.stdout and "FAKE-CLI" not in r.stdout, "--test-integrations: testa de verdade cada credencial e informa ✓/✗/–", r.stdout.splitlines()[1] if r.stdout else r.stderr[-200:])
shutil.rmtree(tmp, ignore_errors=True)
print("\n" + ("TODOS OS TESTES PASSARAM" if not FAILS else "%d FALHA(S)" % FAILS)); sys.exit(1 if FAILS else 0)
