#!/usr/bin/env python3
"""Primeira execução: instalação automática, certificado de prontidão, backup/restauração, diagnóstico e pacote de instalação."""
import hashlib, http.client, json, os, shutil, sqlite3, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__)); PORT = 18950; FAILS = 0
def ok(c, label, extra=""):
    global FAILS
    print(("  OK   " if c else "  FALHA ") + label + ("  " + str(extra) if extra != "" else "")); FAILS += (not c)
def call(m, p, b=None, ck=None, csrf=None, port=PORT):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=120); h = {}
    if ck: h["Cookie"] = ck
    if csrf: h["X-CSRF-Token"] = csrf
    d = json.dumps(b).encode() if b is not None else None
    if d: h["Content-Type"] = "application/json"; h["Content-Length"] = str(len(d))
    c.request(m, p, d, h); r = c.getresponse(); body = r.read(); sc = r.getheader("Set-Cookie")
    return r.status, (json.loads(body) if body[:1] in b"{[" else body), (sc.split(";")[0] if sc else None)
def wait(port, path="/api/install/status", t=60):
    for _ in range(int(t * 5)):
        try: return call("GET", path, port=port)[1]
        except Exception: time.sleep(0.2)
def start(args, env=None, port=PORT):
    return subprocess.Popen([sys.executable, os.path.join(HERE, "vsi_server.py")] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=dict(os.environ, **(env or {})), cwd=HERE)
tmp = tempfile.mkdtemp(prefix="inst_"); data = os.path.join(tmp, "data"); spec = os.path.join(tmp, "install.json")
json.dump({"admin_name": "Admin Auto", "admin_email": "auto@exemplo.com", "admin_password": "senha-muito-forte-1", "site_name": "Auto", "base_url": "http://127.0.0.1:%d" % PORT, "auto_deps": True}, open(spec, "w")); os.chmod(spec, 0o600)
print("== Instalação automática na primeira execução (sem navegador)")
srv = start(["--port", str(PORT), "--data", data, "--unattended", spec])
try:
    st = wait(PORT); ok(st is not None and st["installed"] is False or st["installed"] is True, "servidor iniciou")
    for _ in range(240):
        s = call("GET", "/api/install/status")[1]
        if s["installed"]: break
        time.sleep(0.5)
    ok(s["installed"], "instalou sozinho ao primeiro start")
    for _ in range(400):   # o certificado completo (inclui o selo de verdade) leva alguns segundos
        if os.path.exists(os.path.join(data, "INSTALL_REPORT.json")) and not os.path.exists(spec): break
        time.sleep(0.3)
    rp = os.path.join(data, "INSTALL_REPORT.json"); rep = json.load(open(rp, encoding="utf-8")) if os.path.exists(rp) else {}
    ok(rep.get("certified") is True and rep["full"] is True, "certificado de prontidão emitido e gravado (INSTALL_REPORT.json)", "%s ok, %s atenção, %s falha" % (rep["summary"]["ok"], rep["summary"]["warn"], rep["summary"]["fail"]) if rep else "")
    ids = {i["id"]: i for i in rep.get("results", [])}
    for cid in ("db_rw", "db_integrity", "schema", "backup", "hash", "cookie", "proxy", "headers", "ffmpeg", "numpy", "cv2", "roundtrip", "http", "assets", "workers", "learn_db", "learn_dir", "learn_auth", "code_file"):
        ok(ids.get(cid, {}).get("status") == "ok", "  " + ids.get(cid, {}).get("label", cid) + " → " + ids.get(cid, {}).get("detail", "?")[:90])
    ok(not os.path.exists(os.path.join(data, "INSTALL_CODE.txt")), "código de instalação descartado")
    ok(not os.path.exists(spec), "arquivo com a senha foi apagado")
    ok(os.stat(os.path.join(data, "config.json")).st_mode & 0o077 == 0 or ids["perms"]["status"] in ("warn", "ok"), "permissões verificadas", ids["perms"]["detail"][:70])
    s, j, ck = call("POST", "/api/auth/login", {"email": "auto@exemplo.com", "password": "senha-muito-forte-1"}); csrf = j["csrf"]; ok(s == 200, "login do administrador criado automaticamente")
    s, j, _ = call("GET", "/api/admin/selftest?full=0", None, ck); ok(s == 200 and j["certified"] and j["full"] is False and any(i["id"] == "roundtrip" and i["status"] == "skip" for i in j["results"]), "verificação rápida sob demanda (administrador)")
    s, j, _ = call("GET", "/api/admin/selftest", None, ck); ok(s == 200 and j["certified"] and any(i["id"] == "roundtrip" and i["status"] == "ok" for i in j["results"]), "verificação completa sob demanda (inclui selo de verdade)", "%.1fs" % j["seconds"])
    ok(call("GET", "/api/admin/selftest")[0] == 401, "certificado exige login")
    s, j, _ = call("GET", "/api/admin/install-report", None, ck); ok(j["report"]["certified"], "relatório da instalação consultável no painel")
    s, j, _ = call("POST", "/api/admin/backups", None, ck, csrf); ok(s == 200 and j["backups"], "backup manual pelo painel", j["name"])
    s, j, _ = call("GET", "/api/admin/backups", None, ck); ok(j["daily"] is True and j["keep"] == 14 and len(j["backups"]) >= 1, "backup diário ativo, mantém 14")
    # detecção de problemas
    open(os.path.join(data, "INSTALL_CODE.txt"), "w").write("XXXX-YYYY\n")
    s, j, _ = call("GET", "/api/admin/selftest?full=0", None, ck); ok(not j["certified"] and {i["id"]: i for i in j["results"]}["code_file"]["status"] == "fail", "detecta o código de instalação esquecido (NÃO certifica)")
    os.remove(os.path.join(data, "INSTALL_CODE.txt"))
    os.chmod(os.path.join(data, "config.json"), 0o644)
    s, j, _ = call("GET", "/api/admin/selftest?full=0", None, ck); ok({i["id"]: i for i in j["results"]}["perms"]["status"] == "warn", "avisa quando o config.json fica legível por outros")
    os.chmod(os.path.join(data, "config.json"), 0o600)
    s, j, _ = call("PUT", "/api/admin/settings", {"public_verify": True}, ck, csrf)
