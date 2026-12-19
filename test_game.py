#!/usr/bin/env python3
"""Gamificação contra o servidor real: cada ponto exige o fato validado, e as tentativas de burlar não rendem nada."""
import http.client, json, os, shutil, sqlite3, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); PORT = 18994; FAILS = 0
def ok(c, l, x=""):
    global FAILS
    print("  " + ("OK    " if c else "FALHA ") + l + (("  " + str(x)[:300]) if not c else "")); FAILS += 0 if c else 1
def call(m, p, b=None, s=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=60); h = {}
    if s: h["Cookie"], h["X-CSRF-Token"] = s
    if b is not None: h["Content-Type"] = "application/json"
    c.request(m, p, json.dumps(b).encode() if b is not None else None, h); r = c.getresponse(); x = r.read()
    return r.status, json.loads(x or b"{}"), r
tmp = tempfile.mkdtemp(prefix="gm_"); data = os.path.join(tmp, "d"); spec = os.path.join(tmp, "i.json")
json.dump({"admin_name": "Admin", "admin_email": "admin@x.com", "admin_password": "senha-admin-forte-1", "base_url": "http://127.0.0.1:%d" % PORT}, open(spec, "w"))
srv = subprocess.Popen([sys.executable, os.path.join(HERE, "vsi_server.py"), "--port", str(PORT), "--data", data, "--unattended", spec], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT, cwd=HERE)
def login(e, p="senha-temp-123"):
    s, j, r = call("POST", "/api/auth/login", {"email": e, "password": p}); return r.getheader("Set-Cookie").split(";")[0], j["csrf"]
def sql(q, *a):
    d = sqlite3.connect(os.path.join(data, "vsi.db"), timeout=20); r = d.execute(q, a).fetchall(); d.commit(); d.close(); return r
