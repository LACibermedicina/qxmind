#!/usr/bin/env python3
"""Entrar com Google e Apple: servidor real com o provedor simulado (troca de código), estado, nonce, vínculo de contas, cadastro e erros."""
import base64, http.client, json, os, re, shutil, signal, subprocess, sys, tempfile, time, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); PORT = 18996; FAILS = 0
def ok(c, l, x=""):
    global FAILS
    print("  " + ("OK    " if c else "FALHA ") + l + (("  " + str(x)[:900]) if not c else "")); FAILS += 0 if c else 1
T = tempfile.mkdtemp(prefix="oa_"); D = T + "/data"
B = "http://127.0.0.1:%d" % PORT
try:
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives import serialization
    KEY = ec.generate_private_key(ec.SECP256R1())
    PEM = KEY.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    PUB = KEY.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
except ImportError:
    PEM = PUB = None
# provedor simulado: o "código" é o próprio conteúdo do id_token; confere o client_secret recebido
open(T + "/run.py", "w").write(r'''
import base64, json, sys
sys.path.insert(0, %r)
import vsi_oauth as OA
def fake_post(url, data, timeout=15):
    if "apple" in url:
        from cryptography.hazmat.primitives import serialization, hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
        h, c, s = data["client_secret"].split(".")
        sig = OA.b64u_dec(s); pub = serialization.load_pem_public_key(open(%r).read().encode())
        pub.verify(encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big")), (h + "." + c).encode(), ec.ECDSA(hashes.SHA256()))
        cl = json.loads(OA.b64u_dec(c))
        assert cl["iss"] == "TEAM123" and cl["sub"] == "pro.m3d.qxmind.web" and json.loads(OA.b64u_dec(h))["kid"] == "KEY123"
    elif data["client_secret"] != "segredo-google":
        raise OA.OAuthError("client_secret errado")
    claims = json.loads(OA.b64u_dec(data["code"]))
    return {"id_token": "e30." + OA.b64u(json.dumps(claims).encode()) + ".x"}
OA.exchange.__defaults__ = (fake_post,)
import os
if os.environ.get("QX_TEST_RSA"):
    from cryptography.hazmat.primitives import serialization
    pk = serialization.load_pem_public_key(open(os.environ["QX_TEST_RSA"]).read().encode()).public_numbers()
    OA.firebase_keys = lambda force=False: {"k1": (pk.n, pk.e)}
sys.argv = ["vsi_server.py"] + sys.argv[1:]
import vsi_server; vsi_server.main()
''' % (HERE, T + "/pub.pem"))
if PUB: open(T + "/pub.pem", "w").write(PUB)
if PEM:
    from cryptography.hazmat.primitives.asymmetric import rsa, padding
    from cryptography.hazmat.primitives import hashes
    RSA = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    open(T + "/rsa.pem", "w").write(RSA.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode())
    OTHER = rsa.generate_private_key(public_exponent=65537, key_size=2048)
def fbtok(key=None, kid="k1", **kw):
    now = int(time.time())
    c = {"iss": "https://securetoken.google.com/qx-proj", "aud": "qx-proj", "iat": now, "auth_time": now, "exp": now + 3600, "sub": "uid-1", "email": "fb@gmail.com", "email_verified": True, "name": "Fire Base", "firebase": {"sign_in_provider": "google.com"}}
    c.update(kw); e = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b"=").decode()
    si = e({"alg": "RS256", "kid": kid, "typ": "JWT"}) + "." + e(c)
    sig = (key or RSA).sign(si.encode(), padding.PKCS1v15(), hashes.SHA256())
    return si + "." + base64.urlsafe_b64encode(sig).rstrip(b"=").decode()
json.dump({"admin_name": "Admin", "admin_email": "admin@x.com", "admin_password": "senha-admin-forte-1", "base_url": "https://qxmind.exemplo"}, open(T + "/i.json", "w"))

def req(m, path, body=None, h=None, form=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30); hh = dict(h or {})
    if body is not None: d = json.dumps(body).encode(); hh["Content-Type"] = "application/json"
    elif form is not None: d = urllib.parse.urlencode(form).encode(); hh["Content-Type"] = "application/x-www-form-urlencoded"
    else: d = None
    c.request(m, path, d, hh); r = c.getresponse(); raw = r.read()
    try: j = json.loads(raw)
    except ValueError: j = {}
    return r.status, j, r.getheader("Location") or "", [v for k, v in r.getheaders() if k.lower() == "set-cookie"]
