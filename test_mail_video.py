#!/usr/bin/env python3
"""E-mail (SMTP principal/reserva, fila, cópia em disco, IMAP) e videochamada (token Agora, reserva Jitsi) — com servidores FALSOS locais."""
import base64, email, email.policy, os, socket, socketserver, sqlite3, ssl, subprocess, sys, tempfile, threading, time, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import vsi_secrets as VS, vsi_mail as VM, vsi_video as VV
FAILS = 0
def ok(c, label, extra=""):
    global FAILS
    print(("  OK   " if c else "  FALHA ") + label + ("  " + str(extra) if extra != "" else "")); FAILS += (not c)
data = tempfile.mkdtemp(prefix="mv_")
for k in [k for k in os.environ if k in VS.KEYS]: del os.environ[k]
store = VS.Store(data)

# ---------------------------------------------------------------- SMTP e IMAP falsos
INBOX = []
class SMTPH(socketserver.StreamRequestHandler):
    def w(self, s): self.wfile.write((s + "\r\n").encode()); self.wfile.flush()
    def handle(self):
        user, pw = self.server.creds; self.w("220 fake ESMTP")
        try:
            while True:
                line = self.rfile.readline().decode("utf-8", "replace").strip()
                if not line: return
                c = line.upper()
                if c.startswith("EHLO"): self.wfile.write(b"250-fake\r\n250 AUTH PLAIN LOGIN\r\n"); self.wfile.flush()
                elif c.startswith("AUTH PLAIN"):
                    parts = base64.b64decode(line.split()[2]).split(b"\0")
                    self.w("235 ok" if (parts[1].decode(), parts[2].decode()) == (user, pw) else "535 5.7.8 credenciais recusadas para a senha " + parts[2].decode())
                elif c.startswith("AUTH"): self.w("535 5.7.8 mecanismo recusado")
                elif c.startswith("MAIL FROM") or c.startswith("RCPT TO"): self.w("250 ok")
                elif c == "DATA":
                    self.w("354 go"); buf = b""
                    while not buf.endswith(b"\r\n.\r\n"): buf += self.rfile.readline()
                    INBOX.append(email.message_from_bytes(buf[:-5], policy=email.policy.default)); self.w("250 queued")
                elif c == "NOOP": self.w("250 ok")
                elif c == "QUIT": self.w("221 bye"); return
                else: self.w("250 ok")
        except (ssl.SSLError, ConnectionError): pass
class TS(socketserver.ThreadingTCPServer):
    allow_reuse_address = True; daemon_threads = True
def smtp_server(user="u@exemplo.com", pw="senha-do-teste", tls=None):
    s = TS(("127.0.0.1", 0), SMTPH); s.creds = (user, pw)
    if tls:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(*tls); s.socket = ctx.wrap_socket(s.socket, server_side=True)
    threading.Thread(target=s.serve_forever, daemon=True).start(); return s
class IMAPH(socketserver.StreamRequestHandler):
    def handle(self):
        user, pw = self.server.creds; self.wfile.write(b"* OK IMAP4rev1 fake\r\n"); self.wfile.flush()
        try:
            while True:
                line = self.rfile.readline().decode().strip()
                if not line: return
                tag, cmd = line.split(" ", 1)[0], line.split(" ", 2)[1].upper()
                if cmd == "CAPABILITY": self.wfile.write(("* CAPABILITY IMAP4rev1\r\n%s OK done\r\n" % tag).encode())
                elif cmd == "LOGIN":
                    a = line.split(" ", 3)[2:]; good = (a[0].strip('"'), a[1].strip('"')) == (user, pw)
                    self.wfile.write(("%s OK logged in\r\n" % tag if good else "%s NO [AUTHENTICATIONFAILED] login recusado\r\n" % tag).encode())
                elif cmd in ("SELECT", "EXAMINE"): self.wfile.write(("* 3 EXISTS\r\n* 0 RECENT\r\n%s OK [READ-ONLY] done\r\n" % tag).encode())
                elif cmd == "LOGOUT": self.wfile.write(("* BYE\r\n%s OK bye\r\n" % tag).encode()); self.wfile.flush(); return
                else: self.wfile.write(("%s OK\r\n" % tag).encode())
                self.wfile.flush()
        except (ssl.SSLError, ConnectionError): pass
def imap_server(user="u@exemplo.com", pw="senha-imap"):
    s = TS(("127.0.0.1", 0), IMAPH); s.creds = (user, pw); threading.Thread(target=s.serve_forever, daemon=True).start(); return s
