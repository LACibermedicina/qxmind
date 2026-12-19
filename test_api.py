#!/usr/bin/env python3
"""Teste de ponta a ponta da API (sobe um servidor temporário)."""
import hashlib, http.client, json, os, shutil, subprocess, sys, tempfile, time, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("VSI_TEST_PORT", "18765"))


class Client:
    def __init__(self):
        self.cookie, self.csrf = None, None

    def call(self, method, path, body=None, ctype="application/json", headers=None, raw=False):
        c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=300)
        h = dict(headers or {})
        if self.cookie:
            h["Cookie"] = self.cookie
        if self.csrf and "X-CSRF-Token" not in h:
            h["X-CSRF-Token"] = self.csrf
        data = None
        if isinstance(body, (dict, list)):
            data, h["Content-Type"] = json.dumps(body).encode(), "application/json"
        elif body is not None:
            data, h["Content-Type"] = body, ctype
        if data is not None:
            h["Content-Length"] = str(len(data))
        c.request(method, path, data, h)
        r = c.getresponse()
        payload = r.read()
        sc = r.getheader("Set-Cookie")
        if sc:
            self.cookie = sc.split(";")[0] if "Max-Age=0" not in sc else None
        out = payload if raw else (json.loads(payload) if payload and r.getheader("Content-Type", "").startswith("application/json") else payload)
        return r.status, out


def ok(cond, label, extra=""):
    print(("  OK   " if cond else "  FALHA ") + label + ("  " + str(extra) if extra != "" else ""))
    if not cond:
        global FAILS
        FAILS += 1