G = "/api/social/game"
try:
    for _ in range(300):
        if os.path.exists(os.path.join(data, "INSTALL_REPORT.json")): break
        time.sleep(.3)
    A = login("admin@x.com", "senha-admin-forte-1")
    for n in ("ana", "bia", "caio", "prof"): call("POST", "/api/admin/users", {"name": n.title(), "email": n + "@x.com", "password": "senha-temp-123"}, A)
    U = {u["email"][:-6]: u["id"] for u in call("GET", "/api/admin/users", None, A)[1]["users"]}
    call("PUT", "/api/admin/users/%d" % U["prof"], {"learn_role": "prof"}, A); call("PUT", "/api/admin/users/%d" % U["ana"], {"learn_role": "author"}, A)
    N, B, C, P = login("ana@x.com"), login("bia@x.com"), login("caio@x.com"), login("prof@x.com")
    me = lambda s: call("GET", G, None, s)[1]; got = lambda s: [m["id"] for m in me(s)["medals"] if m["when"]]
    print("== Descritivos")
    j = me(B); ok(j["xp"] == 0 and j["level"]["n"] == 1 and j["streak"] == 0, "conta nova começa em zero", j)
    ok(all(m["desc"] and m["validator"] in ("sistema", "pares", "professor", "estudo") for m in j["medals"]) and all(r["desc"] and r["validator"] for r in j["rules"]) and all(len(c["rubric"]) == 3 for c in j["comps"]), "toda medalha, regra e competência tem descritivo e validador")
    me(N), me(C), me(P); ok(call("GET", G)[0] == 401, "exige login")
    print("== Validação por colegas")
    def qa(asker, answerer, accept):
        p = call("POST", "/api/social/posts", {"kind": "question", "title": "Dúvida", "body": "x", "tags": "", "visibility": "platform"}, asker)[1]["id"]
        c = call("POST", "/api/social/posts/%d/comments" % p, {"body": "resposta"}, answerer)[1]["id"]
        if accept: s = call("POST", "/api/social/posts/%d/accept" % p, {"comment_id": c}, asker); ok(s[0] == 200, "aceitar resposta", s[:2])
        return p, c
    qa(B, C, False); ok(me(C)["xp"] == 0, "resposta não aceita não vale pontos")
    p, c = qa(B, C, True); j = me(C); ok(j["xp"] == 60 and "ajuda1" in got(C), "resposta aceita: 40 + 20 da missão de colaboração, e a medalha", j["xp"])
    qa(C, C, True); ok(me(C)["xp"] == 60, "aceitar a própria resposta não rende nada")
    n = call("GET", "/api/social/inbox?group=conquistas", None, C)[1]["items"]; ok(any("Primeira ajuda" in x["title"] for x in n), "a medalha chega nas notificações")
    call("DELETE", "/api/social/comments/%d" % c, None, C); ok("ajuda1" not in got(C) and me(C)["xp"] == 20, "apagar a resposta retira os pontos dela e a medalha", me(C)["xp"])
    print("== Validação pelo sistema")
    call("POST", "/api/learn/sync", {"base": 0, "changes": {"custom": {"up": [{"id": "cfalso1", "title": ["x", "x", "x"], "seal": "valid", "sealInfo": {"verified": True}, "kind": "file"}]}}}, N)
    ok(me(N)["metrics"]["seal"] == 0, "selo declarado pelo navegador é ignorado: só vale o conferido no servidor")
    sql("INSERT INTO usage_daily(user_id,day,seconds) VALUES(?,?,?)", U["bia"], time.strftime("%Y-%m-%d", time.gmtime(time.time() - 9 * 86400)), 60)
    for k in range(7): sql("INSERT OR REPLACE INTO usage_daily(user_id,day,seconds) VALUES(?,?,400)", U["bia"], time.strftime("%Y-%m-%d", time.gmtime(time.time() - k * 86400)))
    j = me(B); ok(j["streak"] == 7 and "seq7" in got(B) and j["metrics"]["day"] == 7, "sequência de 7 dias (dia com menos de 5 minutos não conta)", j["metrics"])
    t = time.time(); ev = sql("INSERT INTO social_events(host,title,starts,ends) VALUES(?,?,?,?) RETURNING id", U["prof"], "Aula", t, t + 60)[0][0]
    sql("INSERT INTO event_members(event_id,user_id,status,minutes) VALUES(?,?,'approved',12)", ev, U["bia"]); sql("INSERT INTO event_members(event_id,user_id,status,minutes) VALUES(?,?,'approved',3)", ev, U["caio"]); sql("INSERT INTO event_members(event_id,user_id,status,minutes) VALUES(?,?,'approved',50)", ev, U["prof"])
    ok("pres1" in got(B) and "pres1" not in got(C) and me(P)["metrics"]["host"] == 0, "presença exige 10 minutos, e o evento só conta com 2 participantes além de quem organiza")
    print("== Atividade de estudo (com teto)")
    call("PUT", "/api/learn/user", {"data": {"prog": dict({"v%d" % k: 1 for k in range(1, 4)}, **{"inventado%d" % k: 1 for k in range(500)}), "sim": {"s1": 420, "s2": 200, "zz": 9999}, "maps": {"m": {"nodes": [0] * 7}, "n": {"nodes": [0]}, "o": "x"}}}, C)
    m = me(C)["metrics"]; ok(m["video"] == 3 and m["sim"] == 1 and m["perfect"] == 1 and m["map"] == 1, "ids inventados e cenários inexistentes são ignorados", m)
    call("PUT", "/api/learn/user", {"data": {"prog": [1, 2], "sim": "x", "maps": 5}}, C); ok(call("GET", G, None, C)[0] == 200, "dados pessoais malformados não derrubam o cálculo")
    print("== Competência avaliada por professor")
    V = G + "/validations"; ok(call("POST", V, {"comp": "anatomia", "evidence": "curto"}, B)[0] == 400, "evidência curta é recusada")
    ev_ = "Identifiquei a fissura silviana, depois a carótida e o nervo óptico, e expliquei as variações."
    ok(call("POST", V, {"comp": "anatomia", "evidence": ev_, "link": "javascript:alert(1)"}, B)[0] == 400, "link externo ou script é recusado")
    vid = call("POST", V, {"comp": "anatomia", "evidence": ev_, "link": "#/watch/v2"}, B)[1]["id"]; ok(call("POST", V, {"comp": "anatomia", "evidence": ev_}, B)[0] == 409, "não duplica pedido em avaliação")
    ok(call("GET", V, None, C)[0] == 403 and call("POST", V + "/%d" % vid, {"approve": True, "checks": [True] * 3}, C)[0] == 403, "aluno não vê a fila nem avalia")
    ok(call("POST", V + "/%d" % vid, {"approve": True, "checks": [True, False, True]}, P)[0] == 400, "sem todos os critérios da rubrica não há validação")
    ok(call("POST", V + "/%d" % vid, {"approve": False, "checks": []}, P)[0] == 400, "devolver exige orientação")
    call("POST", V + "/%d" % vid, {"approve": False, "reply": "Detalhe as variações."}, P); x0 = me(B)["xp"]
    vid = call("POST", V, {"comp": "anatomia", "evidence": ev_ + " Detalhes."}, B)[1]["id"]; s = call("POST", V + "/%d" % vid, {"approve": True, "checks": [True] * 3, "reply": "Ótimo"}, P)
    j = me(B); ok(s[0] == 200 and "comp1" in got(B) and j["xp"] == x0 + 150 and next(c for c in j["comps"] if c["id"] == "anatomia")["mine"]["status"] == "approved", "reenvio aprovado: +150 e medalha", (j["xp"], x0)); ok(call("POST", V + "/%d" % vid, {"approve": True, "checks": [True] * 3}, P)[0] == 409, "não avalia duas vezes")
    vid = call("POST", V, {"comp": "registro", "evidence": ev_}, P)[1]["id"]; ok(call("POST", V + "/%d" % vid, {"approve": True, "checks": [True] * 3}, P)[0] == 403, "professor não valida a si mesmo")
    print("== Ranking, privacidade e regras")
    R = call("GET", G + "/ranking?period=all", None, A)[1]["rows"]; ok(R[0]["name"] == "Bia" and [x["pos"] for x in R] == list(range(1, len(R) + 1)), "ranking em ordem", R)
    ok([x["name"] for x in call("GET", G + "/ranking?period=all&scope=network", None, C)[1]["rows"]] == ["Caio"], "filtro da minha rede"); ok(call("GET", G + "/user/%d" % U["bia"], None, C)[1]["comps"] == ["Anatomia aplicada"], "competência validada aparece no perfil")
    call("PUT", G + "/prefs", {"hidden": True}, B); ok(all(x["name"] != "Bia" for x in call("GET", G + "/ranking?period=all", None, A)[1]["rows"]) and call("GET", G + "/user/%d" % U["bia"], None, C)[1] == {"visible": False}, "quem prefere não aparecer some do ranking e do perfil")
    ok(call("PUT", G + "/config", {"points": {"comp": 200}}, B)[0] == 403 and call("PUT", G + "/config", {"points": {"comp": 9999}}, A)[0] == 400, "só o administrador muda as regras, dentro dos limites"); x0 = me(B)["xp"]; call("PUT", G + "/config", {"points": {"comp": 200}}, A); ok(me(B)["xp"] == x0 + 50, "nova pontuação recalcula quem já tinha o item")
    call("PUT", G + "/config", {"enabled": False}, A); ok(call("GET", G, None, B)[0] == 404, "a gamificação pode ser desligada")
    print("== Atualização pelo painel"); ok(call("GET", "/api/admin/update", None, B)[0] == 403 and call("GET", "/api/admin/update", None, A)[1]["managed"] is False, "só administradores; inativa fora do VPS gerenciado")
    ok(call("POST", "/api/admin/update", {"action": "apply"}, A)[0] == 409, "sem o serviço do sistema, o pedido é recusado"); os.makedirs(os.path.join(data, "update")); open(os.path.join(data, "update", "enabled"), "w").close()
    ok(call("POST", "/api/admin/update", {"action": "rm -rf"}, A)[0] == 400 and call("POST", "/api/admin/update", {"action": "check"}, A)[1]["waiting"] and open(os.path.join(data, "update", "request")).read() == "check\n", "o app só grava a palavra do pedido, nunca um comando")
finally:
    srv.terminate(); srv.wait(timeout=10); shutil.rmtree(tmp, ignore_errors=True)
print("\n" + ("TODOS OS TESTES PASSARAM" if not FAILS else "%d FALHA(S)" % FAILS)); sys.exit(1 if FAILS else 0)