def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
def reset(**kw):
    store.set_many({k: "" for k in VS.KEYS}); store.set_many(kw); INBOX.clear(); return VM.Mailer(store, data)

print("== E-mail: servidor principal, reserva, fila e cópia em disco")
s1 = smtp_server(); P1 = s1.server_address[1]
m = reset(SMTP_HOST="127.0.0.1", SMTP_PORT=str(P1), SMTP_SECURE="false", SMTP_USER="u@exemplo.com", SMTP_PASS="senha-do-teste", MAIL_FROM="QXMind <info@exemplo.com>")
r = m.send("alguem@destino.com", "Olá <teste>", "corpo em texto", "<p>corpo</p>")
ok(r["ok"] and r["server"] == "principal" and len(INBOX) == 1, "envio pelo servidor principal (autenticado)")
msg = INBOX[0]; ok(msg["From"] == "QXMind <info@exemplo.com>" and msg["To"] == "alguem@destino.com" and msg["Subject"] == "Olá <teste>" and msg.is_multipart() and msg["Message-ID"] and msg["Auto-Submitted"] == "auto-generated", "cabeçalhos corretos, texto + HTML, Message-ID")
rows = m.test_smtp(); ok(rows[0]["ok"] and "autenticou" in rows[0]["detail"], "teste do SMTP (conecta e autentica sem enviar nada)")
dead = free_port(); m = reset(SMTP_HOST="127.0.0.1", SMTP_PORT=str(dead), SMTP_SECURE="false", SMTP2_HOST="127.0.0.1", SMTP2_PORT=str(P1), SMTP2_SECURE="false", SMTP2_USER="u@exemplo.com", SMTP2_PASS="senha-do-teste", MAIL_FROM="info@exemplo.com")
r = m.send("a@b.com", "reserva", "x"); ok(r["server"] == "reserva" and len(INBOX) == 1, "principal fora do ar → envia pelo servidor de reserva")
m = reset(SMTP_HOST="127.0.0.1", SMTP_PORT=str(dead), SMTP_SECURE="false", SMTP2_HOST="127.0.0.1", SMTP2_PORT=str(dead), SMTP2_SECURE="false")
try: m.send("a@b.com", "x", "y"); err = ""
except VM.MailError as e: err = str(e)
ok("principal" in err and "reserva" in err, "os dois fora → erro com os dois motivos")
m = reset(SMTP_HOST="127.0.0.1", SMTP_PORT=str(P1), SMTP_SECURE="false", SMTP_USER="u@exemplo.com", SMTP_PASS="SENHA-ERRADA-999")
try: m.send("a@b.com", "x", "y"); err = ""
except VM.MailError as e: err = str(e)
ok("535" in err and "SENHA-ERRADA-999" not in err, "senha recusada pelo servidor → erro sem vazar a senha")
# SSL direto (porta 465) com certificado autoassinado
cert, key = os.path.join(data, "c.pem"), os.path.join(data, "k.pem")
subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", cert, "-days", "2", "-subj", "/CN=127.0.0.1"], capture_output=True)
s2 = smtp_server(tls=(cert, key)); P2 = s2.server_address[1]
m = reset(SMTP_HOST="127.0.0.1", SMTP_PORT=str(P2), SMTP_SECURE="true", SMTP_USER="u@exemplo.com", SMTP_PASS="senha-do-teste", SMTP_VERIFY="false", MAIL_FROM="info@exemplo.com")
ok(m.send("a@b.com", "ssl", "x")["ok"] and len(INBOX) == 1, "SSL direto (porta 465) funciona")
m = reset(SMTP_HOST="127.0.0.1", SMTP_PORT=str(P2), SMTP_SECURE="true", SMTP_USER="u@exemplo.com", SMTP_PASS="senha-do-teste")
try: m.send("a@b.com", "ssl", "x"); err = ""
except VM.MailError as e: err = str(e)
ok(err and not INBOX, "com validação de certificado ligada (padrão), certificado não confiável é recusado")
# fila
db = sqlite3.connect(":memory:"); db.row_factory = sqlite3.Row
db.execute("CREATE TABLE mail_queue(id INTEGER PRIMARY KEY, to_addr TEXT, subject TEXT, body_text TEXT, body_html TEXT, kind TEXT, status TEXT, tries INTEGER, next_try REAL, last_error TEXT, created TEXT, sent TEXT)")
m = reset(SMTP_HOST="127.0.0.1", SMTP_PORT=str(dead), SMTP_SECURE="false", MAIL_FROM="info@exemplo.com")
m.enqueue(db, "fila@destino.com", "Na fila", "texto", "<b>html</b>", "teste"); db.commit()
sent, failed = m.flush(db); row = db.execute("SELECT * FROM mail_queue").fetchone()
ok((sent, failed) == (0, 1) and row["status"] == "pending" and row["tries"] == 1 and row["next_try"] > time.time() + 30, "servidor fora → fica na fila com nova tentativa agendada (1 min)")
ok(m.flush(db) == (0, 0), "antes da hora, não tenta de novo")
for i in range(len(VM.BACKOFF)):
    db.execute("UPDATE mail_queue SET next_try=0"); m.flush(db)