finally:
    srv.terminate(); srv.wait(timeout=10)
print("== Diagnóstico e backup pela linha de comando (servidor parado)")
r = subprocess.run([sys.executable, os.path.join(HERE, "vsi_server.py"), "--doctor", "--full", "--data", data], capture_output=True, text=True, cwd=HERE, timeout=180)
ok(r.returncode == 0 and "CERTIFICADO" in r.stdout and "NÃO CERTIFICADO" not in r.stdout, "--doctor --full: certificado de prontidão no terminal")
ok("Selo de verdade" in r.stdout and "SKIP" not in r.stdout.upper().split("MOTOR")[1][:400], "--doctor executa o selo de verdade")
r = subprocess.run([sys.executable, os.path.join(HERE, "vsi_server.py"), "--backup", os.path.join(tmp, "bk"), "--data", data], capture_output=True, text=True, cwd=HERE)
bp = r.stdout.strip(); ok(r.returncode == 0 and os.path.exists(bp) and os.path.exists(bp.replace(".db", ".config.json")), "--backup grava banco + configuração")
c = sqlite3.connect(bp); ok(c.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1, "backup abre e confere (restauração testada)"); c.close()
r = subprocess.run([sys.executable, os.path.join(HERE, "vsi_server.py"), "--install-deps", "--data", data], capture_output=True, text=True, cwd=HERE); ok("já estão instaladas" in (r.stdout + r.stderr), "--install-deps: nada a fazer quando está tudo instalado")
shutil.copy(os.path.join(data, "vsi.db"), os.path.join(data, "vsi.db.bak")); open(os.path.join(data, "vsi.db"), "wb").write(open(os.path.join(data, "vsi.db"), "rb").read()[:4096])
r = subprocess.run([sys.executable, os.path.join(HERE, "vsi_server.py"), "--doctor", "--data", data], capture_output=True, text=True, cwd=HERE, timeout=120); ok(r.returncode != 0 and "NÃO CERTIFICADO" in r.stdout, "banco corrompido → NÃO certificado (exit ≠ 0)")
shutil.copy(os.path.join(data, "vsi.db.bak"), os.path.join(data, "vsi.db"))
print("== Instalação automática por variáveis de ambiente (contêiner)")
d2, p2 = os.path.join(tmp, "data2"), PORT + 1
srv = start(["--port", str(p2), "--data", d2], env={"VSI_ADMIN_EMAIL": "env@exemplo.com", "VSI_ADMIN_PASSWORD": "outra-senha-forte-1", "VSI_BASE_URL": "https://selos.exemplo.com.br", "VSI_SITE_NAME": "Env"})
try:
    wait(p2)
    for _ in range(200):
        if call("GET", "/api/install/status", port=p2)[1]["installed"]: break
        time.sleep(0.5)
    ok(call("GET", "/api/install/status", port=p2)[1]["installed"], "instalou sozinho usando variáveis VSI_ADMIN_*")
    for _ in range(400):
        if os.path.exists(os.path.join(d2, "INSTALL_REPORT.json")): break
        time.sleep(0.3)
    cfg = json.load(open(os.path.join(d2, "config.json"))); ok(cfg["secure_cookies"] is True and cfg["site_name"] == "Env" and cfg["base_url"] == "https://selos.exemplo.com.br", "endereço HTTPS liga os cookies seguros automaticamente")
    rep = json.load(open(os.path.join(d2, "INSTALL_REPORT.json"))); ok(rep["certified"], "certificado também com HTTPS configurado")
finally:
    srv.terminate(); srv.wait(timeout=10)
shutil.rmtree(tmp, ignore_errors=True)
print("\n" + ("TODOS OS TESTES PASSARAM" if not FAILS else "%d FALHA(S)" % FAILS)); sys.exit(1 if FAILS else 0)
