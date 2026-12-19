#!/usr/bin/env python3
"""Ponta a ponta da versão web: servidor real + galeria (learn.js) com contas, perfis, vídeos e selos de verdade."""
import http.client, json, os, shutil, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); PORT = 18940
def call(m, p, b=None, ck=None, csrf=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=120); h = {}
    if ck: h["Cookie"] = ck
    if csrf: h["X-CSRF-Token"] = csrf
    d = json.dumps(b).encode() if b is not None else None
    if d: h["Content-Type"] = "application/json"; h["Content-Length"] = str(len(d))
    c.request(m, p, d, h); r = c.getresponse(); body = r.read(); sc = r.getheader("Set-Cookie")
    return r.status, (json.loads(body) if body[:1] in b"{[" else body), (sc.split(";")[0] if sc else None)
data = tempfile.mkdtemp(prefix="e2e_"); fails = 0
srv = subprocess.Popen([sys.executable, os.path.join(HERE, "vsi_server.py"), "--port", str(PORT), "--data", data], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
try:
    for _ in range(60):
        try: call("GET", "/api/install/status"); break
        except Exception: time.sleep(0.2)
    code = open(os.path.join(data, "INSTALL_CODE.txt")).read().strip()
    s, j, _ = call("POST", "/api/install", {"code": code, "site_name": "E2E", "base_url": "http://127.0.0.1:%d" % PORT, "admin_name": "Admin", "admin_email": "admin@e2e.com", "admin_password": "senha-forte-123", "max_upload_mb": 100})
    assert s == 200, j
    s, j, ck = call("POST", "/api/auth/login", {"email": "admin@e2e.com", "password": "senha-forte-123"}); csrf = j["csrf"]
    for n, e, lr in (("Autora", "autora@e2e.com", "author"), ("Estagiário", "estag@e2e.com", None)):
        call("POST", "/api/admin/users", {"name": n, "email": e, "password": "senha-temp-123"}, ck, csrf)
    us = {u["email"]: u for u in call("GET", "/api/admin/users", None, ck)[1]["users"]}
    s, j, _ = call("PUT", "/api/admin/users/%d" % us["autora@e2e.com"]["id"], {"learn_role": "author"}, ck, csrf); assert s == 200, j
    plan = [("admin", "admin@e2e.com", "senha-forte-123"), ("author", "autora@e2e.com", "senha-temp-123"), ("intern", "estag@e2e.com", "senha-temp-123"), ("admin2", "admin@e2e.com", "senha-forte-123")]
    for step, email, pw in plan:
        env = dict(os.environ, STEP=step, PORT=str(PORT), EMAIL=email, PASSWORD=pw)
        r = subprocess.run(["node", os.path.join(HERE, "tests", "e2e_gallery.js")], env=env, capture_output=True, text=True, timeout=120, cwd=HERE)
        print(r.stdout.rstrip()); 
        if r.returncode != 0: print(r.stderr[-800:]); fails += 1
    # ---- painel de selos (SPA) contra o servidor real, com um selo de verdade
    sys.path.insert(0, HERE); import vsi_stego as vs, urllib.parse
    vid = os.path.join(data, "demo.mp4"); vs.make_demo_video(vid, seconds=2, size=(640, 360))
    s, j, rck = call("POST", "/api/auth/login", {"email": "estag@e2e.com", "password": "senha-temp-123"}); rcsrf = j["csrf"]
    badge = call("GET", "/api/badges", None, ck, csrf)[1]["badges"][0]["id"]
    meta = urllib.parse.quote(json.dumps({"fileName": "meu video.mp4", "badge_id": badge, "purpose": "E2E", "robust": "std", "declare": True}))
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=120); c.request("POST", "/api/stamps/upload", open(vid, "rb").read(), {"Cookie": rck, "X-CSRF-Token": rcsrf, "X-Meta": meta, "Content-Type": "application/octet-stream", "Content-Length": str(os.path.getsize(vid))}); r = c.getresponse(); up = json.loads(r.read()); assert r.status == 200, up
    call("POST", "/api/stamps/%d/approve" % up["id"], None, ck, csrf)
    for _ in range(300):
        x = call("GET", "/api/stamps", None, ck)[1]["stamps"][0]
        if x["status"] in ("active", "failed"): break
        time.sleep(0.5)
    print("  selo de teste processado no servidor:", x["status"]); assert x["status"] == "active", x
    pub = x["public_id"]
    for step, email, pw in (("admin", "admin@e2e.com", "senha-forte-123"), ("req", "estag@e2e.com", "senha-temp-123"), ("visitor", "", "")):
        env = dict(os.environ, STEP=step, PORT=str(PORT), EMAIL=email, PASSWORD=pw, PUBID=pub)
        r = subprocess.run(["node", os.path.join(HERE, "tests", "e2e_platform.js")], env=env, capture_output=True, text=True, timeout=120, cwd=HERE)
        print(r.stdout.rstrip())
        if r.returncode != 0: print(r.stderr[-800:]); fails += 1
    s, j, _ = call("GET", "/api/health"); print("  servidor saudável ao final:", j.get("ok"))
finally:
    srv.terminate(); shutil.rmtree(data, ignore_errors=True)
print("\n" + ("WEB E2E: TODOS OS PASSOS PASSARAM" if not fails else "%d PASSO(S) COM FALHA" % fails)); sys.exit(1 if fails else 0)