row = db.execute("SELECT * FROM mail_queue").fetchone(); ob = os.path.join(data, "outbox")
ok(row["status"] == "failed" and row["tries"] == len(VM.BACKOFF) + 1 and len(os.listdir(ob)) == 1, "esgotadas as tentativas → vira .eml em data/outbox (nada se perde)", row["tries"])
eml = email.message_from_bytes(open(os.path.join(ob, os.listdir(ob)[0]), "rb").read()); ok(eml["Subject"] == "Na fila" and eml["To"] == "fila@destino.com", "a cópia em disco é uma mensagem válida")
m = reset(SMTP_HOST="127.0.0.1", SMTP_PORT=str(P1), SMTP_SECURE="false", SMTP_USER="u@exemplo.com", SMTP_PASS="senha-do-teste", MAIL_FROM="info@exemplo.com")
m.enqueue(db, "volta@destino.com", "Depois", "ok"); db.commit(); ok(m.flush(db)[0] == 1 and INBOX and INBOX[-1]["To"] == "volta@destino.com", "servidor volta → a fila é entregue")
m = reset(SMTP_HOST="127.0.0.1", SMTP_PORT=str(P1), SMTP_SECURE="false", SMTP_USER="u@exemplo.com", SMTP_PASS="senha-do-teste", MAIL_FROM="info@exemplo.com")
m.send("a@b.com", "Resposta: linha1\nBcc: atacante@x.com", "corpo"); ok(len(INBOX) == 1 and "\n" not in INBOX[0]["Subject"] and INBOX[0]["Bcc"] is None, "assunto com quebra de linha é normalizado (sem injeção de cabeçalho)", INBOX[0]["Subject"])
try: m.send("alguem@x.com\nBcc: x@y.com", "x", "y"); bad = False
except VM.MailError: bad = True
ok(bad, "endereço de destino com quebra de linha é recusado")
db2 = sqlite3.connect(":memory:"); db2.row_factory = sqlite3.Row
db2.execute("CREATE TABLE mail_queue(id INTEGER PRIMARY KEY, to_addr TEXT, subject TEXT, body_text TEXT, body_html TEXT, kind TEXT, status TEXT, tries INTEGER, next_try REAL, last_error TEXT, created TEXT, sent TEXT)")
db2.execute("INSERT INTO mail_queue(to_addr,subject,body_text,kind,status,tries,next_try) VALUES('invalido sem arroba','x','y','t','pending',0,0)"); m.enqueue(db2, "bom@destino.com", "Assunto bom", "texto"); db2.commit(); n0 = len(INBOX)
try: sent, failed = m.flush(db2); crashed = False
except Exception: crashed = True; sent = failed = 0
ok(not crashed and sent == 1 and failed == 1 and len(INBOX) == n0 + 1, "uma mensagem defeituosa na fila não trava as outras (a boa é entregue)")
t, h = VM.template("Título <b>", ["Olá <script>alert(1)</script>"], "Abrir", "https://x.com/?a=1&b=\"2\""); ok("<script>" not in h and "&lt;script&gt;" in h and "https://x.com/?a=1&amp;b=&quot;2&quot;" in h and "Abrir: https://x.com" in t, "modelo de e-mail escapa HTML e links")
print("== IMAP (servidor de entrada)")
si = imap_server(); PI = si.server_address[1]
m = reset(IMAP_HOST="127.0.0.1", IMAP_PORT=str(PI), IMAP_SECURE="false", IMAP_USER="u@exemplo.com", IMAP_PASS="senha-imap"); r = m.test_imap()
ok(r["ok"] and "3 mensagem" in r["detail"], "IMAP: login e caixa de entrada", r["detail"])
m = reset(IMAP_HOST="127.0.0.1", IMAP_PORT=str(PI), IMAP_SECURE="false", IMAP_USER="u@exemplo.com", IMAP_PASS="IMAP-ERRADA-77"); r = m.test_imap(); ok(r["ok"] is False and "IMAP-ERRADA-77" not in r["detail"], "IMAP: senha errada → falha sem vazar a senha")
ok(reset().test_imap()["ok"] is None, "IMAP não configurado → 'não configurado' (não é falha)")

