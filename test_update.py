#!/usr/bin/env python3
"""deploy/qxmind-update.sh com um repositório git de verdade: atualiza, recusa pacote adulterado e desfaz versão quebrada."""
import json, os, re, shutil, signal, subprocess, sys, tempfile, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); PORT = 18995; FAILS = 0
def ok(c, l, x=""):
    global FAILS
    print("  " + ("OK    " if c else "FALHA ") + l + (("  " + str(x)[:400]) if not c else "")); FAILS += 0 if c else 1
if not shutil.which("git"): print("pulado: git ausente"); sys.exit(0)
T = tempfile.mkdtemp(prefix="up_"); O, P, D = T + "/origin", T + "/app", T + "/data"; GE = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
git = lambda *a: subprocess.run(["git", "-C", O] + list(a), check=True, capture_output=True, text=True, env=GE).stdout.strip()
ign = shutil.ignore_patterns("__pycache__", ".git", "node_modules", "data"); shutil.copytree(HERE, O, ignore=ign)
def release(msg, ver=None, sums=True, breaks=False):
    f = O + "/vsi_server.py"; s = open(f, encoding="utf-8").read()
    if ver: s = re.sub(r'VERSION = "[^"]+"', 'VERSION = "%s"' % ver, s, count=1)
    if breaks: s = s.replace("import vsi_update\n", "import vsi_update\nimport modulo_que_nao_existe\n")
    open(f, "w", encoding="utf-8").write(s)
    if sums: subprocess.run([sys.executable, "make_package.py", T + "/x.zip"], cwd=O, check=True, capture_output=True)
    else: open(O + "/static/app.css", "a").write("/* adulterado */")
    git("add", "-A"); git("commit", "-qm", msg); return git("rev-parse", "HEAD")
subprocess.run(["git", "init", "-q", "-b", "main", O], check=True); c1 = release("Versão inicial", "9.0.0")
shutil.copytree(O, P, ignore=ign); open(P + "/.commit", "w").write(c1); os.makedirs(D + "/update"); open(D + "/update/enabled", "w").close()
json.dump({"admin_name": "A", "admin_email": "a@x.com", "admin_password": "senha-admin-forte-1", "base_url": "http://127.0.0.1:%d" % PORT}, open(T + "/i.json", "w"))
R = T + "/restart.sh"; open(R, "w").write("#!/bin/bash\n[ -f %s/pid ] && kill $(cat %s/pid) 2>/dev/null; sleep 2\ncd %s || exit 1\nnohup %s vsi_server.py --port %d --data %s --unattended %s/i.json > %s/log 2>&1 9>&- &\necho $! > %s/pid\n" % (T, T, P, sys.executable, PORT, D, T, T, T)); os.chmod(R, 0o755)
open(T + "/c", "w").write("REPO=%s\nBRANCH=main\nPREFIX=%s\nDATA=%s\nSVC_USER=%s\nPORT=%d\nUNIT=x\nSRC=%s/src\nRESTART_CMD=%s\nLOCK_FILE=%s/lock\nHEALTH_TRIES=12\n" % (O, P, D, subprocess.getoutput("id -un"), PORT, T, R, T))
def up(*a): r = subprocess.run(["bash", HERE + "/deploy/qxmind-update.sh"] + list(a), capture_output=True, text=True, env=dict(os.environ, QXMIND_UPDATE_CONF=T + "/c"), timeout=200); return r, json.load(open(D + "/update/status.json", encoding="utf-8"))
def ver():
    for _ in range(60):
        try: return json.load(urllib.request.urlopen("http://127.0.0.1:%d/api/install/status" % PORT, timeout=3))["version"]
        except Exception: time.sleep(.5)
try:
    subprocess.run([R]); ok(ver() == "9.0.0", "servidor na versão inicial")
    for _ in range(200):
        if os.path.exists(D + "/INSTALL_REPORT.json"): break
        time.sleep(.3)
    _, s = up("check"); ok(s["state"] == "ok" and not s["has_update"], "sem novidades: sistema atualizado", s)
    c2 = release("Nova função de teste", "9.1.0"); _, s = up("check"); ok(s["has_update"] and s["available_version"] == "9.1.0" and any("Nova função" in x for x in s["changes"]) and ver() == "9.0.0", "encontra a versão nova e lista as mudanças, sem instalar", s)
    open(D + "/update/request", "w").write("apply\n"); r, s = up("request"); ok(s["state"] == "ok" and "9.1.0" in s["message"] and ver() == "9.1.0" and not os.path.exists(D + "/update/request"), "botão Atualizar: instala, reinicia e limpa o pedido", (s, r.stderr))
    ok(open(P + "/.commit").read().strip() == c2 and [f for f in os.listdir(D + "/backups") if f.endswith(".db")], "commit registrado e backup do banco feito antes")
    open(D + "/update/request", "w").write("apply; touch %s/invadido\n" % T); up("request"); ok(not os.path.exists(T + "/invadido"), "texto estranho no pedido não é executado")
    release("Adulterada", "9.2.0", sums=False); r, s = up("apply"); ok(r.returncode == 1 and s["state"] == "error" and "integridade" in s["message"] and ver() == "9.1.0", "pacote que não confere é recusado e nada muda", s)
    release("Quebrada", "9.3.0", breaks=True); r, s = up("apply"); ok(s["state"] == "rolledback" and ver() == "9.1.0" and open(P + "/.commit").read().strip() == c2, "versão que não inicia: a anterior volta sozinha", (s, r.stderr))
    j = json.load(urllib.request.urlopen("http://127.0.0.1:%d/api/health" % PORT)); ok(j["installed"] and j["db"] == "ok", "dados intactos depois de tudo")
finally:
    try: os.kill(int(open(T + "/pid").read()), signal.SIGTERM)
    except Exception: pass
    time.sleep(.5); shutil.rmtree(T, ignore_errors=True)
print("\n" + ("TODOS OS TESTES PASSARAM" if not FAILS else "%d FALHA(S)" % FAILS)); sys.exit(1 if FAILS else 0)
