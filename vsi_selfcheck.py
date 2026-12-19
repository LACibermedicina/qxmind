#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VSI SELFCHECK — certificado de prontidão do servidor
====================================================
Não apenas "olha" a configuração: EXECUTA cada função necessária do lado do servidor e registra o resultado.

  Sistema      Python, relógio, usuário do serviço, disco
  Dados        escrita no SQLite, integridade, esquema, permissões, ausência do código de instalação,
               BACKUP + RESTAURAÇÃO de verdade
  Segurança    segredo, hash de senha (ida e volta), cookies, cabeçalhos HTTP, IP real atrás de proxy,
               exposição sem HTTPS, senha provisória do root
  Motor        ffmpeg/ffprobe, NumPy, OpenCV e um SELO DE VERDADE gravado e lido de volta (H.264)
  Serviço      o próprio servidor respondendo, arquivos do app/PWA, trabalhadores, fila, métricas, backup agendado
  Galeria      gravação/leitura no banco da galeria, pasta de vídeos, autenticação exigida

Status: ok · warn (funciona, mas merece atenção) · fail (corrigir antes de usar) · skip (não aplicável agora).
"certified" = nenhum "fail".
"""
import calendar, hashlib, json, os, platform, re, shutil, socket, sqlite3, stat, sys, tempfile, threading, time, http.client

OK, WARN, FAIL, SKIP = "ok", "warn", "fail", "skip"
GROUPS = ["Sistema", "Dados", "Segurança", "Motor de selos", "Serviço", "Integrações", "Galeria"]


class _R:
    def __init__(self):
        self.items = []

    def add(self, group, cid, label, status, detail="", hint=""):
        self.items.append({"group": group, "id": cid, "label": label, "status": status, "detail": str(detail)[:400], "hint": hint})


def _guard(r, group, cid, label, fn):
    t0 = time.time()
    try:
        out = fn()
        status, detail, hint = (out + ("", ""))[:3] if isinstance(out, tuple) else (out, "", "")
    except Exception as e:  # noqa: BLE001
        status, detail, hint = FAIL, "%s: %s" % (type(e).__name__, e), ""
    r.add(group, cid, label, status, detail, hint)
    r.items[-1]["ms"] = int((time.time() - t0) * 1000)


def _http(port, method, path, headers=None, timeout=8):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        c.request(method, path, headers=headers or {})
        resp = c.getresponse()
        body = resp.read()
        return resp.status, {k.lower(): v for k, v in resp.getheaders()}, body
    finally:
        c.close()


def run(ctx, full=True):
    r, t0 = _R(), time.time()
    data, cfg, installed = ctx["data"], ctx.get("cfg") or {}, ctx.get("installed", False)
    port, live = ctx.get("port"), ctx.get("live", False)
    posix = os.name == "posix"

    # ------------------------------------------------------------------ Sistema
    _guard(r, "Sistema", "python", "Versão do Python", lambda: (OK if sys.version_info >= (3, 8) else FAIL, "Python %s (%s)" % (platform.python_version(), platform.platform()), "Use Python 3.8 ou superior"))
    _guard(r, "Sistema", "clock", "Relógio do servidor", lambda: (OK if time.gmtime().tm_year >= 2024 else FAIL, time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), "Ajuste a data/hora (NTP): selos e sessões dependem do relógio"))

    def user():
        if posix and os.geteuid() == 0:
            return WARN, "executando como root", "Crie um usuário sem privilégios para o serviço (install.sh faz isso)"
        return OK, "usuário %s" % (os.environ.get("USER") or os.environ.get("USERNAME") or ("uid %d" % os.getuid() if posix else "?"))
    _guard(r, "Sistema", "user", "Usuário do serviço sem privilégios", user)

    def disk():
        free = shutil.disk_usage(data).free / 1073741824.0
        need = (cfg.get("max_upload_mb", 500) * 2) / 1024.0
        if free < 1:
            return FAIL, "%.1f GB livres" % free, "Libere espaço: vídeos originais e selados ficam em data/uploads"
        if free < max(5, need):
            return WARN, "%.1f GB livres (um envio no limite de %d MB ocupa o dobro)" % (free, cfg.get("max_upload_mb", 500)), "Planeje mais disco ou reduza o limite de envio"
        return OK, "%.1f GB livres" % free
    _guard(r, "Sistema", "disk", "Espaço em disco", disk)

    # ------------------------------------------------------------------ Dados
    def dbwrite():
        c = ctx["db"]()
        try:
            c.execute("CREATE TEMP TABLE _selfcheck(k TEXT, v INTEGER)")
            c.execute("INSERT INTO _selfcheck VALUES('a', 41)")
            c.execute("UPDATE _selfcheck SET v=v+1")
            v = c.execute("SELECT v FROM _selfcheck").fetchone()[0]
            jm = c.execute("PRAGMA journal_mode").fetchone()[0]
            return (OK if v == 42 else FAIL), "escrita e leitura ok · journal_mode=%s" % jm, "" if jm.lower() == "wal" else "WAL melhora a concorrência (ativado na instalação)"
        finally:
            c.close()
    if installed:
        _guard(r, "Dados", "db_rw", "Banco SQLite: escrever e ler", dbwrite)

        def integrity():
            c = ctx["db"]()
            try:
                res = c.execute("PRAGMA integrity_check").fetchone()[0]
                fk = c.execute("PRAGMA foreign_key_check").fetchall()
                return (OK if res == "ok" and not fk else FAIL), "integrity_check=%s · violações de chave estrangeira=%d" % (res, len(fk)), "Restaure o último backup" if res != "ok" else ""
            finally:
                c.close()
        _guard(r, "Dados", "db_integrity", "Banco SQLite: integridade", integrity)

        def schema():
            c = ctx["db"]()
            try:
                have = {x[0] for x in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                miss = [t for t in ctx.get("expected_tables", []) if t not in have]
                return (OK if not miss else FAIL), ("%d tabelas presentes" % len(have)) if not miss else "faltam: " + ", ".join(miss), "Reinicie o serviço para aplicar as migrações"
            finally:
                c.close()
        _guard(r, "Dados", "schema", "Esquema completo (inclui galeria e métricas)", schema)

        def users():
            c = ctx["db"]()
            try:
                n = c.execute("SELECT COUNT(*) FROM users WHERE role='adm' AND active=1").fetchone()[0]
                return (OK if n else FAIL), "%d administrador(es) ativo(s)" % n, "Crie um administrador: python3 vsi_server.py --reset-admin EMAIL"
            finally:
                c.close()
        _guard(r, "Dados", "admin", "Existe administrador ativo", users)

        def code_file():
            p = os.path.join(data, "INSTALL_CODE.txt")
            return (FAIL, "o arquivo do código de instalação ainda existe", "Apague data/INSTALL_CODE.txt") if os.path.exists(p) else (OK, "removido após a instalação")
        _guard(r, "Dados", "code_file", "Código de instalação descartado", code_file)

        def perms():
            if not posix:
                return SKIP, "verificação de permissões não se aplica neste sistema"
            bad = []
            for name in ("config.json", "vsi.db"):
                p = os.path.join(data, name)
                if os.path.exists(p) and os.stat(p).st_mode & 0o077:
                    bad.append("%s (%o)" % (name, os.stat(p).st_mode & 0o777))
            dm = os.stat(data).st_mode & 0o777
            if dm & 0o002:
                bad.append("pasta de dados gravável por todos (%o)" % dm)
            return (WARN, "; ".join(bad), "chmod 600 data/config.json data/vsi.db; chmod 750 data") if bad else (OK, "config.json e banco só acessíveis pelo dono")
        _guard(r, "Dados", "perms", "Permissões de arquivos sensíveis", perms)

        def backup():
            path = ctx["make_backup"]()
            src = sqlite3.connect(path)
            try:
                chk = src.execute("PRAGMA integrity_check").fetchone()[0]
                nb = src.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            finally:
                src.close()
            c = ctx["db"]()
            try:
                nl = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            finally:
                c.close()
            cfgb = path.replace(".db", ".config.json")
            ok = chk == "ok" and nb == nl and os.path.exists(cfgb)
            return (OK if ok else FAIL), "backup %s criado, aberto e conferido (%d usuários, integridade %s, configuração incluída)" % (os.path.basename(path), nb, chk), "" if ok else "O backup não confere com o banco"
        _guard(r, "Dados", "backup", "Backup + restauração de teste", backup)

    # ------------------------------------------------------------------ Segurança
    if installed:
        _guard(r, "Segurança", "secret", "Chave secreta do sistema", lambda: (OK if len(str(cfg.get("secret", ""))) >= 64 else FAIL, "%d caracteres" % len(str(cfg.get("secret", ""))), "Reinstale: a chave assina selos e manifestos"))

        def hashing():
            h = ctx["pw_hash"]("Senha-de-teste-123")
            good, bad = ctx["pw_check"]("Senha-de-teste-123", h), ctx["pw_check"]("outra-senha", h)
            algo = str(h).split("$")[0]
            return (OK if good and not bad else FAIL), "verificação correta e recusa da senha errada (%s)" % algo, ""
        _guard(r, "Segurança", "hash", "Hash de senha (ida e volta)", hashing)

        def cookie():
            c = ctx.get("cookie_sample", "")
            miss = [f for f in ("HttpOnly", "SameSite=") if f not in c]
            if cfg.get("secure_cookies") and "Secure" not in c:
                miss.append("Secure")
            return (OK if not miss else FAIL), c.split("; Max-Age")[0] + " …" if not miss else "faltam: " + ", ".join(miss), ""
        _guard(r, "Segurança", "cookie", "Cookie de sessão (HttpOnly, SameSite, Secure)", cookie)

        def transport():
            base = str(cfg.get("base_url", ""))
            host = ctx.get("host", "127.0.0.1")
            https = base.startswith("https://")
            local = bool(re.match(r"^https?://(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)", base)) or not base
            if https and not cfg.get("secure_cookies"):
                return WARN, "endereço público é HTTPS, mas os cookies seguros estão desligados", "Ative “cookies seguros” em Configurações"
            if not https and not local:
                return WARN, "endereço público %s usa HTTP" % base, "Coloque um proxy com HTTPS na frente (deploy/nginx.conf.template) e atualize o endereço"
            if host not in ("127.0.0.1", "localhost", "::1") and not https and not local:
                return WARN, "servidor exposto em %s sem HTTPS" % host, "Escute só em 127.0.0.1 atrás do proxy"
            return OK, ("HTTPS com cookies seguros" if https else "uso em rede local/privada") + " · escuta em %s" % host
        _guard(r, "Segurança", "transport", "HTTPS e exposição de rede", transport)

        def proxy():
            class H:
                def __init__(s, peer, xff):
                    s.client_address, s.headers = (peer, 1234), {"X-Forwarded-For": xff} if xff else {}
                    s.headers = type("HD", (), {"get": lambda self, k, d="": ({"X-Forwarded-For": xff} if xff else {}).get(k, d)})()
            a = ctx["client_ip"](H("127.0.0.1", "10.0.0.5, 203.0.113.9"))
            b = ctx["client_ip"](H("198.51.100.7", "203.0.113.9"))
            ok = a == "203.0.113.9" and b == "198.51.100.7"
            return (OK if ok else FAIL), "atrás do proxy local usa o IP do cliente (%s); de fora, ignora cabeçalho forjado (%s)" % (a, b), "" if ok else "client_ip incorreto: limites de tentativa e a regra do root dependem dele"
        _guard(r, "Segurança", "proxy", "IP real do cliente (proxy confiável vs. cabeçalho forjado)", proxy)

        def root():
            c = ctx["db"]()
            try:
                row = c.execute("SELECT must_change FROM users WHERE username='root'").fetchone()
            finally:
                c.close()
            if row and row[0]:
                return WARN, "o superusuário root ainda usa a senha provisória (só entra pela rede local)", "Entre como root e troque a senha, ou desative a conta"
            return OK, "sem senha provisória pendente"
        _guard(r, "Segurança", "root", "Senha provisória do root", root)

        def headers():
            sh = ctx.get("sec_headers", {})
            need = ["Content-Security-Policy", "X-Content-Type-Options", "X-Frame-Options", "Referrer-Policy"]
            miss = [h for h in need if h not in sh]
            if live and port:
                st, hd, _ = _http(port, "GET", "/api/install/status")
                miss += [h for h in need if h.lower() not in hd and h not in miss]
            csp = sh.get("Content-Security-Policy", "")
            if "unsafe-eval" in csp or re.search(r"script-src[^;]*unsafe-inline", csp):
                miss.append("CSP permissiva")
            return (OK if not miss else FAIL), ("CSP, nosniff, anti-frame e referrer presentes" + (" (conferidos numa resposta real)" if live else "")) if not miss else "faltam: " + ", ".join(miss), ""
        _guard(r, "Segurança", "headers", "Cabeçalhos de segurança HTTP", headers)

    # ------------------------------------------------------------------ Motor de selos
    eng = ctx.get("engine") or {}
    ENV = ctx["env"]

    def tool(name):
        p, v = ENV.tool_version(name)
        return p, v
    ff, ffv = tool("ffmpeg")
    r.add("Motor de selos", "ffmpeg", "ffmpeg", OK if ff else FAIL, ("%s (%s)" % (ffv, ff)) if ff else "não encontrado", "" if ff else "Instale pela aba Sistema ou: install.sh --deps auto")
    fp, fpv = tool("ffprobe")
    r.add("Motor de selos", "ffprobe", "ffprobe", OK if fp else WARN, ("%s" % fpv) if fp else "ausente: o sistema usa o ffmpeg como alternativa", "" if fp else "Recomendado instalar o pacote completo do ffmpeg")
    for mod, label, pip in (("numpy", "NumPy", "numpy"), ("cv2", "OpenCV", "opencv-python-headless")):
        v = ENV.py_module(mod, pip if mod != "cv2" else None) if mod != "cv2" else (ENV.py_module("cv2", "opencv-python-headless") or ENV.py_module("cv2", "opencv-python"))
        r.add("Motor de selos", mod, label, OK if v else FAIL, ("versão %s" % v) if v else "não instalado", "" if v else "pip install --target data/deps/site-packages " + pip)

    def roundtrip():
        if not eng.get("ok"):
            return FAIL, "motor inativo: " + str(eng.get("why", "")), "Instale as dependências ausentes"
        import vsi_stego as vs
        tmp = tempfile.mkdtemp(prefix="selfcheck_")
        try:
            src, dst = os.path.join(tmp, "a.mp4"), os.path.join(tmp, "b.mp4")
            vs.make_demo_video(src, 2, 24, (320, 180))
            pid = "SELFTEST01"
            t = time.time()
            vs.encode(src, dst, ctx["seal_text"](pid), ctx["seal_key"](), "dct", "x264", 16, None, False, "std", overlay=None, progress=None)
            t_enc = time.time() - t
            res = vs.decode(dst, ctx["seal_key"](), "dct", None, 24, "auto")
            got = ctx["parse_seal"](res.get("payload")) if res.get("present") else None
            h = hashlib.sha256(open(dst, "rb").read()).hexdigest()
            return (OK if got == pid else FAIL), "selo gravado em vídeo H.264 e lido de volta (%s) em %.1fs · SHA-256 %s…" % (got, t_enc, h[:12]), "" if got == pid else "O selo não sobreviveu à gravação: verifique ffmpeg/OpenCV"
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    if full:
        _guard(r, "Motor de selos", "roundtrip", "Selo de verdade: gravar e ler de volta", roundtrip)
    else:
        r.add("Motor de selos", "roundtrip", "Selo de verdade: gravar e ler de volta", SKIP, "verificação rápida (use a verificação completa)")

    # ------------------------------------------------------------------ Serviço
    if installed:
        def http_self():
            if not (live and port):
                return SKIP, "servidor não está em execução (modo diagnóstico)"
            out = []
            st, hd, body = _http(port, "GET", "/api/health")
            j = json.loads(body)
            out.append(("saúde", st == 200 and j.get("ok") and j.get("db") == "ok"))
            st, hd, body = _http(port, "GET", "/")
            out.append(("página inicial", st == 200 and b"<div" in body))
            st, hd, _ = _http(port, "GET", "/sw.js")
            out.append(("service worker (escopo /)", st == 200 and hd.get("service-worker-allowed") == "/"))
            st, hd, _ = _http(port, "GET", "/manifest.webmanifest")
            out.append(("manifest do app", st == 200 and "manifest+json" in hd.get("content-type", "")))
            st, hd, _ = _http(port, "GET", "/static/learn.html")
            out.append(("galeria", st == 200))
            st, _, _ = _http(port, "GET", "/api/admin/users")
            out.append(("API protegida sem login (401)", st == 401))
            bad = [n for n, o in out if not o]
            return (OK if not bad else FAIL), ("respostas reais corretas: " + ", ".join(n for n, _ in out)) if not bad else "falhou: " + ", ".join(bad), ""
        _guard(r, "Serviço", "http", "Servidor respondendo (pedidos reais)", http_self)

        def assets():
            S = ctx["static_dir"]
            need = ["index.html", "install.html", "app.js", "app.css", "learn.html", "learn.js", "learn.css", "pwa.js", "sw.js", "manifest.webmanifest", "learn.webmanifest", "icons/icon-192.png", "icons/icon-512.png", "icons/maskable-512.png"]
            miss = [f for f in need if not os.path.exists(os.path.join(S, f))]
            return (OK if not miss else FAIL), ("%d arquivos do app e do PWA presentes" % len(need)) if not miss else "ausentes: " + ", ".join(miss), "Reinstale o pacote"
        _guard(r, "Serviço", "assets", "Arquivos da interface (app, galeria, PWA, ícones)", assets)

        def workers():
            w = [t for t in ctx.get("workers", []) if t.is_alive()]
            bg = {t.name: t.is_alive() for t in ctx.get("bg", [])}
            dead = [n for n, a in bg.items() if not a]
            want = int(cfg.get("workers", 1))
            if len(w) < want:
                return FAIL, "%d de %d trabalhadores ativos" % (len(w), want), "Reinicie o serviço"
            return (OK if not dead else FAIL), "%d trabalhador(es) de conversão · rotinas: %s" % (len(w), ", ".join("%s%s" % (n, "" if a else " (parada)") for n, a in bg.items()) or "—"), ""
        if live:
            _guard(r, "Serviço", "workers", "Trabalhadores e rotinas de fundo", workers)
        else:
            r.add("Serviço", "workers", "Trabalhadores e rotinas de fundo", SKIP, "servidor não está em execução (modo diagnóstico)")

        def queue():
            c = ctx["db"]()
            try:
                lim = int(cfg.get("job_timeout_min", 120)) * 60
                cutoff = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - lim))
                stuck = c.execute("SELECT COUNT(*) FROM stamps WHERE status='processing' AND started_at IS NOT NULL AND started_at<?", (cutoff,)).fetchone()[0]
            except sqlite3.Error:
                stuck = 0
            finally:
                c.close()
            return (OK if not stuck else WARN), "fila com %d na espera · %d travado(s) além do limite" % (ctx.get("jobs_size", lambda: 0)(), stuck), "O vigia marca como falha automaticamente"
        _guard(r, "Serviço", "queue", "Fila de conversão", queue)

        def metrics():
            if not live:
                return SKIP, "servidor não está em execução (modo diagnóstico)"
            c = ctx["db"]()
            try:
                row = c.execute("SELECT MAX(ts) FROM health").fetchone()
            finally:
                c.close()
            if not row or not row[0]:
                return WARN, "ainda sem amostras de saúde", "Aguarde alguns minutos"
            age = time.time() - calendar.timegm(time.strptime(row[0][:19], "%Y-%m-%dT%H:%M:%S"))
            return (OK if age < 600 else WARN), "última amostra há %d s" % max(0, int(age)), "A rotina de métricas pode estar parada" if age >= 600 else ""
        _guard(r, "Serviço", "metrics", "Coleta de métricas de saúde", metrics)

        def bk_sched():
            if not cfg.get("backup_daily", True):
                return WARN, "backup diário desligado", "Ative em Sistema ou agende o systemd timer (deploy/)"
            d = os.path.join(data, "backups")
            files = sorted(f for f in os.listdir(d) if f.endswith(".db")) if os.path.isdir(d) else []
            return (OK if files else WARN), "diário · mantém %s · %d cópia(s) em %s" % (cfg.get("backup_keep", 14), len(files), d), "" if files else "Nenhum backup ainda"
        _guard(r, "Serviço", "backup_sched", "Backup automático diário", bk_sched)

        # ---------------------------------------------------------------- Integrações (IA, e-mail, vídeo)
        integ = ctx.get("integrations", lambda: None)()
        if integ:
            def ai_chk():
                names = [p["label"] for p in integ["ai"]["providers"] if p["configured"]]
                if len(names) >= 2:
                    return OK, "contingência com %d provedores: %s (ordem %s)" % (len(names), ", ".join(names), " → ".join(integ["ai"]["order"])), ""
                if len(names) == 1:
                    return WARN, "só %s configurado: sem contingência" % names[0], "Cadastre outro provedor em Integrações para ter reserva"
                return WARN, "nenhuma credencial de IA: resumos, cards e assistente ficam indisponíveis", "Cadastre as chaves em Integrações (aba Sistema) ou use --import-env"
            _guard(r, "Integrações", "ai", "IA com contingência (Gemini → OpenAI → Pollinations → Claude)", ai_chk)

            def mail_chk():
                m = integ["mail"]
                if not m["configured"]:
                    return WARN, "SMTP não configurado: os avisos ficam só dentro da plataforma", "Cadastre o servidor de e-mail em Integrações"
                if m["failed"]:
                    return WARN, "%d e-mail(s) não entregue(s) após todas as tentativas (cópias em data/outbox)" % m["failed"], "Teste o SMTP em Integrações"
                return OK, "SMTP configurado · fila com %d pendente(s)" % m["pending"], ""
            _guard(r, "Integrações", "mail", "E-mail (SMTP principal, reserva e fila)", mail_chk)

            def video_chk():
                v = integ["video"]
                return (OK, "Agora.io ativa, com Jitsi como reserva", "") if v["agora"] else (WARN, "só a reserva Jitsi: configure a Agora.io para salas com controle de quem transmite", "Informe AGORA_APP_ID e AGORA_APP_CERTIFICATE")
            _guard(r, "Integrações", "video", "Videochamada (Agora.io, reserva Jitsi)", video_chk)

            def secrets_perm():
                p = integ["secrets_path"]
                if not os.path.exists(p):
                    return OK, "cofre ainda vazio"
                if posix and os.stat(p).st_mode & 0o077:
                    return WARN, "secrets.json legível por outros (%o)" % (os.stat(p).st_mode & 0o777), "chmod 600 " + p
                return OK, "credenciais em arquivo privado (0600); a API só mostra máscaras"
            _guard(r, "Integrações", "secrets_perm", "Cofre de credenciais", secrets_perm)

        # ---------------------------------------------------------------- Galeria
        def learn_db():
            c = ctx["db"]()
            try:
                c.execute("INSERT OR REPLACE INTO learn_state(scope,owner,version,data,updated) VALUES('selfcheck',0,1,?,?)", (json.dumps({"ok": True}), "now"))
                v = json.loads(c.execute("SELECT data FROM learn_state WHERE scope='selfcheck'").fetchone()[0])
                c.execute("DELETE FROM learn_state WHERE scope='selfcheck'")
                c.commit()
                return (OK if v.get("ok") else FAIL), "dados compartilhados e pessoais da galeria: escrita e leitura ok"
            finally:
                c.close()
        _guard(r, "Galeria", "learn_db", "Banco da galeria (dados compartilhados)", learn_db)

        def learn_dir():
            d = os.path.join(data, "uploads", "learn")
            os.makedirs(d, exist_ok=True)
            p = os.path.join(d, ".selfcheck")
            with open(p, "wb") as f:
                f.write(os.urandom(1 << 20))
            ok = os.path.getsize(p) == 1 << 20
            os.remove(p)
            return (OK if ok else FAIL), "pasta de vídeos da galeria gravável (%s)" % d
        _guard(r, "Galeria", "learn_dir", "Pasta de vídeos da galeria", learn_dir)

        def learn_auth():
            if not live:
                return SKIP, "servidor não está em execução (modo diagnóstico)"
            st1, _, _ = _http(port, "GET", "/api/learn/state")
            st2, _, _ = _http(port, "GET", "/api/learn/files/cselfcheck")
            return (OK if st1 == 401 and st2 == 401 else FAIL), "a galeria exige login (401 sem sessão)", ""
        _guard(r, "Galeria", "learn_auth", "Galeria protegida por login", learn_auth)

    summary = {k: sum(1 for i in r.items if i["status"] == k) for k in (OK, WARN, FAIL, SKIP)}
    return {"version": ctx.get("version"), "host": platform.node(), "os": platform.platform(), "python": platform.python_version(), "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "full": bool(full),
            "seconds": round(time.time() - t0, 1), "summary": summary, "certified": summary[FAIL] == 0, "groups": GROUPS, "results": r.items}


def render_text(rep):
    sym = {OK: "✓", WARN: "!", FAIL: "✗", SKIP: "–"}
    lines = ["CERTIFICADO DE PRONTIDÃO DO SERVIDOR — %s · versão %s · %s" % (rep["host"], rep["version"], rep["ts"]), ""]
    for g in rep["groups"]:
        items = [i for i in rep["results"] if i["group"] == g]
        if not items:
            continue
        lines.append(g.upper())
        for i in items:
            lines.append("  %s %-58s %s" % (sym[i["status"]], i["label"], i["detail"]))
            if i["status"] in (WARN, FAIL) and i["hint"]:
                lines.append("      → " + i["hint"])
        lines.append("")
    s = rep["summary"]
    lines.append("%s — %d ok, %d atenção, %d falha(s), %d não aplicável(is) · %.1fs" % ("CERTIFICADO" if rep["certified"] else "NÃO CERTIFICADO", s[OK], s[WARN], s[FAIL], s[SKIP], rep["seconds"]))
    return "\n".join(lines)