print("== Videochamada: token Agora (AccessToken2) e reserva Jitsi")
APP, CERT = "a" * 32, "b" * 32
t = VV.build_token(APP, CERT, "sala-1", 1007, "publisher", 3600, now=1_800_000_000, salt=12345)
ok(t.startswith("007"), "token da Agora começa com a versão 007")
info = VV.parse_token(t, CERT); ok(info["appId"] == APP and info["channel"] == "sala-1" and info["uid"] == "1007" and info["issued"] == 1_800_000_000 and info["expire"] == 3600, "token carrega app, canal, uid, emissão e validade")
ok(set(info["privileges"]) == {1, 2, 3, 4}, "publicador: entrar + áudio + vídeo + dados")
s = VV.parse_token(VV.build_token(APP, CERT, "sala-1", 1008, "subscriber", 600), CERT); ok(set(s["privileges"]) == {1}, "espectador: só entrar (não transmite)")
try: VV.parse_token(t, "c" * 32); bad = False
except ValueError: bad = True
ok(bad, "certificado diferente → assinatura inválida")
raw = bytearray(zlib.decompress(base64.b64decode(t[3:]))); raw[-3] ^= 1; forged = "007" + base64.b64encode(zlib.compress(bytes(raw))).decode()
try: VV.parse_token(forged, CERT); bad = False
except ValueError: bad = True
ok(bad, "token adulterado é detectado")
ok(VV.parse_token(VV.build_token(APP, CERT, "x", 0), CERT)["uid"] == "", "uid 0 = qualquer participante")
try: VV.build_token("curto", CERT, "x", 1); bad = False
except ValueError: bad = True
ok(bad, "App ID/Certificado com tamanho errado são recusados")
ok(VV.build_token(APP, CERT, "s", 1) != VV.build_token(APP, CERT, "s", 1), "cada token usa um sal aleatório")
store = VS.Store(tempfile.mkdtemp()); V = VV.Video(store, "segredo-do-sistema")
j = V.join_info(7, 3, "Ana", False); ok(j["provider"] == "jitsi" and j["domain"] == "meet.jit.si" and j["role"] == "participant", "sem Agora configurada → reserva Jitsi")
store.set_many({"AGORA_APP_ID": APP, "AGORA_APP_CERTIFICATE": CERT}); j = V.join_info(7, 3, "Ana", True)
ok(j["provider"] == "agora" and j["role"] == "publisher" and j["uid"] == 1003 and j["appId"] == APP and "AGORA_APP_CERTIFICATE" not in str(j) and CERT not in str(j), "Agora configurada → token para quem vai transmitir; o certificado nunca vai ao navegador")
ok(VV.parse_token(j["token"], CERT)["channel"] == j["channel"], "o token vale para o canal da sala")
ok(V.join_info(7, 3, "Ana", False)["channel"] == j["channel"] and V.join_info(8, 3, "Ana", False)["channel"] != j["channel"] and "7" in j["channel"], "mesmo evento → mesma sala; eventos diferentes → salas diferentes")
ok(VV.Video(store, "outro-segredo").join_info(7, 3, "Ana", False)["channel"] != j["channel"], "o nome da sala depende do segredo do sistema (não dá para adivinhar)")
ok(V.join_info(7, 3, "Ana", True, force="jitsi")["provider"] == "jitsi", "contingência manual para Jitsi")
rows = {r["provider"]: r for r in V.test()}; ok(rows["agora"]["ok"] and rows["jitsi"]["ok"], "diagnóstico: Agora (token conferido) e Jitsi (reserva)")
store.set_many({"AGORA_APP_ID": "curto"}); ok(V.test()[0]["ok"] is False and V.providers() == ["agora", "jitsi"], "credenciais com formato inválido aparecem como falha no diagnóstico")
print("\n" + ("TODOS OS TESTES PASSARAM" if not FAILS else "%d FALHA(S)" % FAILS)); sys.exit(1 if FAILS else 0)
