#!/usr/bin/env python3
"""Roda TODAS as verificações automáticas da versão web e imprime um resumo.  Uso: python3 run_tests.py"""
import ast, glob, json, os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROWS = []

def run(name, argv, cwd=HERE, timeout=600):
    t0 = time.time()
    try:
        r = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=timeout); out = (r.stdout or "") + (r.stderr or ""); rc = r.returncode
    except subprocess.TimeoutExpired:
        out, rc = "tempo esgotado", 1
    ok = len(re.findall(r"^\s*OK\b", out, re.M)); bad = len(re.findall(r"^\s*FALHA\b", out, re.M))
    ROWS.append((name, rc == 0 and bad == 0, ok, bad, time.time() - t0, out if rc else ""))
    print(("✓ " if ROWS[-1][1] else "✗ ") + name + (" — %d verificações" % ok if ok else ""), flush=True)

def static_audit():
    problems = []
    for f in glob.glob(os.path.join(HERE, "*.py")) + glob.glob(os.path.join(HERE, "tests", "*.py")):
        try: ast.parse(open(f, encoding="utf-8").read(), feature_version=(3, 8))
        except SyntaxError as e: problems.append("%s: %s" % (os.path.basename(f), e))
    for f in glob.glob(os.path.join(HERE, "static", "*.js")) + glob.glob(os.path.join(HERE, "tests", "*.js")) + glob.glob(os.path.join(HERE, "apps", "*", "*.js")):
        r = subprocess.run(["node", "--check", f], capture_output=True, text=True)
        if r.returncode: problems.append(os.path.relpath(f, HERE) + ": " + r.stderr.strip()[:120])
    for f in glob.glob(os.path.join(HERE, "static", "*.webmanifest")) + glob.glob(os.path.join(HERE, "apps", "*", "*.json")):
        try: json.load(open(f, encoding="utf-8"))
        except Exception as e: problems.append(os.path.basename(f) + ": " + str(e))
    for f in ("install.sh", "deploy-vps.sh", "deploy/qxmind-update.sh"):
        r = subprocess.run(["bash", "-n", os.path.join(HERE, f)], capture_output=True, text=True)
        if r.returncode: problems.append(f + ": " + r.stderr.strip()[:120])
    for f in ("index.html", "install.html", "learn.html"):
        h = open(os.path.join(HERE, "static", f), encoding="utf-8").read()
        if re.search(r"<script(?![^>]*\bsrc=)[^>]*>", h) or re.search(r"\son(click|change|load|error|submit)=", h): problems.append(f + ": script/evento inline (a CSP bloqueia)")
        for ref in re.findall(r'(?:src|href)="(/static/[^"#?]+)"', h):
            if not os.path.exists(os.path.join(HERE, ref.lstrip("/"))): problems.append("%s: arquivo ausente %s" % (f, ref))
    print(("✓ " if not problems else "✗ ") + "auditoria estática (sintaxe Python 3.8 e JS, JSON, CSP, referências)" + ("" if not problems else "\n   " + "\n   ".join(problems)), flush=True)
    ROWS.append(("auditoria estática", not problems, 0, len(problems), 0, "\n".join(problems)))

if __name__ == "__main__":
    static_audit()
    run("instalador e dependências (test_env.py)", [sys.executable, "test_env.py"])
    run("API do servidor (test_api.py)", [sys.executable, "test_api.py"])
    run("primeira execução: instalação automática, certificado, backup (test_install.py)", [sys.executable, "test_install.py"])
    run("pacote de instalação: install.sh, serviço, nginx, integridade (test_package.py)", [sys.executable, "test_package.py"], timeout=900)
    run("tela do instalador com certificado", ["node", "tests/installer_ui.js"])
    run("cofre de credenciais + IA com contingência (test_integrations.py)", [sys.executable, "test_integrations.py"])
    run("e-mail (principal/reserva/fila/IMAP) + vídeo (token Agora/Jitsi) (test_mail_video.py)", [sys.executable, "test_mail_video.py"])
    run("rede social: API, permissões, eventos, notificações (test_social.py)", [sys.executable, "test_social.py"], timeout=900)
    run("rede social: interface da galeria contra o servidor real (test_social_ui.py)", [sys.executable, "test_social_ui.py"], timeout=900)
    run("avatares, prévias, imagens, presença, notificações, transcrição (test_studio.py)", [sys.executable, "test_studio.py"])
    run("gamificação: validadores, tentativas de burla, rubricas, ranking (test_game.py)", [sys.executable, "test_game.py"])
    run("entrar com Google e Apple: estado, nonce, vínculo de contas, ES256 (test_oauth.py)", [sys.executable, "test_oauth.py"])
    run("atualização pelo repositório: integridade, backup, reversão (test_update.py)", [sys.executable, "test_update.py"])
    run("web ponta a ponta: servidor real + galeria + painel (test_web_e2e.py)", [sys.executable, "test_web_e2e.py"])
    src = os.path.join(HERE, "qxmind_src")
    run("galeria: montagem a partir dos fontes", [sys.executable, "build.py"], src)
    for t in ("t_engine", "t_graph", "t_player", "t_infer", "t_contrast", "t_canvas", "t_i18n", "t_app", "t_up2", "t_mobile"):
        run("galeria: " + t, ["node", t + ".js"], src, 180)
    run("galeria em navegador real: aviso médico, contraste, mapa, celular (tests/browser_ui.py)", [sys.executable, "tests/browser_ui.py"])
    run("app desktop (lógica)", ["node", "test.js"], os.path.join(HERE, "apps", "desktop"))
    run("app mobile (configuração)", ["node", "scripts/test.js"], os.path.join(HERE, "apps", "mobile"))
    tot_ok = sum(r[2] for r in ROWS); bad = [r for r in ROWS if not r[1]]
    print("\n%d suítes, %d verificações com resultado OK, %d suíte(s) com falha" % (len(ROWS), tot_ok, len(bad)))
    for r in bad: print("\n--- %s ---\n%s" % (r[0], r[5][-1500:]))
    sys.exit(1 if bad else 0)