def ck(cookies, name):
    for c in cookies:
        m = re.match(name + r"=([^;]*)", c)
        if m: return m.group(1)
    return None
def code(claims): return base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
def start(p, nxt="gallery"):
    s, _, loc, cs = req("GET", "/api/auth/oauth/%s/start?next=%s" % (p, nxt))
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(loc).query)); return s, loc, q, ck(cs, "vsi_oa"), cs
def claims_g(q, **kw):
    c = {"iss": "https://accounts.google.com", "aud": "cid.apps.googleusercontent.com", "exp": int(time.time()) + 300, "nonce": q.get("nonce"), "sub": "g-1", "email": "nova@gmail.com", "email_verified": True, "name": "Nova Pessoa"}
    c.update(kw); return c
def me(sid):
    return req("GET", "/api/me", h={"Cookie": "vsi_sid=" + sid})[1].get("user", {})

proc = subprocess.Popen([sys.executable, T + "/run.py", "--port", str(PORT), "--data", D, "--unattended", T + "/i.json"], cwd=HERE, stdout=open(T + "/log", "w"), stderr=subprocess.STDOUT, env=dict(os.environ, QX_TEST_RSA=T + "/rsa.pem" if PEM else ""))
try:
    for _ in range(200):
        try:
            if req("GET", "/api/install/status")[1].get("installed"): break
        except OSError: pass
        time.sleep(.3)
    ok(req("GET", "/api/auth/oauth/providers")[1].get("providers") == [], "sem credenciais: nenhum botão aparece")
    s, loc, _, _, _ = start("google"); ok(s == 303 and loc.startswith("/static/learn.html?login_error=") and "configurado" in urllib.parse.unquote(loc), "sem credenciais: volta ao login com aviso", loc)
    s, j, _, cs = req("POST", "/api/auth/login", {"email": "admin@x.com", "password": "senha-admin-forte-1"}); A = {"Cookie": "vsi_sid=" + ck(cs, "vsi_sid"), "X-CSRF-Token": j.get("csrf", "")}
    vals = {"GOOGLE_CLIENT_ID": "cid.apps.googleusercontent.com", "GOOGLE_CLIENT_SECRET": "segredo-google"}
    if PEM: vals.update({"APPLE_SERVICES_ID": "pro.m3d.qxmind.web", "APPLE_TEAM_ID": "TEAM123", "APPLE_KEY_ID": "KEY123", "APPLE_PRIVATE_KEY": PEM})
    s, j, _, _ = req("PUT", "/api/admin/integrations", {"values": vals}, A); ok(s == 200, "administrador salva as credenciais (a chave .p8 com quebras de linha é aceita)", j)
    sec = [x for x in j.get("secrets", []) if x.get("name") in ("GOOGLE_CLIENT_SECRET", "APPLE_PRIVATE_KEY")]
    ok(sec and all(x["set"] and "segredo-google" not in json.dumps(x) and "BEGIN" not in json.dumps(x) and len(x["masked"]) < 12 for x in sec), "segredos não voltam para a tela", sec)
    pv = req("GET", "/api/auth/oauth/providers")[1]
    ok([p["id"] for p in pv["providers"]] == (["google", "apple"] if PEM else ["google"]) and pv["redirect_uris"]["google"] == "https://qxmind.exemplo/api/auth/oauth/google/callback", "botões aparecem e o endereço de retorno usa o domínio configurado", pv)

    s, loc, q, bind, cs = start("google")
    ok(s == 303 and loc.startswith("https://accounts.google.com/o/oauth2/v2/auth?") and q["client_id"] == "cid.apps.googleusercontent.com" and q["redirect_uri"].endswith("/google/callback") and q["state"] and q["nonce"] and bind, "início: vai ao Google com estado, nonce e cookie de vínculo", loc)
    ok(any("Secure" in c and "SameSite=None" in c and "HttpOnly" in c for c in cs if c.startswith("vsi_oa=")), "cookie de vínculo protegido (HttpOnly, Secure)", cs)
    cb = "/api/auth/oauth/google/callback?" + urllib.parse.urlencode({"state": q["state"], "code": code(claims_g(q))})
    s, _, loc, cs = req("GET", cb, h={"Cookie": "vsi_oa=" + bind}); sid = ck(cs, "vsi_sid")
    u = me(sid or "x"); ok(s == 303 and loc == "/static/learn.html" and u.get("email") == "nova@gmail.com" and u.get("role") == "req" and u.get("name") == "Nova Pessoa", "retorno: conta nova criada e sessão aberta na galeria", (s, loc, u))
    s, _, loc, _ = req("GET", cb, h={"Cookie": "vsi_oa=" + bind}); ok("login_error" in loc and "expirou" in urllib.parse.unquote(loc), "o mesmo retorno não pode ser reutilizado", loc)
    s, loc, q, bind, _ = start("google"); s, _, loc, cs = req("GET", "/api/auth/oauth/google/callback?" + urllib.parse.urlencode({"state": q["state"], "code": code(claims_g(q))}))
    ok("login_error" in loc and not ck(cs, "vsi_sid"), "retorno sem o cookie do mesmo navegador é recusado (CSRF de login)", loc)
    s, loc, q, bind, _ = start("google"); s, _, loc, cs = req("GET", "/api/auth/oauth/google/callback?" + urllib.parse.urlencode({"state": q["state"], "code": code(claims_g(q, nonce="outro"))}), h={"Cookie": "vsi_oa=" + bind})
    ok("login_error" in loc and "nonce" in urllib.parse.unquote(loc) and not ck(cs, "vsi_sid"), "nonce diferente é recusado", loc)
    s, loc, q, bind, _ = start("google"); s, _, loc, cs = req("GET", "/api/auth/oauth/google/callback?" + urllib.parse.urlencode({"state": q["state"], "code": code(claims_g(q, aud="outro-app"))}), h={"Cookie": "vsi_oa=" + bind})
    ok("login_error" in loc and not ck(cs, "vsi_sid"), "token emitido para outro aplicativo é recusado", loc)
    s, loc, q, bind, _ = start("google"); s, _, loc, cs = req("GET", "/api/auth/oauth/google/callback?" + urllib.parse.urlencode({"state": q["state"], "code": code(claims_g(q, sub="g-2", email="admin@x.com", email_verified=False))}), h={"Cookie": "vsi_oa=" + bind})
    ok("login_error" in loc and "verificado" in urllib.parse.unquote(loc) and not ck(cs, "vsi_sid"), "e-mail não verificado não entra em conta existente", loc)
    s, loc, q, bind, _ = start("google", "panel"); s, _, loc, cs = req("GET", "/api/auth/oauth/google/callback?" + urllib.parse.urlencode({"state": q["state"], "code": code(claims_g(q, sub="g-3", email="ADMIN@x.com"))}), h={"Cookie": "vsi_oa=" + bind})
    u = me(ck(cs, "vsi_sid") or "x"); ok(loc == "/#/dash" and u.get("role") == "adm" and u.get("email") == "admin@x.com", "e-mail verificado igual ao de uma conta existente: entra nela (painel)", (loc, u))
    s, loc, q, bind, _ = start("google"); s, _, loc, cs = req("GET", "/api/auth/oauth/google/callback?" + urllib.parse.urlencode({"state": q["state"], "code": code(claims_g(q, email="trocado@gmail.com"))}), h={"Cookie": "vsi_oa=" + bind})
    ok(me(ck(cs, "vsi_sid") or "x").get("email") == "nova@gmail.com", "a mesma conta Google volta para o mesmo usuário mesmo se o e-mail mudar")
    s, _, loc, _ = req("GET", "/api/auth/oauth/google/callback?error=access_denied&state=x"); ok("cancelada" in urllib.parse.unquote(loc), "cancelar no Google volta ao login com aviso", loc)
    req("PUT", "/api/admin/integrations", {"values": {"OAUTH_SIGNUP": "existing"}}, A)
    s, loc, q, bind, _ = start("google"); s, _, loc, cs = req("GET", "/api/auth/oauth/google/callback?" + urllib.parse.urlencode({"state": q["state"], "code": code(claims_g(q, sub="g-9", email="desconhecido@gmail.com"))}), h={"Cookie": "vsi_oa=" + bind})
    ok("login_error" in loc and "convite" in urllib.parse.unquote(loc) and not ck(cs, "vsi_sid"), "modo 'só contas existentes': desconhecido não cria conta", loc)
    req("PUT", "/api/admin/integrations", {"values": {"OAUTH_SIGNUP": ""}}, A)

    if PEM:
        s, loc, q, bind, _ = start("apple")
        ok(loc.startswith("https://appleid.apple.com/auth/authorize?") and q["response_mode"] == "form_post" and q["client_id"] == "pro.m3d.qxmind.web", "Apple: início com form_post e Services ID", loc)
        cl = {"iss": "https://appleid.apple.com", "aud": "pro.m3d.qxmind.web", "exp": int(time.time()) + 300, "nonce": q["nonce"], "sub": "001.apple", "email": "abc@privaterelay.appleid.com", "email_verified": "true"}
        s, j, loc, cs = req("POST", "/api/auth/oauth/apple/callback", form={"state": q["state"], "code": code(cl), "user": json.dumps({"name": {"firstName": "Maria", "lastName": "Silva"}})}, h={"Cookie": "vsi_oa=" + bind, "Origin": "https://appleid.apple.com"})
        u = me(ck(cs, "vsi_sid") or "x")
        ok(s == 303 and loc == "/static/learn.html" and u.get("name") == "Maria Silva" and u.get("email") == "abc@privaterelay.appleid.com", "Apple: retorno por POST vindo da Apple, client_secret ES256 conferido, nome salvo", (s, loc, j, u))
    else:
        print("  (Apple pulada: biblioteca cryptography ausente para gerar a chave de teste)")
    if PEM:
        s, j, _, _ = req("POST", "/api/auth/firebase", {"id_token": fbtok()}); ok(s == 400, "Firebase sem configuração: recusa", j)
        req("PUT", "/api/admin/integrations", {"values": {"FIREBASE_API_KEY": "AIzaFake", "FIREBASE_AUTH_DOMAIN": "qx-proj.firebaseapp.com", "FIREBASE_PROJECT_ID": "qx-proj", "FIREBASE_APP_ID": "1:2:web:3", "FIREBASE_PROVIDERS": "google,apple,microsoft"}}, A)
        c = http.client.HTTPConnection("127.0.0.1", PORT); c.request("GET", "/static/learn.html"); rr = c.getresponse(); rr.read(); csp = rr.getheader("Content-Security-Policy") or ""
        ok("https://qx-proj.firebaseapp.com" in csp and "identitytoolkit.googleapis.com" in csp and "apis.google.com" in csp, "CSP libera só o Firebase do projeto configurado", csp)
        pv = req("GET", "/api/auth/oauth/providers")[1]
        ok([(p["id"], p["via"]) for p in pv["providers"]] == [("google", "firebase"), ("microsoft", "firebase"), ("apple", "firebase")] and pv["firebase"]["projectId"] == "qx-proj", "com Firebase, os botões passam a usar o Firebase", pv)
        s, j, _, cs = req("POST", "/api/auth/firebase", {"id_token": fbtok(), "next": "panel"}); u = me(ck(cs, "vsi_sid") or "x")
        ok(s == 200 and j.get("next") == "/#/dash" and u.get("email") == "fb@gmail.com" and u.get("name") == "Fire Base", "Firebase: token válido abre a sessão e cria a conta", (s, j, u))
        for lab, tk in (("assinatura de outra chave", fbtok(OTHER)), ("outro projeto", fbtok(aud="outro", iss="https://securetoken.google.com/outro")), ("expirado", fbtok(exp=int(time.time()) - 10)),
                        ("chave desconhecida", fbtok(kid="zz")), ("adulterado", fbtok()[:-8] + "AAAAAAAA"), ("lixo", "abc.def")):
            s, j, _, cs = req("POST", "/api/auth/firebase", {"id_token": tk}); ok(s == 401 and not ck(cs, "vsi_sid"), "Firebase: recusa token " + lab, (s, j))
        s, j, _, cs = req("POST", "/api/auth/firebase", {"id_token": fbtok(sub="uid-2", email="admin@x.com", email_verified=False)}); ok(s == 401 and "verificado" in j.get("error", ""), "Firebase: e-mail não verificado não entra em conta existente", j)
        s, j, _, cs = req("POST", "/api/auth/firebase", {"id_token": fbtok(sub="uid-3", email="admin@x.com")}); ok(me(ck(cs, "vsi_sid") or "x").get("role") == "adm", "Firebase: e-mail verificado entra na conta existente")
        c = http.client.HTTPConnection("127.0.0.1", PORT); c.request("GET", "/static/vendor/firebase/firebase-auth-compat.js"); rr = c.getresponse(); ok(rr.status == 200 and len(rr.read()) > 100000, "SDK do Firebase servido pelo próprio servidor")
    import sqlite3
    s, j, _, _ = req("POST", "/api/auth/magic", {"email": "admin@x.com"}); ok(s == 400 and "configurado" in j.get("error", ""), "link por e-mail sem SMTP: avisa para usar a senha", j)
    req("PUT", "/api/admin/integrations", {"values": {"SMTP_HOST": "127.0.0.1", "SMTP_PORT": "9"}}, A)
    ok(req("GET", "/api/auth/oauth/providers")[1].get("magic") is True, "com SMTP, a tela oferece o link por e-mail")
    s1, j1, _, _ = req("POST", "/api/auth/magic", {"email": "admin@x.com", "next": "panel"}); s2, j2, _, _ = req("POST", "/api/auth/magic", {"email": "ninguem@x.com"})
    ok(s1 == s2 == 200 and j1 == j2, "resposta igual para e-mail cadastrado ou não (não revela contas)", (j1, j2))
    db = sqlite3.connect(D + "/vsi.db"); rows = db.execute("SELECT to_addr, body_text FROM mail_queue WHERE kind='login'").fetchall()
    ok(len(rows) == 1 and rows[0][0] == "admin@x.com" and "/static/learn.html?magic=" in rows[0][1], "só a conta existente recebe o e-mail, com o link", rows)
    tok = re.search(r"magic=([A-Za-z0-9_-]+)", rows[0][1]).group(1) if rows else ""
    ok(not db.execute("SELECT 1 FROM login_links WHERE token_hash=?", (tok,)).fetchone(), "o link não fica gravado em claro no banco")
    s, j, _, cs = req("POST", "/api/auth/magic/confirm", {"token": tok}); u = me(ck(cs, "vsi_sid") or "x")
    ok(s == 200 and j.get("next") == "/#/dash" and u.get("email") == "admin@x.com", "abrir o link e confirmar entra na conta", (s, j))
    s, j, _, cs = req("POST", "/api/auth/magic/confirm", {"token": tok}); ok(s == 401 and not ck(cs, "vsi_sid"), "o link só vale uma vez", j)
    req("POST", "/api/auth/magic", {"email": "admin@x.com"}); rows = db.execute("SELECT body_text FROM mail_queue WHERE kind='login' ORDER BY id DESC").fetchall()
    tok2 = re.search(r"magic=([A-Za-z0-9_-]+)", rows[0][0]).group(1); import hashlib
    db.execute("UPDATE login_links SET expires=1 WHERE token_hash=?", (hashlib.sha256(tok2.encode()).hexdigest(),)); db.commit()
    s, j, _, _ = req("POST", "/api/auth/magic/confirm", {"token": tok2}); ok(s == 401 and "expirou" in j.get("error", ""), "link vencido é recusado", j)
    s, j, _, _ = req("POST", "/api/auth/magic/confirm", {"token": "x" * 40}); ok(s == 401, "link inventado é recusado")
    for _ in range(4): s, j, _, _ = req("POST", "/api/auth/magic", {"email": "admin@x.com"})
    ok(s == 429, "pedidos repetidos de link são limitados", s)
    s, _, _, _ = req("POST", "/api/auth/login", {"email": "x"}, h={"Origin": "https://appleid.apple.com"}); ok(s == 403, "outras rotas continuam recusando origem externa")
finally:
    proc.send_signal(signal.SIGTERM)
    try: proc.wait(10)
    except Exception: proc.kill()
    if FAILS: print(open(T + "/log").read()[-3000:])
    shutil.rmtree(T, ignore_errors=True)
print("%d falha(s)" % FAILS); sys.exit(1 if FAILS else 0)
