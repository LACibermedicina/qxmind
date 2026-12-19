#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VSI MAIL — e-mail com servidor reserva, fila com nova tentativa e cópia em disco
=================================================================================
SMTP principal (SMTP_*) → SMTP de reserva (SMTP2_*, opcional) → fila com tentativas (1 min, 5 min, 30 min, 2 h, 12 h)
→ se esgotar, a mensagem é gravada em data/outbox/*.eml (nada se perde) e a notificação continua dentro da plataforma.
IMAP (IMAP_*) é testado pelo painel (conexão, login e caixa de entrada). Só biblioteca padrão.
"""
import email.utils, html as _html, imaplib, os, re, smtplib, ssl, time
from email.message import EmailMessage

BACKOFF = [60, 300, 1800, 7200, 43200]


class MailError(Exception):
    pass


def _bool(v, default=False):
    v = str(v or "").strip().lower()
    return default if v == "" else v in ("1", "true", "yes", "sim", "on")


class Mailer:
    def __init__(self, store, data_dir):
        self.store, self.data = store, data_dir

    # ---- configuração
    def servers(self):
        out = []
        for prefix, label in (("SMTP", "principal"), ("SMTP2", "reserva")):
            host = self.store.get(prefix + "_HOST")
            if host:
                secure = _bool(self.store.get(prefix + "_SECURE"), default=(self.store.get(prefix + "_PORT") == "465"))
                out.append({"label": label, "prefix": prefix, "host": host, "port": int(self.store.get(prefix + "_PORT") or (465 if secure else 587)), "secure": secure,
                            "user": self.store.get(prefix + "_USER"), "password": self.store.get(prefix + "_PASS"), "verify": _bool(self.store.get("SMTP_VERIFY"), True)})
        return out

    def configured(self):
        return bool(self.servers())

    def sender(self):
        return self.store.get("MAIL_FROM") or self.store.get("SMTP_USER") or "no-reply@localhost"

    def _ctx(self, verify):
        c = ssl.create_default_context()
        if not verify:
            c.check_hostname, c.verify_mode = False, ssl.CERT_NONE
        return c

    def _connect(self, srv, timeout=15):
        if srv["secure"]:
            c = smtplib.SMTP_SSL(srv["host"], srv["port"], timeout=timeout, context=self._ctx(srv["verify"]))
        else:
            c = smtplib.SMTP(srv["host"], srv["port"], timeout=timeout)
            c.ehlo()
            if c.has_extn("starttls"):
                c.starttls(context=self._ctx(srv["verify"]))
                c.ehlo()
        if srv["user"]:
            c.login(srv["user"], srv["password"])
        return c

    # ---- mensagens
    def build(self, to, subject, text, html=None):
        to = str(to).strip()
        if not re.match(r"^[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+$", to):
            raise MailError("endereço de destino inválido")
        subject = re.sub(r"\s+", " ", str(subject)).strip()[:200] or "(sem assunto)"   # quebras de linha em cabeçalhos são proibidas
        m = EmailMessage()
        m["From"], m["To"], m["Subject"] = self.sender(), to, subject
        m["Date"], m["Message-ID"] = email.utils.formatdate(localtime=False), email.utils.make_msgid(domain=(self.sender().split("@")[-1] or "localhost"))
        m["Auto-Submitted"] = "auto-generated"
        m.set_content(text)
        if html:
            m.add_alternative(html, subtype="html")
        return m

    def send(self, to, subject, text, html=None):
        if not self.configured():
            raise MailError("nenhum servidor SMTP configurado")
        msg, errs = self.build(to, subject, text, html), []
        for srv in self.servers():
            try:
                c = self._connect(srv)
                try:
                    c.send_message(msg)
                finally:
                    try:
                        c.quit()
                    except Exception:  # noqa: BLE001
                        pass
                return {"ok": True, "server": srv["label"]}
            except (smtplib.SMTPException, OSError, ssl.SSLError) as e:
                errs.append("%s: %s" % (srv["label"], self.store.scrub(e)))
        raise MailError(" | ".join(errs))

    def test_smtp(self):
        rows = []
        for srv in self.servers():
            t0 = time.time()
            try:
                c = self._connect(srv, 12)
                c.noop()
                c.quit()
                rows.append({"server": srv["label"], "host": "%s:%d" % (srv["host"], srv["port"]), "ok": True, "ms": int((time.time() - t0) * 1000), "detail": "conectou%s%s" % (" com SSL" if srv["secure"] else "", " e autenticou" if srv["user"] else "")})
            except (smtplib.SMTPException, OSError, ssl.SSLError) as e:
                rows.append({"server": srv["label"], "host": "%s:%d" % (srv["host"], srv["port"]), "ok": False, "ms": int((time.time() - t0) * 1000), "detail": self.store.scrub(e)[:240]})
        return rows

    def test_imap(self):
        host = self.store.get("IMAP_HOST")
        if not host:
            return {"configured": False, "ok": None, "detail": "IMAP não configurado"}
        secure = _bool(self.store.get("IMAP_SECURE"), True)
        port = int(self.store.get("IMAP_PORT") or (993 if secure else 143))
        t0 = time.time()
        try:
            c = imaplib.IMAP4_SSL(host, port, ssl_context=self._ctx(_bool(self.store.get("SMTP_VERIFY"), True)), timeout=12) if secure else imaplib.IMAP4(host, port, timeout=12)
            c.login(self.store.get("IMAP_USER"), self.store.get("IMAP_PASS"))
            typ, data = c.select("INBOX", readonly=True)
            n = int(data[0]) if typ == "OK" and data and data[0] else 0
            c.logout()
            return {"configured": True, "ok": True, "ms": int((time.time() - t0) * 1000), "detail": "login ok · caixa de entrada com %d mensagem(ns)" % n}
        except (imaplib.IMAP4.error, OSError, ssl.SSLError) as e:
            return {"configured": True, "ok": False, "ms": int((time.time() - t0) * 1000), "detail": self.store.scrub(e)[:240]}

    # ---- fila
    def enqueue(self, conn, to, subject, text, html=None, kind="aviso"):
        conn.execute("INSERT INTO mail_queue(to_addr,subject,body_text,body_html,kind,status,tries,next_try,created) VALUES(?,?,?,?,?,'pending',0,?,?)", (to, subject, text, html, kind, 0, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))

    def flush(self, conn, limit=20):
        """Envia o que estiver na vez. Retorna (enviados, falhas)."""
        sent = failed = 0
        for r in conn.execute("SELECT * FROM mail_queue WHERE status='pending' AND next_try<=? ORDER BY id LIMIT ?", (time.time(), limit)).fetchall():
            try:
                self.send(r["to_addr"], r["subject"], r["body_text"], r["body_html"])
                conn.execute("UPDATE mail_queue SET status='sent',sent=?,last_error='' WHERE id=?", (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), r["id"]))
                sent += 1
            except Exception as e:  # noqa: BLE001  (uma mensagem defeituosa nunca pode travar as demais)
                e = e if isinstance(e, MailError) else MailError("%s: %s" % (type(e).__name__, e))
                tries = r["tries"] + 1
                if tries > len(BACKOFF):
                    self._to_outbox(r)
                    conn.execute("UPDATE mail_queue SET status='failed',tries=?,last_error=? WHERE id=?", (tries, str(e)[:300], r["id"]))
                else:
                    conn.execute("UPDATE mail_queue SET tries=?,next_try=?,last_error=? WHERE id=?", (tries, time.time() + BACKOFF[tries - 1], str(e)[:300], r["id"]))
                failed += 1
        conn.commit()
        return sent, failed

    def _to_outbox(self, r):
        try:
            self._write_eml(r)
        except Exception:  # noqa: BLE001
            pass

    def _write_eml(self, r):
        d = os.path.join(self.data, "outbox")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "%s-%d.eml" % (time.strftime("%Y%m%d-%H%M%S"), r["id"]))
        with open(p, "wb") as f:
            f.write(bytes(self.build(r["to_addr"], r["subject"], r["body_text"], r["body_html"])))
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass


def template(title, paragraphs, button=None, link=None, site="QXMind"):
    """Texto simples + HTML de e-mail (tudo escapado)."""
    e = _html.escape
    text = "%s\n\n%s\n%s\n\n— %s" % (title, "\n\n".join(paragraphs), ("\n%s: %s" % (button, link)) if link else "", site)
    body = "".join('<p style="margin:0 0 12px;color:#27335b">%s</p>' % e(p).replace("\n", "<br>") for p in paragraphs)
    btn = '<p style="margin:18px 0"><a href="%s" style="background:#5a49d6;color:#fff;padding:10px 18px;border-radius:10px;text-decoration:none;font-weight:700">%s</a></p>' % (e(link, quote=True), e(button)) if link and button else ""
    html = '<div style="font:15px system-ui,Segoe UI,Arial;max-width:520px;margin:auto;padding:20px"><h2 style="color:#1e2a5a;margin:0 0 12px">%s</h2>%s%s<p style="color:#55618a;font-size:12px">%s</p></div>' % (e(title), body, btn, e(site))
    return text, html