FAILS = 0
data = tempfile.mkdtemp(prefix="vsi_test_")
srv = subprocess.Popen([sys.executable, os.path.join(HERE, "vsi_server.py"), "--port", str(PORT), "--data", data], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
try:
    for _ in range(50):
        try:
            http.client.HTTPConnection("127.0.0.1", PORT, timeout=1).request("GET", "/api/install/status")
            break
        except OSError:
            time.sleep(0.2)
    A, R, P = Client(), Client(), Client()
    print("== Instalador")
    s, j = P.call("GET", "/api/install/status"); ok(s == 200 and j["installed"] is False, "status: não instalado")
    s, j = P.call("GET", "/"); ok(s == 200, "GET / serve o instalador")
    s, j = P.call("GET", "/api/me"); ok(s == 503, "API bloqueada antes da instalação")
    s, j = P.call("GET", "/api/install/check"); ok(s == 401, "análise do servidor exige o código de instalação")
    s, j = P.call("POST", "/api/install/auth", {"code": "0000-0000"}); ok(s == 403, "código errado não libera o instalador")
    code0 = open(os.path.join(data, "INSTALL_CODE.txt")).read().strip()
    s, j = P.call("POST", "/api/install/auth", {"code": code0}); ok(s == 200 and len(j["token"]) == 32, "código correto libera o instalador (token de 30 min)")
    TK = {"X-Install-Token": j["token"]}
    s, j = P.call("GET", "/api/install/check", headers=TK); ok(s == 200 and any(c["name"].startswith("Python") for c in j["checks"]), "verificação de ambiente")
    ok(j["env"]["cpu"] >= 1 and j["env"]["disk_free_gb"] > 0 and {c["id"] for c in j["plan"]} == {"ffmpeg", "numpy", "opencv"} and j["config"]["workers"] >= 1, "análise de recursos + plano de dependências + configuração recomendada", "workers=%d slots=%d upload=%dMB" % (j["config"]["workers"], j["config"]["verify_slots"], j["config"]["max_upload_mb"]))
    s, j2 = P.call("POST", "/api/install/deps", {"choices": {"ffmpeg": "rm -rf /"}}, headers=TK); ok(s == 200, "instalação de dependências aceita o pedido")
    for _ in range(50):
        s, jv = P.call("GET", "/api/install/job/" + j2["job"], headers=TK)
        if jv["status"] != "running": break
        time.sleep(0.1)
    ok(jv["status"] == "failed" and any("inválida" in l for l in jv["log"]), "método fora da lista fixa é rejeitado")
    s, j2 = P.call("POST", "/api/install/deps", {"choices": {"ffmpeg": "static-download", "numpy": "pip-target", "opencv": "pip-target"}}, headers=TK)
    for _ in range(80):
        s, jv = P.call("GET", "/api/install/job/" + j2["job"], headers=TK)
        if jv["status"] != "running": break
        time.sleep(0.1)
    ok(jv["status"] == "done" and all(v == "ok" for v in jv["results"].values()), "dependências já presentes: nada é reinstalado e tudo é reavaliado como ok", jv["results"])
    body = {"code": "0000-0000", "workers": 2, "verify_slots": 3, "site_name": "Teste", "admin_name": "Admin", "admin_email": "admin@x.com", "admin_password": "senha-forte-123", "max_upload_mb": 200, "create_root": True}
    s, j = P.call("POST", "/api/install", body); ok(s == 403, "código errado rejeitado")
    code = open(os.path.join(data, "INSTALL_CODE.txt")).read().strip()
    body["code"] = code
    body["admin_password"] = "curta"
    s, j = P.call("POST", "/api/install", body); ok(s == 400, "senha curta rejeitada")
    body["admin_password"] = "senha-forte-123"
    s, j = P.call("POST", "/api/install", body); ok(s == 200, "instalação concluída")
    s, j = P.call("POST", "/api/install", body); ok(s == 403, "instalador desativado depois de instalar")
    ok(not os.path.exists(os.path.join(data, "INSTALL_CODE.txt")), "código de instalação removido")

    print("== Superusuário root provisório")
    RT, RT2 = Client(), Client()
    s, j = RT.call("POST", "/api/auth/login", {"email": "root", "password": "root123456"}, headers={"X-Forwarded-For": "8.8.8.8"}); ok(s == 403, "root provisório bloqueado fora da rede local")
    s, j = RT.call("POST", "/api/auth/login", {"email": "root", "password": "root123456"}); ok(s == 200 and j["user"]["must_change"] is True and j["user"]["role"] == "adm", "root/root123456 entra pela rede local e precisa trocar a senha")
    RT.csrf = j["csrf"]
    s, j = RT.call("GET", "/api/stamps"); ok(s == 403, "nada funciona antes de trocar a senha")
    s, j = RT.call("POST", "/api/auth/password", {"old": "root123456", "new": "curta"}); ok(s == 400, "nova senha curta recusada")
    s, j = RT.call("POST", "/api/auth/password", {"old": "root123456", "new": "root123456"}); ok(s == 400, "senha provisória não pode ser reaproveitada")
    s, j = RT.call("POST", "/api/auth/password", {"old": "root123456", "new": "root-nova-senha-2026"}); ok(s == 200, "troca da senha provisória")
    s, j = RT.call("GET", "/api/stamps"); ok(s == 200, "root liberado depois da troca")
    s, j = RT2.call("POST", "/api/auth/login", {"email": "root", "password": "root123456"}); ok(s == 401, "senha provisória deixa de valer")
    s, j = RT2.call("POST", "/api/auth/login", {"email": "root", "password": "root-nova-senha-2026"}); ok(s == 200 and j["user"]["must_change"] is False, "login com a nova senha")

    print("== Login e permissões")
    s, j = A.call("POST", "/api/auth/login", {"email": "admin@x.com", "password": "errada"}); ok(s == 401, "senha errada")
    s, j = A.call("POST", "/api/auth/login", {"email": "admin@x.com", "password": "senha-forte-123"}); ok(s == 200 and j["user"]["role"] == "adm", "login admin")
    A.csrf = j["csrf"]
    s, j = A.call("POST", "/api/admin/users", {"name": "X", "email": "x@y.com", "password": "12345678"}, headers={"X-CSRF-Token": "errado"}); ok(s == 403, "CSRF inválido bloqueado")
    s, j = A.call("GET", "/api/badges"); ok(s == 200 and len(j["badges"]) == 3, "3 modelos de selo padrão")
    badge_id = j["badges"][0]["id"]
    s, j = A.call("POST", "/api/admin/invites", {"role": "req", "email": "maria@x.com", "days": 7}); ok(s == 200 and j["token"].startswith("VSI-"), "convite gerado")
    tok = j["token"]
    s, j = P.call("POST", "/api/auth/token", {"token": "VSI-AAAA-BBBB-CCCC"}); ok(s == 400, "token inválido")
    s, j = P.call("POST", "/api/auth/token", {"token": tok.lower()}); ok(s == 200 and j["role"] == "req" and j["email"] == "maria@x.com", "token válido (minúsculo aceito)")
    s, j = R.call("POST", "/api/auth/register", {"token": tok, "name": "Maria", "email": "outro@x.com", "password": "senha-maria"}); ok(s == 400, "token vinculado a outro e-mail")
    s, j = R.call("POST", "/api/auth/register", {"token": tok, "name": "Maria", "email": "maria@x.com", "password": "senha-maria"}); ok(s == 200 and j["user"]["role"] == "req", "cadastro com token")
    R.csrf = j["csrf"]
    s, j = P.call("POST", "/api/auth/token", {"token": tok}); ok(s == 400, "token de uso único")
    s, j = R.call("GET", "/api/admin/users"); ok(s == 403, "solicitante não acessa admin")
    s, j = R.call("GET", "/api/admin/settings"); ok(s == 403, "solicitante não vê configurações")

    print("== Selo: upload, aprovação, processamento")
    sys.path.insert(0, HERE)
    import vsi_stego as vs
    vid = os.path.join(data, "demo.mp4")
    vs.make_demo_video(vid, seconds=2, size=(640, 360))
    meta = urllib.parse.quote(json.dumps({"fileName": "meu video.mp4", "badge_id": badge_id, "purpose": "Teste", "robust": "std", "declare": True}))
    s, j = R.call("POST", "/api/stamps/upload", open(vid, "rb").read(), "application/octet-stream", {"X-Meta": meta}); ok(s == 200 and j["status"] == "pending", "upload cria selo pendente")
    sid = j["id"]
    s, j = R.call("POST", "/api/stamps/%d/approve" % sid); ok(s == 403, "solicitante não aprova")
    s, j = R.call("GET", "/api/stamps"); ok(len(j["stamps"]) == 1 and "orig_sha256" not in j["stamps"][0], "solicitante vê só o seu selo, sem hashes")
    s, j = A.call("POST", "/api/stamps/%d/approve" % sid); ok(s == 200, "admin aprova")
    st, seen, stages = None, [], set()
    for _ in range(600):
        s, j = A.call("GET", "/api/stamps")
        x = j["stamps"][0]
        st = x["status"]
        seen.append(x["progress"])
        if x.get("stage"):
            stages.add(x["stage"].split(" — ")[0])
        if st in ("active", "failed"):
            break
        time.sleep(0.2)
    ok(st == "active", "processamento concluído (status=%s)" % st)
    ok(any(0 < p < 100 for p in seen) and max(seen) == 100, "o progresso em %% avança até 100 (%s)" % sorted(set(int(p) for p in seen))[:12])
    ok(len(stages) >= 3, "etapas explicadas: " + " | ".join(sorted(stages)))
    if st == "failed":
        print("     erro:", j["stamps"][0]["error"])
    s, out = R.call("GET", "/api/stamps/%d/download" % sid, raw=True); ok(s == 200 and len(out) > 10000, "solicitante baixa o vídeo com selo (%d bytes)" % len(out))
    s, part = R.call("GET", "/api/stamps/%d/download?inline=1" % sid, headers={"Range": "bytes=10-109"}, raw=True); ok(s == 206 and len(part) == 100 and part == out[10:110], "HTTP Range: 206 Partial Content com os bytes certos (streaming/seek)")
    s, part = R.call("GET", "/api/stamps/%d/download" % sid, headers={"Range": "bytes=-50"}, raw=True); ok(s == 206 and part == out[-50:], "HTTP Range por sufixo")
    s, part = R.call("GET", "/api/stamps/%d/download" % sid, headers={"Range": "bytes=999999999-"}, raw=True); ok(s == 416, "Range fora do arquivo: 416")
    outf = os.path.join(data, "selado.mp4")
    open(outf, "wb").write(out)
    s, j = R.call("GET", "/api/stamps/%d/manifest" % sid); ok(s == 403, "solicitante não vê o manifesto")
    s, j = A.call("GET", "/api/stamps/%d/manifest" % sid, raw=True); ok(s == 200 and b"HMAC-SHA256" in j, "admin baixa o manifesto assinado")
    s, kj = A.call("GET", "/api/stamps/%d/key" % sid); ok(s == 200 and kj["key"].startswith("VSI1:"), "chave QR")

    print("== Verificação pública (sem login)")
    s, j = P.call("POST", "/api/public/verify", open(outf, "rb").read(), "application/octet-stream")
    ok(s == 200 and j["present"] and j["integrity"] == "intact" and j["status"] == "valid", "vídeo selado: presente/íntegro/válido")
    ok("owner" not in json.dumps(j) and "Maria" not in json.dumps(j), "dados do autor continuam trancados")
    rec = os.path.join(data, "recomp.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", outf, "-c:v", "libx264", "-crf", "28", "-an", rec], check=True)
    s, j = P.call("POST", "/api/public/verify", open(rec, "rb").read(), "application/octet-stream")
    ok(s == 200 and j["present"] and j["integrity"] == "altered", "recompressão H.264 CRF 28: selo reconhecido, arquivo alterado")
    s, j = P.call("POST", "/api/public/verify", open(vid, "rb").read(), "application/octet-stream"); ok(s == 200 and not j["present"], "vídeo original: sem selo")
    s, j = P.call("POST", "/api/public/verify", {"sha256": __import__("hashlib").sha256(open(outf, "rb").read()).hexdigest()}); ok(s == 200 and j["present"], "verificação por hash")
    pid = j["ref"]
    s, j = P.call("GET", "/api/public/stamp/" + pid); ok(s == 200 and j["status"] == "valid", "consulta pública por ID (QR)")
    s, j = A.call("POST", "/api/stamps/%d/revoke" % sid); ok(s == 200, "admin revoga")
    s, j = P.call("POST", "/api/public/verify", open(outf, "rb").read(), "application/octet-stream"); ok(j["status"] == "revoked", "verificação mostra REVOGADO")
    s, j = A.call("POST", "/api/stamps/%d/restore" % sid); ok(s == 200, "admin restaura")
    s, j = P.call("POST", "/api/public/verify", open(outf, "rb").read(), "application/octet-stream"); ok(j["status"] == "valid", "verificação volta a VÁLIDO")
    s, j = R.call("POST", "/api/admin/unlock", {"key": kj["key"]}); ok(s == 403, "solicitante não destranca")
    s, j = A.call("POST", "/api/admin/unlock", {"key": kj["key"]}); ok(s == 200 and j["author"]["name"] == "Maria" and j["authorizer"]["name"] == "Admin", "admin destranca a linhagem completa")

    print("== Falhas não travam a fila")
    s, j = R.call("POST", "/api/stamps/upload", b"isto nao e um video", "application/octet-stream", {"X-Meta": meta}); ok(s == 400, "arquivo que não é vídeo é recusado no envio: " + str(j.get("error", ""))[:60])
    s, j = R.call("POST", "/api/stamps/upload", open(vid, "rb").read(), "application/octet-stream", {"X-Meta": meta}); sid2 = j["id"]
    os.remove(os.path.join(data, "uploads", "orig", j["public_id"] + ".mp4"))
    A.call("POST", "/api/stamps/%d/approve" % sid2)
    st2 = None
    for _ in range(150):
        s, j = A.call("GET", "/api/stamps")
        x = [q for q in j["stamps"] if q["id"] == sid2][0]
        st2 = x["status"]
        if st2 in ("active", "failed"):
            break
        time.sleep(0.2)
    ok(st2 == "failed" and x["error"], "arquivo sumido vira FALHOU com motivo, não fica 'processando': " + str(x["error"])[:60])
    s, j = A.call("POST", "/api/stamps/upload", open(vid, "rb").read(), "application/octet-stream", {"X-Meta": meta}); sid3 = j["id"]
    st3 = None
    for _ in range(300):
        s, j = A.call("GET", "/api/stamps")
        st3 = [q for q in j["stamps"] if q["id"] == sid3][0]["status"]
        if st3 in ("active", "failed"):
            break
        time.sleep(0.2)
    ok(st3 == "active", "a fila continua funcionando depois de uma falha (status=%s)" % st3)

    print("== Pedido de acesso, estatísticas, backup")
    s, j = P.call("POST", "/api/auth/request", {"name": "João", "email": "joao@x.com", "reason": "preciso selar vídeos"}); ok(s == 200, "pedido de acesso")
    s, j = A.call("GET", "/api/admin/requests"); rid = j["requests"][0]["id"]
    s, j = A.call("POST", "/api/admin/requests/%d/approve" % rid, {}); ok(s == 200 and j["token"], "admin aprova e gera token")
    s, j2 = P.call("POST", "/api/auth/register", {"token": j["token"], "name": "João", "email": "joao@x.com", "password": "senha-joao1"}); ok(s == 200, "João se cadastra com o token")
    s, j = A.call("GET", "/api/stats"); ok(s == 200 and j["stamps"].get("active", 0) >= 1 and j["stamps"].get("failed", 0) == 1 and j["processing"]["videos"] >= 1 and j["verifications"]["total"] >= 5, "estatísticas do admin")
    s, j = A.call("GET", "/api/admin/events"); ok(s == 200 and len(j["events"]) > 5, "auditoria")
    print("== Galeria no servidor: contas, perfis, dados compartilhados e vídeos")
    for n_, e_, lr_ in (("Autora", "autora@x.com", "author"), ("Estagiário", "estag@x.com", "intern")):
        A.call("POST", "/api/admin/users", {"name": n_, "email": e_, "password": "senha-temp-123"})
    us = {u["email"]: u for u in A.call("GET", "/api/admin/users")[1]["users"]}
    s, j = A.call("PUT", "/api/admin/users/%d" % us["autora@x.com"]["id"], {"learn_role": "author"}); ok(s == 200, "administrador define o papel na galeria (autor)")
    s, j = A.call("PUT", "/api/admin/users/%d" % us["estag@x.com"]["id"], {"learn_role": "chefe"}); ok(s == 400, "papel inválido é recusado")
    AU, IN = Client(), Client()
    for c_, e_ in ((AU, "autora@x.com"), (IN, "estag@x.com")):
        s, j = c_.call("POST", "/api/auth/login", {"email": e_, "password": "senha-temp-123"}); assert s == 200, j
        c_.csrf = j["csrf"]
    ok(AU.call("GET", "/api/me")[1]["user"]["learn_role"] == "author" and IN.call("GET", "/api/me")[1]["user"]["learn_role"] == "other" and A.call("GET", "/api/me")[1]["user"]["learn_role"] == "admin", "/api/me informa o papel (administrador = admin; outros = papel definido ou 'other')")
    s, j = Client().call("GET", "/api/learn/state"); ok(s == 401, "sem login não há acesso à galeria")
    s, j = IN.call("POST", "/api/learn/sync", {"init": {"edges": [], "settings": {}}}); ok(s == 403, "só administrador inicializa a galeria")
    seed = {"edges": [{"a": "v1", "b": "v2", "type": "prerequisite"}], "comments": [{"id": "kk1", "vid": "v1", "user": "s9", "name": "Demo", "t": 5, "text": "Olá", "ts": "2026-01-01T00:00:00Z", "likes": 0, "replies": []}], "seals": {"v1": {"status": "valid", "ref": "DEMO1"}}, "settings": {"transcription": "manual"}, "kb": [{"id": "x"}], "levels": [{"n": 1}]}
    s, j = A.call("POST", "/api/learn/sync", {"init": seed}); ok(s == 200 and j["initialized"] and j["v"] == 1 and j["data"]["edges"] and j["data"]["custom"] == [], "administrador inicializa a galeria com os dados padrão")
    s, j = A.call("POST", "/api/learn/sync", {"init": {"edges": []}}); ok(j["initialized"] is False and len(j["data"]["edges"]) == 1, "inicialização acontece uma única vez")
    vid = {"id": "cvid1", "kind": "desc", "title": ["Meu vídeo", "My video", "Mi vídeo"], "vis": "public", "sub": "vasc", "steps": [{"title": "a", "w": 10}], "dur": 10, "seed": 1}
    s, j = IN.call("POST", "/api/learn/sync", {"changes": {"custom": {"up": [vid]}}}); ok(s == 200 and j["data"]["custom"] == [] and j["rejected"], "estagiário não publica vídeos (recusado, com motivo)", j["rejected"])
    s, j = AU.call("POST", "/api/learn/sync", {"changes": {"custom": {"up": [dict(vid, owner=999, views=50, seal={"x": 1})]}}}); mine = j["data"]["custom"][0]
    ok(s == 200 and len(j["data"]["custom"]) == 1 and mine["owner"] == "s%d" % us["autora@x.com"]["id"] and "views" not in mine and "seal" not in mine, "autora publica; o dono é forçado pelo servidor e campos derivados são descartados")
    s, j = IN.call("POST", "/api/learn/sync", {"changes": {"custom": {"up": [dict(vid, title=["HACK", "", ""])]}}}); ok(j["data"]["custom"][0]["title"][0] == "Meu vídeo" and j["rejected"], "outro usuário não altera o vídeo da autora")
    s, j = IN.call("POST", "/api/learn/sync", {"changes": {"custom": {"del": ["cvid1"]}}}); ok(len(j["data"]["custom"]) == 1 and j["rejected"], "outro usuário não exclui o vídeo da autora")
    s, j = IN.call("POST", "/api/learn/sync", {"changes": {"comments": {"up": [{"id": "cmn1", "vid": "cvid1", "text": "Ótima aula", "t": 3, "name": "FALSO", "user": "s1"}, {"id": "kk1", "likes": 1, "replies": [{"text": "Concordo"}]}]}}})
    cm = {c["id"]: c for c in j["data"]["comments"]}
    ok(cm["cmn1"]["name"] == "Estagiário" and cm["cmn1"]["user"] == "s%d" % us["estag@x.com"]["id"] and cm["kk1"]["likes"] == 1 and cm["kk1"]["replies"][0]["name"] == "Estagiário", "qualquer usuário comenta, curte e responde (identidade vem do servidor)")
    s, j = IN.call("POST", "/api/learn/sync", {"changes": {"comments": {"up": [{"id": "kk1", "likes": 99}]}}}); ok({c["id"]: c for c in j["data"]["comments"]}["kk1"]["likes"] == 2, "curtir soma só 1 por operação")
    s, j = AU.call("POST", "/api/learn/sync", {"changes": {"comments": {"del": ["cmn1"]}}}); ok(len(j["data"]["comments"]) == 2 and j["rejected"], "autora não apaga comentário de outra pessoa")
    s, j = A.call("POST", "/api/learn/sync", {"changes": {"comments": {"del": ["cmn1"]}}}); ok(len(j["data"]["comments"]) == 1, "administrador modera (apaga) comentários")
    s, j = IN.call("POST", "/api/learn/sync", {"changes": {"edges": {"add": [{"a": "v2", "b": "v3", "type": "next"}]}}}); ok(len(j["data"]["edges"]) == 1 and j["rejected"], "estagiário não edita o fluxograma")
    s, j = AU.call("POST", "/api/learn/sync", {"changes": {"edges": {"add": [{"a": "v2", "b": "v3", "type": "next"}, {"a": "v2", "b": "v4", "type": "<script>"}], "del": [{"a": "v1", "b": "v2", "type": "prerequisite"}]}}}); ok(len(j["data"]["edges"]) == 1 and j["data"]["edges"][0]["type"] == "next", "autora edita o fluxograma; tipo de relação inválido é ignorado")
    s, j = AU.call("POST", "/api/learn/sync", {"changes": {"settings": {"transcription": "off"}, "levels": []}}); ok(j["data"]["settings"] == {"transcription": "manual"} and len(j["rejected"]) == 2, "só administrador altera configurações, complicações e níveis")
    s, j = AU.call("POST", "/api/learn/sync", {"changes": {"seals": {"set": {"cvid1": {"status": "valid", "ref": "SAUT1", "sha256": "ab"}}}}}); ok(j["data"]["seals"]["cvid1"]["ref"] == "SAUT1", "autora registra o selo do próprio vídeo")
    s, j = AU.call("POST", "/api/learn/sync", {"changes": {"seals": {"set": {"cvid1": {"status": "revoked", "ref": "SAUT1", "sha256": "ab"}}}}}); ok(j["data"]["seals"]["cvid1"]["status"] == "valid" and j["rejected"], "autora não revoga/restaura selo (só administrador)")
    s, j = A.call("POST", "/api/learn/sync", {"changes": {"seals": {"set": {"cvid1": {"status": "revoked", "ref": "SAUT1", "sha256": "ab"}}}}}); ok(j["data"]["seals"]["cvid1"]["status"] == "revoked", "administrador revoga o selo")
    s, j = A.call("POST", "/api/learn/sync", {"changes": {"settings": {"transcription": "auto"}}}); ok(j["data"]["settings"]["transcription"] == "auto", "administrador altera configurações")
    v0 = j["v"]; s, j = IN.call("GET", "/api/learn/state?v=%d" % v0); ok(j["changed"] is False, "consulta por versão: sem mudança não retransmite")
    s, j = IN.call("GET", "/api/learn/state"); ok(j["changed"] and len(j["shared"]["data"]["custom"]) == 1 and j["me"]["role"] == "other", "estado completo para quem entra")
    s, j = IN.call("PUT", "/api/learn/user", {"data": {"fav": ["v1"], "prog": {"v1": 12}, "playlists": [], "evil": 1}}); ok(s == 200, "dados pessoais gravados")
    s, j = IN.call("GET", "/api/learn/state"); ok(j["user"]["data"]["fav"] == ["v1"] and "evil" not in j["user"]["data"], "dados pessoais: só campos conhecidos")
    s, j = AU.call("GET", "/api/learn/state"); ok(j["user"]["data"] == {}, "dados pessoais são isolados por usuário")
    body = bytes(range(256)) * 400
    s, j = IN.call("PUT", "/api/learn/files/cvid1?ext=mp4", body, ctype="application/octet-stream"); ok(s == 403, "estagiário não envia arquivo de vídeo")
    s, j = AU.call("PUT", "/api/learn/files/cvid1?ext=exe", body, ctype="application/octet-stream"); ok(s == 400, "extensão não permitida é recusada")
    s, j = AU.call("PUT", "/api/learn/files/cvid1?ext=mp4", body, ctype="application/octet-stream"); ok(s == 200 and j["sha256"] == hashlib.sha256(body).hexdigest() and j["src"] == "/api/learn/files/cvid1", "autora envia o vídeo; o servidor devolve o SHA-256 do que guardou")
    AU.call("POST", "/api/learn/sync", {"changes": {"custom": {"up": [dict(vid, kind="file", fileId="cvid1", src="/api/learn/files/cvid1")]}}})
    s, j = IN.call("GET", "/api/learn/files/cvid1", raw=True); ok(s == 200 and j == body, "vídeo público é baixado por qualquer usuário logado")
    s, j = IN.call("GET", "/api/learn/files/cvid1", headers={"Range": "bytes=10-19"}, raw=True); ok(s == 206 and j == body[10:20], "streaming com Range (206) para avançar/voltar no player")
    ok(Client().call("GET", "/api/learn/files/cvid1")[0] == 401, "sem login o vídeo não é entregue")
    AU.call("POST", "/api/learn/sync", {"changes": {"custom": {"up": [dict(vid, kind="file", fileId="cvid1", src="/api/learn/files/cvid1", vis="private")]}}})
    ok(IN.call("GET", "/api/learn/files/cvid1")[0] == 403 and AU.call("GET", "/api/learn/files/cvid1", raw=True)[0] == 200 and A.call("GET", "/api/learn/files/cvid1", raw=True)[0] == 200, "vídeo privado: só o dono e o administrador")
    s, j = AU.call("POST", "/api/learn/sync", {"changes": {"custom": {"del": ["cvid1"]}}}); ok(j["data"]["custom"] == [] and AU.call("GET", "/api/learn/files/cvid1")[0] == 404, "excluir o vídeo remove também o arquivo do servidor")
    print("== App instalável (PWA), celular e desktop")
    def raw(path, hdr=None):
        c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30); c.request("GET", path, headers=hdr or {}); r = c.getresponse(); b = r.read(); return r.status, dict((k.lower(), v) for k, v in r.getheaders()), b
    st_, h_, b_ = raw("/manifest.webmanifest"); mf = json.loads(b_)
    ok(st_ == 200 and h_["content-type"].startswith("application/manifest+json") and mf["display"] == "standalone" and mf["start_url"] == "/#/dash", "manifest do app na raiz, com o tipo MIME correto")
    ok(all(raw(i["src"])[0] == 200 and raw(i["src"])[1]["content-type"] == "image/png" for i in mf["icons"]) and any(i.get("purpose") == "maskable" for i in mf["icons"]), "ícones 192/512 e maskable existem e são PNG")
    st_, h_, b_ = raw("/sw.js"); ok(st_ == 200 and h_.get("service-worker-allowed") == "/" and "javascript" in h_["content-type"] and b"caches" in b_, "service worker servido com escopo '/'")
    ok(b"/api/" in b_ and b"range" in b_, "service worker: API fora do cache e vídeo (Range) direto da rede")
    st_, h_, b_ = raw("/static/learn.html"); ok(st_ == 200 and b'<script src="/static/learn.js">' in b_ and not __import__("re").search(rb"<script(?![^>]*\bsrc=)[^>]*>", b_), "galeria sem script inline (compatível com a CSP do servidor)")
    st_, h_, b_ = raw("/static/learn.js"); ok(st_ == 200 and len(b_) > 100000, "script da galeria servido (%d KB)" % (len(b_) // 1024))
    st_, h_, b_ = raw("/static/learn.webmanifest"); lm = json.loads(b_); ok(lm["scope"] == "/static/" and lm["start_url"] == "/static/learn.html" and h_["content-type"].startswith("application/manifest+json"), "manifest da galeria (escopo próprio)")
    st_, h_, b_ = raw("/"); ok(b'rel="manifest"' in b_ and b"apple-touch-icon" in b_ and b"theme-color" in b_, "página inicial com manifest, ícone Apple e cor do tema")
    csp = h_["content-security-policy"]; ok("worker-src 'self'" in csp and "manifest-src 'self'" in csp and "script-src 'self' https://cdnjs" in csp, "CSP permite o service worker e continua bloqueando scripts de terceiros")
    s, j = A.call("PUT", "/api/admin/settings", {"media_origins": "javascript:alert(1)"}); ok(s == 400, "origem de mídia inválida é recusada")
    s, j = A.call("PUT", "/api/admin/settings", {"media_origins": "https://cdn.exemplo.com https://video.exemplo.com:8443"}); ok(s == 200, "administrador autoriza origens de streaming (HLS/DASH)")
    ok("media-src 'self' blob: https://cdn.exemplo.com https://video.exemplo.com:8443" in raw("/")[1]["content-security-policy"], "CSP passa a incluir as origens de mídia autorizadas")
    print("== Diagnóstico do servidor (administrador)")
    s, j = R.call("GET", "/api/admin/env?net=0"); ok(s == 403, "solicitante não acessa o diagnóstico")
    s, j = A.call("GET", "/api/admin/env?net=0"); ok(s == 200 and j["engine"]["ok"] and j["current"]["workers"] == 2 and j["current"]["verify_slots"] == 3, "diagnóstico mostra recursos, motor ativo e a configuração gravada pelo instalador", "workers=%s slots=%s" % (j["current"]["workers"], j["current"]["verify_slots"]))
    s, j = A.call("POST", "/api/admin/deps", {"choices": {"numpy": "pip-target"}}); jid = j["job"]
    for _ in range(80):
        s, jv = A.call("GET", "/api/admin/job/" + jid)
        if jv["status"] != "running": break
        time.sleep(0.1)
    ok(jv["status"] == "done" and jv["engine"]["ok"], "atualização de dependências pelo painel (sem pendências) conclui")
    s, j = A.call("POST", "/api/admin/autoconfig"); ok(s == 200 and j["applied"]["workers"] >= 1 and "workers" in j["why"], "ajuste automático da configuração aos recursos", str(j["applied"]))
    print("== Relatório gerencial")
    s, j = R.call("POST", "/api/activity/ping"); ok(s == 200, "batimento de uso (solicitante)")
    s, j = A.call("POST", "/api/activity/ping"); ok(s == 200, "batimento de uso (admin)")
    s, j = P.call("GET", "/api/health"); ok(s == 200 and j["ok"] and j["db"] == "ok", "endpoint público de saúde /api/health")
    time.sleep(6)  # descarga das métricas em lote
    s, j = R.call("GET", "/api/admin/report?days=7&tz=-180"); ok(s == 403, "solicitante não vê o relatório")
    s, j = A.call("GET", "/api/admin/report?days=7&tz=-180"); ok(s == 200, "relatório gerado")
    if s == 200:
        if os.environ.get("VSI_DUMP_REPORT"):
            open(os.environ["VSI_DUMP_REPORT"], "w").write(json.dumps(j))
        k = j["kpi"]
        ok(k["verifs"] >= 5 and k["created"] >= 3 and k["downloads"] >= 1, "indicadores: %d verificações, %d criações, %d downloads" % (k["verifs"], k["created"], k["downloads"]))
        ok(j["conversion"]["count"] >= 1 and j["conversion"]["avg_s"] > 0 and j["conversion"]["rtf"] > 0, "conversão: média %.1fs, %.2fx tempo real, fila %.1fs" % (j["conversion"]["avg_s"], j["conversion"]["rtf"], j["conversion"]["avg_queue_s"] or 0))
        ok(j["perf"]["verify_p95"] is not None and any(x["route"] == "public_verify" for x in j["perf"]["routes"]), "tempos de resposta por rota (verificação p95 = %.0f ms)" % j["perf"]["verify_p95"])
        ok(len(j["top_verified"]) >= 1 and j["top_verified"][0]["n"] >= 3, "selos mais verificados")
        ok(any(u["seconds"] > 0 for u in j["users"]), "tempo de uso por usuário")
        ok(len(j["health"]["samples"]) >= 1 and j["health"]["cores"] >= 1 and len(j["health"]["restarts"]) >= 1, "saúde do servidor e reinícios registrados")
        ok(sum(sum(r) for r in j["heat"]["verifs"]) == k["verifs"] and len(j["daily"]["labels"]) == 7, "mapa de calor e série diária coerentes")
        ok(len(j["recommendations"]) >= 1 and all(x["level"] in ("ok", "warn", "crit", "info") for x in j["recommendations"]), "recomendações de infraestrutura: " + "; ".join(x["title"][:30] for x in j["recommendations"][:3]))
    s, j = A.call("GET", "/api/admin/backup", raw=True); ok(s == 200 and j[:15] == b"SQLite format 3", "backup do banco SQLite")
    s, j = A.call("PUT", "/api/admin/users/2", {"active": False}); ok(s == 200, "admin desativa o root")
    s, j = A.call("PUT", "/api/admin/users/1", {"active": False}); ok(s == 409, "não desativa o último administrador")
    r = subprocess.run([sys.executable, os.path.join(HERE, "vsi_server.py"), "--data", data, "--reset-admin", "admin@x.com"], env=dict(os.environ, VSI_NEW_PASSWORD="outra-senha-forte-7"), capture_output=True, text=True)
    ok("redefinida" in (r.stdout + r.stderr), "CLI --reset-admin redefine a senha")
    s, j = Client().call("POST", "/api/auth/login", {"email": "admin@x.com", "password": "outra-senha-forte-7"}); ok(s == 200, "login com a senha redefinida pelo terminal")
    s, j = A.call("POST", "/api/auth/logout"); ok(s == 200, "logout")
    s, j = A.call("GET", "/api/me"); ok(s == 401, "sessão encerrada")
finally:
    srv.terminate()
    try:
        srv.wait(10)
    except Exception:
        srv.kill()
    log = srv.stdout.read() if srv.stdout else ""
    if FAILS and "Traceback" in log:
        print("---- log do servidor ----\n" + log[-3000:])
    shutil.rmtree(data, ignore_errors=True)
print("\n%s" % ("TODOS OS TESTES PASSARAM" if not FAILS else "%d FALHA(S)" % FAILS))
sys.exit(1 if FAILS else 0)
