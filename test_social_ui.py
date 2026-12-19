#!/usr/bin/env python3
"""Interface social da galeria contra o servidor real (IA e SMTP falsos): sessões admin → alice → bob."""
import http.client, json, os, shutil, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "tests"))
import fakes
PORT = 18991; FAILS = 0
def call(m, p, b=None, ck=None, csrf=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=120); h = {}
    if ck: h["Cookie"] = ck
    if csrf: h["X-CSRF-Token"] = csrf
    d = json.dumps(b).encode() if b is not None else None
    if d: h["Content-Type"] = "application/json"; h["Content-Length"] = str(len(d))
    c.request(m, p, d, h); r = c.getresponse(); body = r.read(); sc = r.getheader("Set-Cookie")
    return r.status, (json.loads(body) if body[:1] in b"{[" else body), (sc.split(";")[0] if sc else None)
tmp = tempfile.mkdtemp(prefix="sui_"); data = os.path.join(tmp, "data"); spec = os.path.join(tmp, "i.json")
json.dump({"admin_name": "Admin", "admin_email": "admin@x.com", "admin_password": "senha-admin-forte-1", "base_url": "http://127.0.0.1:%d" % PORT}, open(spec, "w"))
env = dict(os.environ, VSI_SOCIAL_TICK="1"); [env.pop(k) for k in list(env) if k.startswith(("GEMINI", "OPENAI", "SMTP", "AGORA", "ANTHROPIC", "POLLINATIONS"))]
srv = subprocess.Popen([sys.executable, os.path.join(HERE, "vsi_server.py"), "--port", str(PORT), "--data", data, "--unattended", spec], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, cwd=HERE)
AI, SM = fakes.AIFake(), fakes.SMTPFake()
try:
    for _ in range(300):
        if os.path.exists(os.path.join(data, "INSTALL_REPORT.json")): break
        time.sleep(0.3)
    s, j, ck = call("POST", "/api/auth/login", {"email": "admin@x.com", "password": "senha-admin-forte-1"}); csrf = j["csrf"]
    for n, e in (("Alice Autora", "alice@x.com"), ("Bruno Residente", "bob@x.com")): call("POST", "/api/admin/users", {"name": n, "email": e, "password": "senha-temp-123"}, ck, csrf)
    us = {u["email"]: u for u in call("GET", "/api/admin/users", None, ck)[1]["users"]}
    call("PUT", "/api/admin/users/%d" % us["alice@x.com"]["id"], {"learn_role": "author"}, ck, csrf)
    call("PUT", "/api/admin/integrations", {"values": {"GEMINI_API_KEY": "FAKE-G1-secreta-aaaa", "GEMINI_BASE_URL": AI.base, "SMTP_HOST": "127.0.0.1", "SMTP_PORT": str(SM.port), "SMTP_SECURE": "false", "SMTP_USER": "u@exemplo.com", "SMTP_PASS": "senha-do-teste",
                                                          "MAIL_FROM": "info@exemplo.com", "AGORA_APP_ID": "a" * 32, "AGORA_APP_CERTIFICATE": "b" * 32}}, ck, csrf)
    for step, email, pw in (("admin", "admin@x.com", "senha-admin-forte-1"), ("alice", "alice@x.com", "senha-temp-123"), ("bob", "bob@x.com", "senha-temp-123")):
        e = dict(env, STEP=step, PORT=str(PORT), EMAIL=email, PASSWORD=pw)
        r = subprocess.run(["node", os.path.join(HERE, "tests", "e2e_social_ui.js")], env=e, capture_output=True, text=True, timeout=180, cwd=HERE)
        print(r.stdout.rstrip())
        if r.returncode != 0: print(r.stderr[-900:]); FAILS += 1
finally:
    srv.terminate(); srv.wait(timeout=10); shutil.rmtree(tmp, ignore_errors=True)
print("\n" + ("INTERFACE SOCIAL: TODOS OS PASSOS PASSARAM" if not FAILS else "%d PASSO(S) COM FALHA" % FAILS)); sys.exit(1 if FAILS else 0)
