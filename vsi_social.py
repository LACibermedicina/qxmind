#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VSI SOCIAL — comunidade, materiais, dúvidas, eventos com videochamada, anotações, cards e notificações
======================================================================================================
Tudo sob /api/social/*. Cada regra de acesso é verificada NO SERVIDOR:
  visibilidade (plataforma | conexões | privado), bloqueios, dono/administrador, papéis (quem organiza eventos),
  limites de tamanho e de ritmo (anti-abuso), extensões permitidas para arquivos.
O módulo recebe as dependências do servidor em H (ApiError, need, log_event, ai, mailer, video, ...), sem importar o servidor.
"""
import json, os, re, secrets, threading, time, collections

import vsi_game
import vsi_studio

SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles(user_id INTEGER PRIMARY KEY, headline TEXT DEFAULT '', specialty TEXT DEFAULT '', institution TEXT DEFAULT '', city TEXT DEFAULT '', bio TEXT DEFAULT '',
  interests TEXT DEFAULT '[]', visibility TEXT DEFAULT 'platform', notif_prefs TEXT DEFAULT '{}', updated TEXT);
CREATE TABLE IF NOT EXISTS connections(id INTEGER PRIMARY KEY AUTOINCREMENT, a INTEGER NOT NULL, b INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending', message TEXT DEFAULT '', created TEXT, updated TEXT, UNIQUE(a,b));
CREATE TABLE IF NOT EXISTS blocks(user_id INTEGER NOT NULL, blocked INTEGER NOT NULL, created TEXT, PRIMARY KEY(user_id,blocked));
CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, kind TEXT NOT NULL, title TEXT NOT NULL, body TEXT DEFAULT '', tags TEXT DEFAULT '[]', visibility TEXT DEFAULT 'platform',
  video_id TEXT, material_id INTEGER, status TEXT DEFAULT 'open', accepted_comment INTEGER, created TEXT, updated TEXT, deleted INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER NOT NULL, user_id INTEGER NOT NULL, body TEXT NOT NULL, material_id INTEGER, ai INTEGER DEFAULT 0, created TEXT, deleted INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS post_likes(post_id INTEGER NOT NULL, user_id INTEGER NOT NULL, PRIMARY KEY(post_id,user_id));
CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY AUTOINCREMENT, post_id INTEGER, comment_id INTEGER, user_id INTEGER NOT NULL, reason TEXT, status TEXT DEFAULT 'open', created TEXT);
CREATE TABLE IF NOT EXISTS materials(id INTEGER PRIMARY KEY AUTOINCREMENT, owner INTEGER NOT NULL, title TEXT NOT NULL, description TEXT DEFAULT '', kind TEXT DEFAULT 'doc', tags TEXT DEFAULT '[]', visibility TEXT DEFAULT 'platform',
  filename TEXT, path TEXT, size INTEGER DEFAULT 0, sha256 TEXT, url TEXT, video_id TEXT, downloads INTEGER DEFAULT 0, created TEXT, deleted INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS material_saves(user_id INTEGER NOT NULL, material_id INTEGER NOT NULL, created TEXT, PRIMARY KEY(user_id,material_id));
CREATE TABLE IF NOT EXISTS mat_requests(id INTEGER PRIMARY KEY AUTOINCREMENT, from_user INTEGER NOT NULL, to_user INTEGER NOT NULL, material_id INTEGER, title TEXT, message TEXT DEFAULT '', status TEXT DEFAULT 'pending',
  reply TEXT DEFAULT '', answer_material INTEGER, created TEXT, updated TEXT);
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, title TEXT DEFAULT '', body TEXT DEFAULT '', tags TEXT DEFAULT '[]', video_id TEXT, t INTEGER, pinned INTEGER DEFAULT 0, color TEXT DEFAULT '', created TEXT, updated TEXT, deleted INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS decks(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, name TEXT NOT NULL, created TEXT);
CREATE TABLE IF NOT EXISTS cards(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, deck_id INTEGER, front TEXT NOT NULL, back TEXT NOT NULL, tags TEXT DEFAULT '[]', video_id TEXT, source TEXT DEFAULT 'manual',
  box INTEGER DEFAULT 1, due REAL DEFAULT 0, reps INTEGER DEFAULT 0, lapses INTEGER DEFAULT 0, created TEXT, deleted INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS social_events(id INTEGER PRIMARY KEY AUTOINCREMENT, host INTEGER NOT NULL, title TEXT NOT NULL, description TEXT DEFAULT '', kind TEXT DEFAULT 'webinar', starts REAL NOT NULL, ends REAL NOT NULL,
  capacity INTEGER DEFAULT 0, approval INTEGER DEFAULT 0, visibility TEXT DEFAULT 'platform', status TEXT DEFAULT 'scheduled', consent INTEGER DEFAULT 0, tags TEXT DEFAULT '[]', recording_url TEXT DEFAULT '', created TEXT, updated TEXT);
CREATE TABLE IF NOT EXISTS event_members(event_id INTEGER NOT NULL, user_id INTEGER NOT NULL, role TEXT DEFAULT 'attendee', status TEXT DEFAULT 'requested', requested TEXT, decided TEXT, first_join REAL, last_seen REAL, minutes REAL DEFAULT 0, ack INTEGER DEFAULT 0,
  PRIMARY KEY(event_id,user_id));
CREATE TABLE IF NOT EXISTS event_messages(id INTEGER PRIMARY KEY AUTOINCREMENT, event_id INTEGER NOT NULL, user_id INTEGER NOT NULL, kind TEXT DEFAULT 'chat', body TEXT NOT NULL, created REAL);
CREATE TABLE IF NOT EXISTS event_reminders(event_id INTEGER NOT NULL, user_id INTEGER NOT NULL, kind TEXT NOT NULL, PRIMARY KEY(event_id,user_id,kind));
CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, kind TEXT NOT NULL, title TEXT NOT NULL, body TEXT DEFAULT '', link TEXT DEFAULT '', data TEXT DEFAULT '{}', read INTEGER DEFAULT 0, created TEXT);
CREATE INDEX IF NOT EXISTS ix_notif_user ON notifications(user_id, read, id);
CREATE TABLE IF NOT EXISTS mail_queue(id INTEGER PRIMARY KEY AUTOINCREMENT, to_addr TEXT, subject TEXT, body_text TEXT, body_html TEXT, kind TEXT, status TEXT DEFAULT 'pending', tries INTEGER DEFAULT 0, next_try REAL DEFAULT 0, last_error TEXT DEFAULT '', created TEXT, sent TEXT);
CREATE TABLE IF NOT EXISTS ai_usage(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, feature TEXT, provider TEXT, ok INTEGER, ms INTEGER, user_id INTEGER);
""" + vsi_studio.SCHEMA + vsi_game.SCHEMA

POST_KINDS = ("question", "material", "request", "share", "announcement")
EVENT_KINDS = ("treinamento", "webinar", "conferencia", "cirurgia_ao_vivo", "discussao")
VIS = ("platform", "connections", "private")
MATERIAL_KINDS = ("pdf", "slides", "doc", "image", "link", "video", "dataset", "outro")
FILE_EXT = {".pdf", ".ppt", ".pptx", ".doc", ".docx", ".xls", ".xlsx", ".csv", ".txt", ".md", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".zip", ".odt", ".odp", ".ods"}
INLINE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".pdf"}
NOTIF_KINDS = {  # tipo: (rótulo, e-mail por padrão)
    "connection_request": ("Pedido de conexão", True), "connection_accepted": ("Conexão aceita", False), "post_comment": ("Resposta à sua publicação", False), "post_answered": ("Sua resposta foi aceita", False),
    "material_request": ("Pedido de material", True), "request_response": ("Resposta ao seu pedido", True), "event_invite": ("Convite para evento", True), "event_requested": ("Pedido de participação", True),
    "event_approved": ("Participação aprovada", True), "event_declined": ("Participação não aprovada", True), "event_waitlist": ("Vaga liberada", True), "event_reminder": ("Lembrete de evento", True),
    "event_starting": ("Evento começando", True), "event_cancelled": ("Evento cancelado", True), "report_new": ("Denúncia recebida", False), "medal": ("Medalhas e níveis", False), "validation_new": ("Pedido de validação", True), "validation_done": ("Resultado de validação", True), "system": ("Aviso do sistema", False)}
LEITNER = [0, 0, 1, 3, 7, 16, 35]   # dias até a próxima revisão por caixa (1..6)


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _part1(H):
    """Perfis, pessoas, conexões e comunidade. H fornece: ApiError, need, log_event, DATA, CFG(), ai, mailer, video, learn_role(user), base_url(), kick(), rate(user_id, key, n, secs)."""
    E = H.ApiError
    rate_hits = collections.defaultdict(collections.deque)

    def rate(uid, key, n, secs):
        q, t = rate_hits[(uid, key)], time.time()
        while q and q[0] < t - secs:
            q.popleft()
        if len(q) >= n:
            raise E(429, "Muitas ações em pouco tempo. Aguarde um pouco.")
        q.append(t)

    def lim(v, n, name, required=False):
        v = str(v if v is not None else "").strip()
        if required and not v:
            raise E(400, "Preencha: " + name)
        if len(v) > n:
            raise E(400, "%s: no máximo %d caracteres" % (name, n))
        return v

    def tags_of(v):
        out = []
        for t in (v if isinstance(v, list) else str(v or "").split(",")):
            t = re.sub(r"\s+", " ", str(t)).strip().lstrip("#")[:30]
            if t and t.lower() not in [x.lower() for x in out]:
                out.append(t)
        return out[:8]

    def int_id(v):
        try:
            return int(v)
        except (TypeError, ValueError):
            raise E(404, "Não encontrado")

    def d(row):
        return dict(row) if row is not None else None

    def jl(s):
        try:
            return json.loads(s or "[]")
        except ValueError:
            return []

    def name_of(conn, uid):
        r = conn.execute("SELECT name FROM users WHERE id=?", (uid,)).fetchone()
        return r["name"] if r else "Usuário removido"

    def is_admin(u):
        return u["role"] == "adm"

    def is_writer(u):
        return is_admin(u) or H.learn_role(u) in ("admin", "author", "prof")

    # ------------------------------------------------------------------ relações
    def connected(conn, a, b):
        return bool(conn.execute("SELECT 1 FROM connections WHERE status='accepted' AND ((a=? AND b=?) OR (a=? AND b=?))", (a, b, b, a)).fetchone())

    def blocked(conn, a, b):
        return bool(conn.execute("SELECT 1 FROM blocks WHERE (user_id=? AND blocked=?) OR (user_id=? AND blocked=?)", (a, b, b, a)).fetchone())

    def relation(conn, me, other):
        if me == other:
            return "self"
        if blocked(conn, me, other):
            return "blocked"
        c = conn.execute("SELECT * FROM connections WHERE (a=? AND b=?) OR (a=? AND b=?)", (me, other, other, me)).fetchone()
        if not c:
            return "none"
        if c["status"] == "accepted":
            return "connected"
        if c["status"] == "pending":
            return "pending_out" if c["a"] == me else "pending_in"
        return "none"

    def can_see(conn, u, owner, vis):
        if owner == u["id"] or is_admin(u):
            return True
        if blocked(conn, u["id"], owner):
            return False
        return vis == "platform" or (vis == "connections" and connected(conn, u["id"], owner))

    # ------------------------------------------------------------------ notificações
    def prefs_of(conn, uid):
        r = conn.execute("SELECT notif_prefs FROM profiles WHERE user_id=?", (uid,)).fetchone()
        try:
            return json.loads(r["notif_prefs"]) if r else {}
        except ValueError:
            return {}

    def notify(conn, uid, kind, title, body="", link="", data=None, actor=None):
        if actor is not None and actor == uid:
            return
        pref = prefs_of(conn, uid).get(kind, {})
        if pref.get("app") is False:
            return
        conn.execute("INSERT INTO notifications(user_id,kind,title,body,link,data,read,created) VALUES(?,?,?,?,?,?,0,?)", (uid, kind, title[:200], body[:600], link[:300], json.dumps(data or {}), now_iso()))
        want_mail = pref.get("email", NOTIF_KINDS.get(kind, ("", False))[1])
        u = conn.execute("SELECT email,active FROM users WHERE id=?", (uid,)).fetchone()
        if want_mail and u and u["active"] and H.mailer.configured():
            from vsi_mail import template
            site = (H.CFG() or {}).get("site_name", "QXMind")
            link_abs = (H.base_url().rstrip("/") + link) if link.startswith("/") else link
            text, html = template(title, [body] if body else [], "Abrir" if link else None, link_abs or None, site)
            H.mailer.enqueue(conn, u["email"], "[%s] %s" % (site, title), text, html, kind)
            H.kick()

    def notify_admins(conn, kind, title, body="", link="", actor=None):
        for a in conn.execute("SELECT id FROM users WHERE role='adm' AND active=1").fetchall():
            notify(conn, a["id"], kind, title, body, link, actor=actor)

    # ------------------------------------------------------------------ perfil e pessoas
    def profile_view(conn, uid, viewer=None, full=False):
        u = conn.execute("SELECT id,name,email FROM users WHERE id=? AND active=1", (uid,)).fetchone()
        if not u:
            raise E(404, "Usuário não encontrado")
        p = conn.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
        out = {"id": uid, "name": u["name"], "headline": p["headline"] if p else "", "specialty": p["specialty"] if p else "", "institution": p["institution"] if p else "", "city": p["city"] if p else "",
               "bio": p["bio"] if p else "", "interests": jl(p["interests"]) if p else [], "visibility": p["visibility"] if p else "platform"}
        if viewer is not None:
            out["relation"] = relation(conn, viewer["id"], uid)
            if viewer["id"] == uid or is_admin(viewer):
                out["email"] = u["email"]
        return out

    def r_me(r):
        H.need(r)
        c, u = r.conn, r.user
        p = profile_view(c, u["id"], u)
        p["notif_prefs"] = prefs_of(c, u["id"])
        counts = {"unread": c.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND read=0", (u["id"],)).fetchone()[0],
                  "connection_requests": c.execute("SELECT COUNT(*) FROM connections WHERE b=? AND status='pending'", (u["id"],)).fetchone()[0],
                  "requests_in": c.execute("SELECT COUNT(*) FROM mat_requests WHERE to_user=? AND status='pending'", (u["id"],)).fetchone()[0],
                  "cards_due": c.execute("SELECT COUNT(*) FROM cards WHERE user_id=? AND deleted=0 AND due<=?", (u["id"], time.time())).fetchone()[0]}
        return {"profile": p, "counts": counts, "role": H.learn_role(u), "can_create_events": is_writer(u), "is_admin": is_admin(u),
                "notif_kinds": {k: {"label": v[0], "email_default": v[1]} for k, v in NOTIF_KINDS.items()}, "ai": H.ai_available(), "video": H.video.providers(), "mail": H.mailer.configured()}

    def r_profile_put(r):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        vis = b.get("visibility", "platform")
        if vis not in ("platform", "connections", "private"):
            raise E(400, "Visibilidade inválida")
        prefs = {}
        for k, v in (b.get("notif_prefs") or {}).items():
            if k in NOTIF_KINDS and isinstance(v, dict):
                prefs[k] = {x: bool(v[x]) for x in ("app", "email") if x in v}
        vals = (lim(b.get("headline"), 120, "Título"), lim(b.get("specialty"), 80, "Especialidade"), lim(b.get("institution"), 120, "Instituição"), lim(b.get("city"), 80, "Cidade"), lim(b.get("bio"), 1200, "Sobre"),
                json.dumps(tags_of(b.get("interests"))), vis, json.dumps(prefs), now_iso(), u["id"])
        c.execute("INSERT INTO profiles(user_id) VALUES(?) ON CONFLICT(user_id) DO NOTHING", (u["id"],))
        c.execute("UPDATE profiles SET headline=?,specialty=?,institution=?,city=?,bio=?,interests=?,visibility=?,notif_prefs=?,updated=? WHERE user_id=?", vals)
        c.commit()
        return {"profile": profile_view(c, u["id"], u)}

    def r_people(r):
        H.need(r)
        c, u = r.conn, r.user
        q = r.q.get("q", [""])[0].strip().lower()[:60]
        spec = r.q.get("specialty", [""])[0].strip().lower()[:60]
        rows = c.execute("SELECT u.id,u.name,p.headline,p.specialty,p.institution,p.city,COALESCE(p.visibility,'platform') AS visibility FROM users u LEFT JOIN profiles p ON p.user_id=u.id WHERE u.active=1 AND u.id<>? ORDER BY u.name LIMIT 400", (u["id"],)).fetchall()
        out = []
        for x in rows:
            rel = relation(c, u["id"], x["id"])
            if rel == "blocked":
                continue
            if x["visibility"] == "private" and not is_admin(u):
                continue
            if x["visibility"] == "connections" and rel != "connected" and not is_admin(u):
                continue
            hay = " ".join([x["name"], x["headline"] or "", x["specialty"] or "", x["institution"] or "", x["city"] or ""]).lower()
            if (q and q not in hay) or (spec and spec not in (x["specialty"] or "").lower()):
                continue
            out.append({"id": x["id"], "name": x["name"], "headline": x["headline"] or "", "specialty": x["specialty"] or "", "institution": x["institution"] or "", "city": x["city"] or "", "relation": rel})
        return {"people": out[:100]}

    def r_person(r, uid):
        H.need(r)
        c, u, uid = r.conn, r.user, int_id(uid)
        rel = relation(c, u["id"], uid) if uid != u["id"] else "self"
        if rel == "blocked":
            raise E(404, "Usuário não encontrado")
        p = profile_view(c, uid, u)
        if p["visibility"] == "private" and uid != u["id"] and not is_admin(u):
            raise E(404, "Perfil privado")
        if p["visibility"] == "connections" and rel not in ("connected", "self") and not is_admin(u):
            p = {k: p[k] for k in ("id", "name", "relation")}
            p["restricted"] = True
            return {"profile": p}
        posts = [d(x) for x in c.execute("SELECT id,kind,title,created FROM posts WHERE user_id=? AND deleted=0 AND visibility='platform' ORDER BY id DESC LIMIT 5", (uid,)).fetchall()]
        def nb(x):
            return {(q["b"] if q["a"] == x else q["a"]) for q in c.execute("SELECT a,b FROM connections WHERE status='accepted' AND (a=? OR b=?)", (x, x)).fetchall()}
        mutual = len(nb(u["id"]) & nb(uid))
        n_conn = c.execute("SELECT COUNT(*) FROM connections WHERE status='accepted' AND (a=? OR b=?)", (uid, uid)).fetchone()[0]
        return {"profile": p, "posts": posts, "connections": n_conn, "mutual": mutual}

    # ------------------------------------------------------------------ conexões
    def r_conn_list(r):
        H.need(r)
        c, u = r.conn, r.user
        def item(x, other):
            return {"id": x["id"], "user": other, "name": name_of(c, other), "message": x["message"], "status": x["status"], "created": x["created"]}
        rows = c.execute("SELECT * FROM connections WHERE a=? OR b=? ORDER BY id DESC", (u["id"], u["id"])).fetchall()
        return {"connected": [item(x, x["b"] if x["a"] == u["id"] else x["a"]) for x in rows if x["status"] == "accepted"], "incoming": [item(x, x["a"]) for x in rows if x["status"] == "pending" and x["b"] == u["id"]],
                "outgoing": [item(x, x["b"]) for x in rows if x["status"] == "pending" and x["a"] == u["id"]],
                "blocked": [{"user": x["blocked"], "name": name_of(c, x["blocked"])} for x in c.execute("SELECT blocked FROM blocks WHERE user_id=?", (u["id"],)).fetchall()]}

    def r_conn_create(r):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        to = int_id(b.get("to"))
        rate(u["id"], "conn", 30, 3600)
        if to == u["id"] or not c.execute("SELECT 1 FROM users WHERE id=? AND active=1", (to,)).fetchone():
            raise E(400, "Usuário inválido")
        if blocked(c, u["id"], to):
            raise E(403, "Não é possível conectar com este usuário")
        ex = c.execute("SELECT * FROM connections WHERE (a=? AND b=?) OR (a=? AND b=?)", (u["id"], to, to, u["id"])).fetchone()
        if ex and ex["status"] == "accepted":
            raise E(409, "Vocês já estão conectados")
        if ex and ex["status"] == "pending":
            if ex["b"] == u["id"]:   # o outro já tinha pedido: aceitar
                c.execute("UPDATE connections SET status='accepted',updated=? WHERE id=?", (now_iso(), ex["id"]))
                notify(c, ex["a"], "connection_accepted", "%s aceitou sua conexão" % u["name"], link="/static/learn.html#/people/%d" % u["id"], actor=u["id"])
                c.commit()
                return {"status": "accepted"}
            raise E(409, "Pedido já enviado")
        msg = lim(b.get("message"), 300, "Mensagem")
        if ex:
            c.execute("UPDATE connections SET a=?,b=?,status='pending',message=?,updated=? WHERE id=?", (u["id"], to, msg, now_iso(), ex["id"]))
        else:
            c.execute("INSERT INTO connections(a,b,status,message,created,updated) VALUES(?,?,?,?,?,?)", (u["id"], to, "pending", msg, now_iso(), now_iso()))
        notify(c, to, "connection_request", "%s quer se conectar com você" % u["name"], msg, "/static/learn.html#/dashboard/network", actor=u["id"])
        c.commit()
        return {"status": "pending"}

    def r_conn_respond(r, cid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        x = c.execute("SELECT * FROM connections WHERE id=? AND b=? AND status='pending'", (int_id(cid), u["id"])).fetchone()
        if not x:
            raise E(404, "Pedido não encontrado")
        act = b.get("action")
        if act == "accept":
            c.execute("UPDATE connections SET status='accepted',updated=? WHERE id=?", (now_iso(), x["id"]))
            notify(c, x["a"], "connection_accepted", "%s aceitou sua conexão" % u["name"], link="/static/learn.html#/people/%d" % u["id"], actor=u["id"])
        elif act == "decline":
            c.execute("UPDATE connections SET status='declined',updated=? WHERE id=?", (now_iso(), x["id"]))
        else:
            raise E(400, "Ação inválida")
        c.commit()
        return {"ok": True}

    def r_conn_delete(r, cid):
        H.need(r)
        c, u = r.conn, r.user
        x = c.execute("SELECT * FROM connections WHERE id=? AND (a=? OR b=?)", (int_id(cid), u["id"], u["id"])).fetchone()
        if not x:
            raise E(404, "Conexão não encontrada")
        c.execute("DELETE FROM connections WHERE id=?", (x["id"],))
        c.commit()
        return {"ok": True}

    def r_block(r):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        other = int_id(b.get("user"))
        if other == u["id"]:
            raise E(400, "Usuário inválido")
        if b.get("block", True):
            c.execute("INSERT OR IGNORE INTO blocks(user_id,blocked,created) VALUES(?,?,?)", (u["id"], other, now_iso()))
            c.execute("DELETE FROM connections WHERE (a=? AND b=?) OR (a=? AND b=?)", (u["id"], other, other, u["id"]))
        else:
            c.execute("DELETE FROM blocks WHERE user_id=? AND blocked=?", (u["id"], other))
        c.commit()
        return {"ok": True}

    # ------------------------------------------------------------------ comunidade
    def post_view(c, u, p, comments=False):
        me = u["id"]
        out = {"id": p["id"], "kind": p["kind"], "title": p["title"], "body": p["body"], "tags": jl(p["tags"]), "visibility": p["visibility"], "video_id": p["video_id"], "material_id": p["material_id"],
               "status": p["status"], "accepted_comment": p["accepted_comment"], "created": p["created"], "author": {"id": p["user_id"], "name": name_of(c, p["user_id"])},
               "likes": c.execute("SELECT COUNT(*) FROM post_likes WHERE post_id=?", (p["id"],)).fetchone()[0], "liked": bool(c.execute("SELECT 1 FROM post_likes WHERE post_id=? AND user_id=?", (p["id"], me)).fetchone()),
               "comment_count": c.execute("SELECT COUNT(*) FROM comments WHERE post_id=? AND deleted=0", (p["id"],)).fetchone()[0], "mine": p["user_id"] == me}
        if p["material_id"]:
            m = c.execute("SELECT id,title,kind FROM materials WHERE id=? AND deleted=0", (p["material_id"],)).fetchone()
            out["material"] = d(m)
        if comments:
            out["comments"] = [{"id": x["id"], "body": x["body"], "created": x["created"], "ai": bool(x["ai"]), "material_id": x["material_id"], "author": {"id": x["user_id"], "name": name_of(c, x["user_id"])},
                                "accepted": x["id"] == p["accepted_comment"], "mine": x["user_id"] == me} for x in c.execute("SELECT * FROM comments WHERE post_id=? AND deleted=0 ORDER BY id", (p["id"],)).fetchall()]
        return out

    def visible_post(c, u, pid):
        p = c.execute("SELECT * FROM posts WHERE id=? AND deleted=0", (pid,)).fetchone()
        if not p or not can_see(c, u, p["user_id"], p["visibility"]):
            raise E(404, "Publicação não encontrada")
        return p

    def r_posts(r):
        H.need(r)
        c, u = r.conn, r.user
        kind, tag, q = r.q.get("kind", [""])[0], r.q.get("tag", [""])[0].lower(), r.q.get("q", [""])[0].lower()[:80]
        mine, status = r.q.get("mine", [""])[0] == "1", r.q.get("status", [""])[0]
        before = r.q.get("before", ["0"])[0]
        rows = c.execute("SELECT * FROM posts WHERE deleted=0 AND (?=0 OR id<?) ORDER BY id DESC LIMIT 300", (int(before) if before.isdigit() else 0,) * 2).fetchall()
        out = []
        for p in rows:
            if mine and p["user_id"] != u["id"]:
                continue
            if kind and p["kind"] != kind or (status and p["status"] != status):
                continue
            if not can_see(c, u, p["user_id"], p["visibility"]):
                continue
            if tag and tag not in [t.lower() for t in jl(p["tags"])]:
                continue
            if q and q not in (p["title"] + " " + p["body"]).lower():
                continue
            out.append(post_view(c, u, p))
            if len(out) >= 25:
                break
        return {"posts": out}

    def r_post_create(r):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        rate(u["id"], "post", 20, 3600)
        kind = b.get("kind", "share")
        if kind not in POST_KINDS or (kind == "announcement" and not is_writer(u)):
            raise E(400 if kind not in POST_KINDS else 403, "Tipo de publicação inválido" if kind not in POST_KINDS else "Somente professores, autores e administradores publicam avisos")
        vis = b.get("visibility", "platform")
        if vis not in ("platform", "connections"):
            raise E(400, "Visibilidade inválida")
        mid = b.get("material_id")
        if mid:
            m = c.execute("SELECT * FROM materials WHERE id=? AND deleted=0", (int_id(mid),)).fetchone()
            if not m or not can_see(c, u, m["owner"], m["visibility"]):
                raise E(400, "Material inválido")
        vid = lim(b.get("video_id"), 40, "Vídeo")
        cur = c.execute("INSERT INTO posts(user_id,kind,title,body,tags,visibility,video_id,material_id,status,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                        (u["id"], kind, lim(b.get("title"), 160, "Título", True), lim(b.get("body"), 8000, "Texto"), json.dumps(tags_of(b.get("tags"))), vis, vid or None, int(mid) if mid else None, "open", now_iso(), now_iso()))
        c.commit()
        return {"id": cur.lastrowid}

    def r_post_get(r, pid):
        H.need(r)
        c, u = r.conn, r.user
        return {"post": post_view(c, u, visible_post(c, u, int_id(pid)), comments=True)}

    def r_post_put(r, pid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        p = visible_post(c, u, int_id(pid))
        if p["user_id"] != u["id"] and not is_admin(u):
            raise E(403, "Somente o autor edita")
        status = b.get("status", p["status"])
        if status not in ("open", "answered", "closed", "fulfilled"):
            raise E(400, "Estado inválido")
        c.execute("UPDATE posts SET title=?,body=?,tags=?,status=?,updated=? WHERE id=?", (lim(b.get("title", p["title"]), 160, "Título", True), lim(b.get("body", p["body"]), 8000, "Texto"), json.dumps(tags_of(b.get("tags", jl(p["tags"])))), status, now_iso(), p["id"]))
        c.commit()
        return {"ok": True}

    def r_post_delete(r, pid):
        H.need(r)
        c, u = r.conn, r.user
        p = c.execute("SELECT * FROM posts WHERE id=? AND deleted=0", (int_id(pid),)).fetchone()
        if not p or (p["user_id"] != u["id"] and not is_admin(u)):
            raise E(404, "Publicação não encontrada")
        c.execute("UPDATE posts SET deleted=1 WHERE id=?", (p["id"],))
        c.commit()
        return {"ok": True}

    def r_post_like(r, pid):
        H.need(r)
        c, u = r.conn, r.user
        p = visible_post(c, u, int_id(pid))
        had = c.execute("SELECT 1 FROM post_likes WHERE post_id=? AND user_id=?", (p["id"], u["id"])).fetchone()
        if had:
            c.execute("DELETE FROM post_likes WHERE post_id=? AND user_id=?", (p["id"], u["id"]))
        else:
            c.execute("INSERT INTO post_likes(post_id,user_id) VALUES(?,?)", (p["id"], u["id"]))
        c.commit()
        return {"liked": not had, "likes": c.execute("SELECT COUNT(*) FROM post_likes WHERE post_id=?", (p["id"],)).fetchone()[0]}

    def r_comment_create(r, pid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        rate(u["id"], "comment", 60, 3600)
        p = visible_post(c, u, int_id(pid))
        if p["status"] == "closed":
            raise E(409, "Publicação encerrada")
        mid = b.get("material_id")
        if mid:
            m = c.execute("SELECT * FROM materials WHERE id=? AND deleted=0", (int_id(mid),)).fetchone()
            if not m or not can_see(c, u, m["owner"], m["visibility"]):
                raise E(400, "Material inválido")
        cur = c.execute("INSERT INTO comments(post_id,user_id,body,material_id,ai,created) VALUES(?,?,?,?,?,?)", (p["id"], u["id"], lim(b.get("body"), 4000, "Comentário", True), int(mid) if mid else None, 0, now_iso()))
        notify(c, p["user_id"], "post_comment", "%s respondeu: %s" % (u["name"], p["title"][:80]), lim(b.get("body"), 140, "x"), "/static/learn.html#/community/%d" % p["id"], actor=u["id"])
        c.commit()
        return {"id": cur.lastrowid}

    def r_comment_delete(r, cid):
        H.need(r)
        c, u = r.conn, r.user
        x = c.execute("SELECT * FROM comments WHERE id=? AND deleted=0", (int_id(cid),)).fetchone()
        if not x or (x["user_id"] != u["id"] and not is_admin(u)):
            raise E(404, "Comentário não encontrado")
        c.execute("UPDATE comments SET deleted=1 WHERE id=?", (x["id"],))
        c.commit()
        return {"ok": True}

    def r_post_accept(r, pid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        p = visible_post(c, u, int_id(pid))
        if p["user_id"] != u["id"]:
            raise E(403, "Somente o autor da publicação escolhe a resposta")
        x = c.execute("SELECT * FROM comments WHERE id=? AND post_id=? AND deleted=0", (int_id(b.get("comment_id")), p["id"])).fetchone()
        if not x:
            raise E(404, "Comentário não encontrado")
        c.execute("UPDATE posts SET accepted_comment=?,status=?,updated=? WHERE id=?", (x["id"], "fulfilled" if p["kind"] in ("request", "material") else "answered", now_iso(), p["id"]))
        notify(c, x["user_id"], "post_answered", "Sua resposta foi aceita em: %s" % p["title"][:80], link="/static/learn.html#/community/%d" % p["id"], actor=u["id"])
        c.commit()
        return {"ok": True}

    def r_post_report(r, pid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        rate(u["id"], "report", 10, 3600)
        p = visible_post(c, u, int_id(pid))
        c.execute("INSERT INTO reports(post_id,comment_id,user_id,reason,created) VALUES(?,?,?,?,?)", (p["id"], int(b["comment_id"]) if b.get("comment_id") else None, u["id"], lim(b.get("reason"), 500, "Motivo", True), now_iso()))
        notify_admins(c, "report_new", "Nova denúncia: %s" % p["title"][:80], lim(b.get("reason"), 140, "x"), "/#/social-admin", actor=u["id"])
        c.commit()
        return {"ok": True}

    routes = [
        ("GET", r"/api/social/me", r_me, True), ("PUT", r"/api/social/profile", r_profile_put, True), ("GET", r"/api/social/people", r_people, True), ("GET", r"/api/social/people/(\d+)", r_person, True),
        ("GET", r"/api/social/connections", r_conn_list, True), ("POST", r"/api/social/connections", r_conn_create, True), ("POST", r"/api/social/connections/(\d+)/respond", r_conn_respond, True),
        ("DELETE", r"/api/social/connections/(\d+)", r_conn_delete, True), ("POST", r"/api/social/block", r_block, True),
        ("GET", r"/api/social/posts", r_posts, True), ("POST", r"/api/social/posts", r_post_create, True), ("GET", r"/api/social/posts/(\d+)", r_post_get, True), ("PUT", r"/api/social/posts/(\d+)", r_post_put, True),
        ("DELETE", r"/api/social/posts/(\d+)", r_post_delete, True), ("POST", r"/api/social/posts/(\d+)/like", r_post_like, True), ("POST", r"/api/social/posts/(\d+)/comments", r_comment_create, True),
        ("DELETE", r"/api/social/comments/(\d+)", r_comment_delete, True), ("POST", r"/api/social/posts/(\d+)/accept", r_post_accept, True), ("POST", r"/api/social/posts/(\d+)/report", r_post_report, True)]
    ctx = {"E": E, "rate": rate, "lim": lim, "tags_of": tags_of, "int_id": int_id, "d": d, "jl": jl, "name_of": name_of, "is_admin": is_admin, "is_writer": is_writer, "connected": connected, "blocked": blocked,
           "can_see": can_see, "notify": notify, "notify_admins": notify_admins, "post_view": post_view, "visible_post": visible_post, "H": H}
    return routes, ctx


def _part2(X):
    """Materiais, pedidos de material, anotações, cards de estudo (repetição espaçada) e recursos de IA."""
    E, H, lim, tags_of, int_id, d, jl, name_of, can_see, notify = X["E"], X["H"], X["lim"], X["tags_of"], X["int_id"], X["d"], X["jl"], X["name_of"], X["can_see"], X["notify"]
    rate, is_admin, is_writer = X["rate"], X["is_admin"], X["is_writer"]

    # ------------------------------------------------------------------ materiais
    def mat_view(c, u, m):
        return {"id": m["id"], "title": m["title"], "description": m["description"], "kind": m["kind"], "tags": jl(m["tags"]), "visibility": m["visibility"], "owner": {"id": m["owner"], "name": name_of(c, m["owner"])},
                "filename": m["filename"], "size": m["size"], "url": m["url"], "video_id": m["video_id"], "downloads": m["downloads"], "created": m["created"], "mine": m["owner"] == u["id"],
                "has_file": bool(m["path"]), "saved": bool(c.execute("SELECT 1 FROM material_saves WHERE user_id=? AND material_id=?", (u["id"], m["id"])).fetchone())}

    def visible_mat(c, u, mid):
        m = c.execute("SELECT * FROM materials WHERE id=? AND deleted=0", (mid,)).fetchone()
        if not m:
            raise E(404, "Material não encontrado")
        if not can_see(c, u, m["owner"], m["visibility"]):
            # quem pediu e teve o pedido atendido pelo dono recebe acesso a esse material, mesmo que ele seja restrito
            if not c.execute("SELECT 1 FROM mat_requests WHERE from_user=? AND answer_material=? AND status='fulfilled'", (u["id"], mid)).fetchone():
                raise E(404, "Material não encontrado")
        return m

    def r_materials(r):
        H.need(r)
        c, u = r.conn, r.user
        q, kind, tag = r.q.get("q", [""])[0].lower()[:80], r.q.get("kind", [""])[0], r.q.get("tag", [""])[0].lower()
        mine, saved = r.q.get("mine", [""])[0] == "1", r.q.get("saved", [""])[0] == "1"
        out = []
        for m in c.execute("SELECT * FROM materials WHERE deleted=0 ORDER BY id DESC LIMIT 400").fetchall():
            if mine and m["owner"] != u["id"] or (kind and m["kind"] != kind) or not can_see(c, u, m["owner"], m["visibility"]):
                continue
            if saved and not c.execute("SELECT 1 FROM material_saves WHERE user_id=? AND material_id=?", (u["id"], m["id"])).fetchone():
                continue
            if tag and tag not in [t.lower() for t in jl(m["tags"])] or (q and q not in (m["title"] + " " + m["description"]).lower()):
                continue
            out.append(mat_view(c, u, m))
            if len(out) >= 60:
                break
        return {"materials": out}

    def r_mat_create(r):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        rate(u["id"], "material", 30, 3600)
        kind, vis = b.get("kind", "doc"), b.get("visibility", "platform")
        if kind not in MATERIAL_KINDS or vis not in VIS:
            raise E(400, "Tipo ou visibilidade inválidos")
        url = lim(b.get("url"), 500, "Endereço")
        if kind == "link" and not re.match(r"^https?://[^\s]+$", url):
            raise E(400, "Informe um endereço http(s) válido")
        if kind != "link":
            url = ""
        cur = c.execute("INSERT INTO materials(owner,title,description,kind,tags,visibility,url,video_id,created) VALUES(?,?,?,?,?,?,?,?,?)",
                        (u["id"], lim(b.get("title"), 160, "Título", True), lim(b.get("description"), 3000, "Descrição"), kind, json.dumps(tags_of(b.get("tags"))), vis, url or None, lim(b.get("video_id"), 40, "Vídeo") or None, now_iso()))
        c.commit()
        return {"id": cur.lastrowid, "needs_file": kind != "link"}

    def r_mat_upload(r, mid):
        H.need(r)
        c, u = r.conn, r.user
        m = c.execute("SELECT * FROM materials WHERE id=? AND deleted=0", (int_id(mid),)).fetchone()
        if not m or (m["owner"] != u["id"] and not is_admin(u)):
            raise E(404, "Material não encontrado")
        ext = "." + re.sub(r"[^a-z0-9]", "", r.q.get("ext", [""])[0].lower())
        if ext not in FILE_EXT:
            raise E(400, "Formato não permitido. Aceitos: " + ", ".join(sorted(e[1:] for e in FILE_EXT)))
        limit = int((H.CFG() or {}).get("material_max_mb", 100)) * 1048576
        dest = os.path.join(H.DATA, "uploads", "social", "m%d-%s%s" % (m["id"], secrets.token_hex(4), ext))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        sha = r.save_body(dest, limit)
        if m["path"] and os.path.exists(m["path"]):
            os.remove(m["path"])
        fname = re.sub(r"[^A-Za-z0-9._ -]", "_", r.q.get("name", [m["title"]])[0])[:80] or "material"
        if not fname.lower().endswith(ext):
            fname += ext
        c.execute("UPDATE materials SET path=?,filename=?,size=?,sha256=? WHERE id=?", (dest, fname, os.path.getsize(dest), sha, m["id"]))
        c.commit()
        return {"id": m["id"], "sha256": sha, "size": os.path.getsize(dest), "filename": fname}

    def r_mat_download(r, mid):
        H.need(r)
        c, u = r.conn, r.user
        m = visible_mat(c, u, int_id(mid))
        if not m["path"] or not os.path.exists(m["path"]):
            raise E(404, "Este material não tem arquivo")
        if r.q.get("inline", [""])[0] != "1":   # abrir a prévia não conta como download
            c.execute("UPDATE materials SET downloads=downloads+1 WHERE id=?", (m["id"],))
            c.commit()
        ext = os.path.splitext(m["path"])[1].lower()
        return ("file", m["path"], m["filename"] or os.path.basename(m["path"]), r.q.get("inline", [""])[0] == "1" and ext in INLINE_EXT)

    def r_mat_put(r, mid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        m = c.execute("SELECT * FROM materials WHERE id=? AND deleted=0", (int_id(mid),)).fetchone()
        if not m or (m["owner"] != u["id"] and not is_admin(u)):
            raise E(404, "Material não encontrado")
        vis = b.get("visibility", m["visibility"])
        if vis not in VIS:
            raise E(400, "Visibilidade inválida")
        c.execute("UPDATE materials SET title=?,description=?,tags=?,visibility=? WHERE id=?", (lim(b.get("title", m["title"]), 160, "Título", True), lim(b.get("description", m["description"]), 3000, "Descrição"), json.dumps(tags_of(b.get("tags", jl(m["tags"])))), vis, m["id"]))
        c.commit()
        return {"ok": True}

    def r_mat_delete(r, mid):
        H.need(r)
        c, u = r.conn, r.user
        m = c.execute("SELECT * FROM materials WHERE id=? AND deleted=0", (int_id(mid),)).fetchone()
        if not m or (m["owner"] != u["id"] and not is_admin(u)):
            raise E(404, "Material não encontrado")
        if m["path"] and os.path.exists(m["path"]):
            os.remove(m["path"])
        c.execute("UPDATE materials SET deleted=1,path=NULL WHERE id=?", (m["id"],))
        c.commit()
        return {"ok": True}

    def r_mat_save(r, mid):
        H.need(r)
        c, u = r.conn, r.user
        m = visible_mat(c, u, int_id(mid))
        had = c.execute("SELECT 1 FROM material_saves WHERE user_id=? AND material_id=?", (u["id"], m["id"])).fetchone()
        if had:
            c.execute("DELETE FROM material_saves WHERE user_id=? AND material_id=?", (u["id"], m["id"]))
        else:
            c.execute("INSERT INTO material_saves(user_id,material_id,created) VALUES(?,?,?)", (u["id"], m["id"], now_iso()))
        c.commit()
        return {"saved": not had}

    # ------------------------------------------------------------------ pedidos diretos de material
    def req_view(c, x):
        return {"id": x["id"], "from": {"id": x["from_user"], "name": name_of(c, x["from_user"])}, "to": {"id": x["to_user"], "name": name_of(c, x["to_user"])}, "material_id": x["material_id"], "title": x["title"], "message": x["message"],
                "status": x["status"], "reply": x["reply"], "answer_material": x["answer_material"], "created": x["created"], "updated": x["updated"]}

    def r_req_create(r):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        rate(u["id"], "matreq", 20, 3600)
        to = int_id(b.get("to"))
        if to == u["id"] or not c.execute("SELECT 1 FROM users WHERE id=? AND active=1", (to,)).fetchone() or X["blocked"](c, u["id"], to):
            raise E(400, "Destinatário inválido")
        mid = b.get("material_id")
        title = lim(b.get("title"), 160, "Assunto")
        if mid:
            m = c.execute("SELECT * FROM materials WHERE id=? AND deleted=0 AND owner=?", (int_id(mid), to)).fetchone()
            if not m:
                raise E(400, "Material inválido")
            title = title or m["title"]
        if not title:
            raise E(400, "Informe o assunto ou escolha um material")
        cur = c.execute("INSERT INTO mat_requests(from_user,to_user,material_id,title,message,status,created,updated) VALUES(?,?,?,?,?,'pending',?,?)", (u["id"], to, int(mid) if mid else None, title, lim(b.get("message"), 1000, "Mensagem"), now_iso(), now_iso()))
        notify(c, to, "material_request", "%s pediu: %s" % (u["name"], title[:80]), lim(b.get("message"), 140, "x"), "/static/learn.html#/dashboard/requests", data={"request_id": cur.lastrowid}, actor=u["id"])
        c.commit()
        return {"id": cur.lastrowid}

    def r_req_list(r):
        H.need(r)
        c, u = r.conn, r.user
        box = r.q.get("box", ["in"])[0]
        col = "to_user" if box == "in" else "from_user"
        return {"requests": [req_view(c, x) for x in c.execute("SELECT * FROM mat_requests WHERE %s=? ORDER BY id DESC LIMIT 100" % col, (u["id"],)).fetchall()]}

    def r_req_respond(r, rid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        x = c.execute("SELECT * FROM mat_requests WHERE id=? AND to_user=?", (int_id(rid), u["id"])).fetchone()
        if not x:
            raise E(404, "Pedido não encontrado")
        act, reply, am = b.get("action"), lim(b.get("message"), 1000, "Mensagem"), None
        if act not in ("accept", "decline", "fulfill"):
            raise E(400, "Ação inválida")
        if act == "fulfill":
            m = c.execute("SELECT * FROM materials WHERE id=? AND deleted=0 AND owner=?", (int_id(b.get("material_id")), u["id"])).fetchone()
            if not m:
                raise E(400, "Escolha um material seu")
            am = m["id"]
        status = {"accept": "accepted", "decline": "declined", "fulfill": "fulfilled"}[act]
        c.execute("UPDATE mat_requests SET status=?,reply=?,answer_material=?,updated=? WHERE id=?", (status, reply, am, now_iso(), x["id"]))
        notify(c, x["from_user"], "request_response", "%s respondeu ao seu pedido" % u["name"], {"accept": "Aceito", "decline": "Recusado", "fulfill": "Material enviado"}[act] + (": " + reply[:100] if reply else ""), "/static/learn.html#/dashboard/requests", data={"request_id": x["id"]}, actor=u["id"])
        c.commit()
        return {"ok": True, "status": status}

    # ------------------------------------------------------------------ anotações
    def note_view(n):
        return {"id": n["id"], "title": n["title"], "body": n["body"], "tags": jl(n["tags"]), "video_id": n["video_id"], "t": n["t"], "pinned": bool(n["pinned"]), "color": n["color"], "created": n["created"], "updated": n["updated"]}

    def r_notes(r):
        H.need(r)
        c, u = r.conn, r.user
        q, tag, vid = r.q.get("q", [""])[0].lower()[:80], r.q.get("tag", [""])[0].lower(), r.q.get("video", [""])[0]
        out = []
        for n in c.execute("SELECT * FROM notes WHERE user_id=? AND deleted=0 ORDER BY pinned DESC, updated DESC LIMIT 500", (u["id"],)).fetchall():
            if vid and n["video_id"] != vid or (tag and tag not in [t.lower() for t in jl(n["tags"])]) or (q and q not in (n["title"] + " " + n["body"]).lower()):
                continue
            out.append(note_view(n))
        return {"notes": out}

    def r_note_save(r, nid=None):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        body, title = lim(b.get("body"), 20000, "Texto"), lim(b.get("title"), 160, "Título")
        if not (body or title):
            raise E(400, "Escreva algo")
        t = b.get("t")
        t = int(t) if isinstance(t, (int, float)) and t >= 0 else None
        color = b.get("color", "") if b.get("color", "") in ("", "yellow", "green", "blue", "pink", "purple") else ""
        if nid is None:
            rate(u["id"], "note", 120, 3600)
            if c.execute("SELECT COUNT(*) FROM notes WHERE user_id=? AND deleted=0", (u["id"],)).fetchone()[0] >= 3000:
                raise E(409, "Limite de anotações atingido")
            cur = c.execute("INSERT INTO notes(user_id,title,body,tags,video_id,t,pinned,color,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (u["id"], title, body, json.dumps(tags_of(b.get("tags"))), lim(b.get("video_id"), 40, "Vídeo") or None, t, 1 if b.get("pinned") else 0, color, now_iso(), now_iso()))
            c.commit()
            return {"id": cur.lastrowid}
        n = c.execute("SELECT * FROM notes WHERE id=? AND user_id=? AND deleted=0", (int_id(nid), u["id"])).fetchone()
        if not n:
            raise E(404, "Anotação não encontrada")
        c.execute("UPDATE notes SET title=?,body=?,tags=?,pinned=?,color=?,updated=? WHERE id=?", (title, body, json.dumps(tags_of(b.get("tags", jl(n["tags"])))), 1 if b.get("pinned") else 0, color, now_iso(), n["id"]))
        c.commit()
        return {"id": n["id"]}

    def r_note_delete(r, nid):
        H.need(r)
        c, u = r.conn, r.user
        if not c.execute("SELECT 1 FROM notes WHERE id=? AND user_id=? AND deleted=0", (int_id(nid), u["id"])).fetchone():
            raise E(404, "Anotação não encontrada")
        c.execute("UPDATE notes SET deleted=1 WHERE id=?", (int_id(nid),))
        c.commit()
        return {"ok": True}

    # ------------------------------------------------------------------ cards (baralhos + repetição espaçada)
    def r_decks(r):
        H.need(r)
        c, u = r.conn, r.user
        rows = c.execute("SELECT * FROM decks WHERE user_id=? ORDER BY name", (u["id"],)).fetchall()
        t = time.time()
        return {"decks": [{"id": x["id"], "name": x["name"], "cards": c.execute("SELECT COUNT(*) FROM cards WHERE deck_id=? AND deleted=0", (x["id"],)).fetchone()[0],
                           "due": c.execute("SELECT COUNT(*) FROM cards WHERE deck_id=? AND deleted=0 AND due<=?", (x["id"], t)).fetchone()[0]} for x in rows]}

    def r_deck_create(r):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        if c.execute("SELECT COUNT(*) FROM decks WHERE user_id=?", (u["id"],)).fetchone()[0] >= 100:
            raise E(409, "Limite de baralhos atingido")
        cur = c.execute("INSERT INTO decks(user_id,name,created) VALUES(?,?,?)", (u["id"], lim(b.get("name"), 60, "Nome", True), now_iso()))
        c.commit()
        return {"id": cur.lastrowid}

    def r_deck_delete(r, did):
        H.need(r)
        c, u = r.conn, r.user
        if not c.execute("SELECT 1 FROM decks WHERE id=? AND user_id=?", (int_id(did), u["id"])).fetchone():
            raise E(404, "Baralho não encontrado")
        c.execute("UPDATE cards SET deleted=1 WHERE deck_id=? AND user_id=?", (int_id(did), u["id"]))
        c.execute("DELETE FROM decks WHERE id=?", (int_id(did),))
        c.commit()
        return {"ok": True}

    def card_view(x):
        return {"id": x["id"], "deck_id": x["deck_id"], "front": x["front"], "back": x["back"], "tags": jl(x["tags"]), "video_id": x["video_id"], "source": x["source"], "box": x["box"], "due": x["due"], "reps": x["reps"], "lapses": x["lapses"]}

    def r_cards(r):
        H.need(r)
        c, u = r.conn, r.user
        deck, due = r.q.get("deck", [""])[0], r.q.get("due", [""])[0] == "1"
        sql, args = "SELECT * FROM cards WHERE user_id=? AND deleted=0", [u["id"]]
        if deck.isdigit():
            sql += " AND deck_id=?"
            args.append(int(deck))
        if due:
            sql += " AND due<=?"
            args.append(time.time())
        return {"cards": [card_view(x) for x in c.execute(sql + " ORDER BY due, id LIMIT 300", args).fetchall()]}

    def add_cards(c, u, deck_id, items, source):
        if deck_id is not None and not c.execute("SELECT 1 FROM decks WHERE id=? AND user_id=?", (deck_id, u["id"])).fetchone():
            raise E(404, "Baralho não encontrado")
        if c.execute("SELECT COUNT(*) FROM cards WHERE user_id=? AND deleted=0", (u["id"],)).fetchone()[0] + len(items) > 5000:
            raise E(409, "Limite de cards atingido")
        ids = []
        for it in items[:50]:
            cur = c.execute("INSERT INTO cards(user_id,deck_id,front,back,tags,video_id,source,box,due,created) VALUES(?,?,?,?,?,?,?,1,0,?)",
                            (u["id"], deck_id, lim(it.get("front"), 600, "Frente", True), lim(it.get("back"), 1500, "Verso", True), json.dumps(tags_of(it.get("tags"))), lim(it.get("video_id"), 40, "Vídeo") or None, source, now_iso()))
            ids.append(cur.lastrowid)
        return ids

    def r_card_create(r):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        deck = b.get("deck_id")
        ids = add_cards(c, u, int_id(deck) if deck else None, [b], "manual")
        c.commit()
        return {"id": ids[0]}

    def r_card_bulk(r):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        deck = b.get("deck_id")
        ids = add_cards(c, u, int_id(deck) if deck else None, [x for x in (b.get("cards") or []) if isinstance(x, dict)], "manual")
        c.commit()
        return {"ids": ids}

    def r_card_put(r, cid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        x = c.execute("SELECT * FROM cards WHERE id=? AND user_id=? AND deleted=0", (int_id(cid), u["id"])).fetchone()
        if not x:
            raise E(404, "Card não encontrado")
        c.execute("UPDATE cards SET front=?,back=?,tags=? WHERE id=?", (lim(b.get("front", x["front"]), 600, "Frente", True), lim(b.get("back", x["back"]), 1500, "Verso", True), json.dumps(tags_of(b.get("tags", jl(x["tags"])))), x["id"]))
        c.commit()
        return {"ok": True}

    def r_card_delete(r, cid):
        H.need(r)
        c, u = r.conn, r.user
        if not c.execute("SELECT 1 FROM cards WHERE id=? AND user_id=? AND deleted=0", (int_id(cid), u["id"])).fetchone():
            raise E(404, "Card não encontrado")
        c.execute("UPDATE cards SET deleted=1 WHERE id=?", (int_id(cid),))
        c.commit()
        return {"ok": True}

    def r_card_review(r, cid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        x = c.execute("SELECT * FROM cards WHERE id=? AND user_id=? AND deleted=0", (int_id(cid), u["id"])).fetchone()
        if not x:
            raise E(404, "Card não encontrado")
        g, box, t = b.get("grade"), x["box"], time.time()
        if g == "again":
            box, due, lapses = 1, t + 600, x["lapses"] + 1
        elif g == "hard":
            due, lapses = t + max(0.5, LEITNER[box]) * 86400 / 2, x["lapses"]
        elif g in ("good", "easy"):
            box = min(6, box + (2 if g == "easy" else 1))
            due, lapses = t + LEITNER[box] * 86400, x["lapses"]
        else:
            raise E(400, "Nota inválida (again, hard, good, easy)")
        c.execute("UPDATE cards SET box=?,due=?,reps=reps+1,lapses=? WHERE id=?", (box, due, lapses, x["id"]))
        c.commit()
        return {"box": box, "due": due}

    # ------------------------------------------------------------------ IA (Gemini → OpenAI → Pollinations → Claude)
    SYS = ("Você é um assistente de estudo para profissionais e estudantes de saúde, com foco em neurocirurgia. Responda em português do Brasil, de forma objetiva e fiel ao texto fornecido. "
           "Conteúdo educacional: NÃO dê conduta clínica para pacientes individuais nem substitua a avaliação de um especialista; quando algo for incerto, diga que é incerto. Nunca invente referências.")

    def ai_call(r, feature, system, prompt, json_mode=False, max_tokens=900):
        u = r.user
        rate(u["id"], "ai", 40, 3600)
        if not H.ai_available():
            raise E(503, "Recursos de IA indisponíveis: o administrador ainda não cadastrou credenciais (Integrações).")
        try:
            return H.ai.chat_json([{"role": "user", "content": prompt}], system=system, max_tokens=max_tokens, feature=feature, user_id=u["id"]) if json_mode else H.ai.chat([{"role": "user", "content": prompt}], system=system, max_tokens=max_tokens, feature=feature, user_id=u["id"])
        except H.AIError as e:
            raise E(503, "A IA não respondeu agora (%s). Tente novamente em instantes." % ("todas as opções falharam" if e.kind == "server" else "indisponível"))

    def source_text(r, b):
        c, u = r.conn, r.user
        if b.get("note_id"):
            n = c.execute("SELECT * FROM notes WHERE id=? AND user_id=? AND deleted=0", (int_id(b["note_id"]), u["id"])).fetchone()
            if not n:
                raise E(404, "Anotação não encontrada")
            return (n["title"] + "\n" + n["body"]).strip()
        return lim(b.get("text"), 12000, "Texto", True)

    def r_ai_summarize(r):
        H.need(r)
        b = r.json()
        res = ai_call(r, "resumo", SYS + " Responda SOMENTE com JSON: {\"summary\": string (até 120 palavras), \"key_points\": [até 6 strings], \"questions\": [até 4 perguntas de estudo]}.", "Resuma o texto a seguir:\n\n" + source_text(r, b), True)
        data = res["data"]
        return {"summary": str(data.get("summary", ""))[:1500], "key_points": [str(x)[:300] for x in (data.get("key_points") or [])][:6], "questions": [str(x)[:300] for x in (data.get("questions") or [])][:4], "provider": res["provider"]}

    def r_ai_flashcards(r):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        n = max(1, min(15, int(b.get("n", 8) or 8)))
        res = ai_call(r, "cards", SYS + " Crie flashcards objetivos. Responda SOMENTE com JSON: {\"cards\": [{\"front\": pergunta curta, \"back\": resposta curta}]}. Máximo %d cards, só com informações presentes no texto." % n, "Crie flashcards a partir de:\n\n" + source_text(r, b), True, 1400)
        cards = [{"front": str(x.get("front", ""))[:600], "back": str(x.get("back", ""))[:1500]} for x in (res["data"].get("cards") or []) if isinstance(x, dict) and x.get("front") and x.get("back")][:n]
        if not cards:
            raise E(502, "A IA não devolveu cards utilizáveis")
        out = {"cards": cards, "provider": res["provider"]}
        if b.get("save"):
            deck = b.get("deck_id")
            out["ids"] = add_cards(c, u, int_id(deck) if deck else None, cards, "ai")
            c.commit()
        return out

    def r_ai_ask(r):
        H.need(r)
        b = r.json()
        ctx = lim(b.get("context"), 6000, "Contexto")
        res = ai_call(r, "pergunta", SYS, ("Contexto:\n%s\n\n" % ctx if ctx else "") + "Pergunta: " + lim(b.get("question"), 1500, "Pergunta", True), False, 900)
        return {"answer": res["text"][:5000], "provider": res["provider"], "disclaimer": "Conteúdo gerado por IA, apenas para estudo. Confira nas fontes e com um especialista."}

    def r_ai_draft(r, pid):
        H.need(r)
        c, u = r.conn, r.user
        p = X["visible_post"](c, u, int_id(pid))
        res = ai_call(r, "rascunho", SYS + " Escreva um rascunho de resposta educativa à dúvida abaixo, em até 180 palavras, indicando incertezas.", "Título: %s\n\n%s" % (p["title"], p["body"]), False, 700)
        return {"draft": res["text"][:3000], "provider": res["provider"], "disclaimer": "Rascunho gerado por IA: revise antes de publicar."}

    def r_ai_status(r):
        H.need(r)
        return {"available": H.ai_available()}

    X["visible_mat"] = visible_mat
    routes = [
        ("GET", r"/api/social/materials", r_materials, True), ("POST", r"/api/social/materials", r_mat_create, True), ("PUT", r"/api/social/materials/(\d+)/file", r_mat_upload, True),
        ("GET", r"/api/social/materials/(\d+)/download", r_mat_download, True), ("PUT", r"/api/social/materials/(\d+)", r_mat_put, True), ("DELETE", r"/api/social/materials/(\d+)", r_mat_delete, True),
        ("POST", r"/api/social/materials/(\d+)/save", r_mat_save, True),
        ("POST", r"/api/social/requests", r_req_create, True), ("GET", r"/api/social/requests", r_req_list, True), ("POST", r"/api/social/requests/(\d+)/respond", r_req_respond, True),
        ("GET", r"/api/social/notes", r_notes, True), ("POST", r"/api/social/notes", r_note_save, True), ("PUT", r"/api/social/notes/(\d+)", r_note_save, True), ("DELETE", r"/api/social/notes/(\d+)", r_note_delete, True),
        ("GET", r"/api/social/decks", r_decks, True), ("POST", r"/api/social/decks", r_deck_create, True), ("DELETE", r"/api/social/decks/(\d+)", r_deck_delete, True),
        ("GET", r"/api/social/cards", r_cards, True), ("POST", r"/api/social/cards", r_card_create, True), ("POST", r"/api/social/cards/bulk", r_card_bulk, True), ("PUT", r"/api/social/cards/(\d+)", r_card_put, True),
        ("DELETE", r"/api/social/cards/(\d+)", r_card_delete, True), ("POST", r"/api/social/cards/(\d+)/review", r_card_review, True),
        ("POST", r"/api/social/ai/summarize", r_ai_summarize, True), ("POST", r"/api/social/ai/flashcards", r_ai_flashcards, True), ("POST", r"/api/social/ai/ask", r_ai_ask, True),
        ("POST", r"/api/social/posts/(\d+)/ai-draft", r_ai_draft, True), ("GET", r"/api/social/ai/status", r_ai_status, True)]
    return routes


def _part3(X):
    """Eventos (treinamentos, webinars, conferências, cirurgias ao vivo) com videochamada, notificações e integrações (administrador)."""
    E, H, lim, tags_of, int_id, d, jl, name_of, can_see, notify = X["E"], X["H"], X["lim"], X["tags_of"], X["int_id"], X["d"], X["jl"], X["name_of"], X["can_see"], X["notify"]
    rate, is_admin, is_writer, connected = X["rate"], X["is_admin"], X["is_writer"], X["connected"]
    OPEN_BEFORE, OPEN_AFTER = 1800, 3600

    def fmt(ts):
        return time.strftime("%d/%m/%Y %H:%M UTC", time.gmtime(ts))

    def get_event(c, eid):
        e = c.execute("SELECT * FROM social_events WHERE id=?", (eid,)).fetchone()
        if not e:
            raise E(404, "Evento não encontrado")
        return e

    def member(c, eid, uid):
        return c.execute("SELECT * FROM event_members WHERE event_id=? AND user_id=?", (eid, uid)).fetchone()

    def visible_event(c, u, eid):
        e = get_event(c, eid)
        if is_admin(u) or e["host"] == u["id"] or member(c, eid, u["id"]):
            return e
        if X["blocked"](c, u["id"], e["host"]):
            raise E(404, "Evento não encontrado")
        if e["visibility"] == "platform" or (e["visibility"] == "connections" and connected(c, u["id"], e["host"])):
            return e
        raise E(404, "Evento não encontrado")

    X["visible_event"] = visible_event

    def manager(c, u, e):
        return is_admin(u) or e["host"] == u["id"]

    def counts(c, eid):
        q = lambda st: c.execute("SELECT COUNT(*) FROM event_members WHERE event_id=? AND status=? AND role='attendee'", (eid, st)).fetchone()[0]
        return {"approved": q("approved"), "requested": q("requested"), "waitlist": q("waitlist")}

    def join_state(e, m, u):
        t = time.time()
        if e["status"] in ("cancelled", "ended"):
            return {"ok": False, "reason": "Evento %s" % ("cancelado" if e["status"] == "cancelled" else "encerrado")}
        host = e["host"] == u["id"] or (m and m["role"] in ("host", "speaker") and m["status"] == "approved")
        if not (host or (m and m["status"] == "approved") or is_admin(u)):
            return {"ok": False, "reason": "Você precisa estar inscrito e aprovado"}
        opens = e["starts"] - (3600 if host else OPEN_BEFORE)
        if t < opens:
            return {"ok": False, "reason": "A sala abre %s" % fmt(opens), "opens_at": opens}
        if t > e["ends"] + OPEN_AFTER:
            return {"ok": False, "reason": "A sala já foi encerrada"}
        return {"ok": True, "reason": ""}

    def ev_view(c, u, e):
        m = member(c, e["id"], u["id"])
        out = {"id": e["id"], "title": e["title"], "description": e["description"], "kind": e["kind"], "starts": e["starts"], "ends": e["ends"], "capacity": e["capacity"], "approval": bool(e["approval"]), "visibility": e["visibility"],
               "status": e["status"], "consent": bool(e["consent"]), "tags": jl(e["tags"]), "recording_url": e["recording_url"], "host": {"id": e["host"], "name": name_of(c, e["host"])}, "counts": counts(c, e["id"]),
               "my": {"status": m["status"], "role": m["role"], "ack": bool(m["ack"])} if m else ({"status": "host", "role": "host"} if e["host"] == u["id"] else None), "can_manage": manager(c, u, e), "joinable": join_state(e, m, u),
               "provider": H.video.providers()[0],
               "image": "/api/social/events/%d/image?v=%s" % (e["id"], os.path.basename(e["image"])[-14:-4]) if e["image"] else None, "image_src": e["image_src"] or ""}
        return out

    def parse_event(b, partial=None):
        kind = b.get("kind", partial["kind"] if partial else "webinar")
        if kind not in EVENT_KINDS:
            raise E(400, "Tipo de evento inválido")
        vis = b.get("visibility", partial["visibility"] if partial else "platform")
        if vis not in ("platform", "connections", "invite"):
            raise E(400, "Visibilidade inválida")
        try:
            starts = float(b.get("starts", partial["starts"] if partial else 0))
            ends = float(b.get("ends", partial["ends"] if partial else 0))
        except (TypeError, ValueError):
            raise E(400, "Datas inválidas")
        if not (starts > 0 and ends > starts) or ends - starts > 12 * 3600:
            raise E(400, "Informe início e fim (duração máxima de 12 h)")
        cap = int(b.get("capacity", partial["capacity"] if partial else 0) or 0)
        if not 0 <= cap <= 5000:
            raise E(400, "Capacidade inválida (0 = sem limite)")
        consent = 1 if b.get("consent", partial["consent"] if partial else False) else 0
        if kind == "cirurgia_ao_vivo" and not consent:
            raise E(400, "Para transmitir uma cirurgia ao vivo, confirme que há consentimento do paciente e que a transmissão segue as normas da instituição")
        rec = lim(b.get("recording_url", partial["recording_url"] if partial else ""), 500, "Gravação")
        if rec and not re.match(r"^https?://[^\s]+$", rec):
            raise E(400, "Endereço da gravação inválido")
        return dict(kind=kind, visibility=vis, starts=starts, ends=ends, capacity=cap, approval=1 if b.get("approval", partial["approval"] if partial else False) else 0, consent=consent, recording_url=rec,
                    title=lim(b.get("title", partial["title"] if partial else ""), 160, "Título", True), description=lim(b.get("description", partial["description"] if partial else ""), 4000, "Descrição"),
                    tags=json.dumps(tags_of(b.get("tags", jl(partial["tags"]) if partial else []))))

    def r_events(r):
        H.need(r)
        c, u = r.conn, r.user
        when, kind, t = r.q.get("when", ["upcoming"])[0], r.q.get("kind", [""])[0], time.time()
        out = []
        for e in c.execute("SELECT * FROM social_events ORDER BY starts DESC LIMIT 400").fetchall():
            try:
                visible_event(c, u, e["id"])
            except E:
                continue
            m = member(c, e["id"], u["id"])
            if kind and e["kind"] != kind:
                continue
            if when == "mine" and not (e["host"] == u["id"] or (m and m["status"] in ("approved", "requested", "waitlist"))):
                continue
            if when == "upcoming" and (e["ends"] + OPEN_AFTER < t or e["status"] in ("cancelled", "ended")):
                continue
            if when == "past" and not (e["ends"] + OPEN_AFTER < t or e["status"] == "ended"):
                continue
            out.append(ev_view(c, u, e))
        out.sort(key=lambda x: x["starts"], reverse=(when == "past"))
        return {"events": out[:60]}

    def r_event_create(r):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        if not is_writer(u):
            raise E(403, "Somente professores, autores e administradores organizam eventos")
        rate(u["id"], "event", 20, 3600)
        v = parse_event(b)
        if v["starts"] < time.time() - 3600:
            raise E(400, "O início não pode estar no passado")
        cur = c.execute("INSERT INTO social_events(host,title,description,kind,starts,ends,capacity,approval,visibility,status,consent,tags,recording_url,created,updated) VALUES(?,?,?,?,?,?,?,?,?,'scheduled',?,?,?,?,?)",
                        (u["id"], v["title"], v["description"], v["kind"], v["starts"], v["ends"], v["capacity"], v["approval"], v["visibility"], v["consent"], v["tags"], v["recording_url"], now_iso(), now_iso()))
        c.execute("INSERT INTO event_members(event_id,user_id,role,status,requested,decided) VALUES(?,?,'host','approved',?,?)", (cur.lastrowid, u["id"], now_iso(), now_iso()))
        H.log_event(c, u["id"], "evento", str(cur.lastrowid), "criado: %s" % v["title"][:80])
        c.commit()
        return {"id": cur.lastrowid}

    def r_event_get(r, eid):
        H.need(r)
        c, u = r.conn, r.user
        e = visible_event(c, u, int_id(eid))
        out = {"event": ev_view(c, u, e)}
        if manager(c, u, e):
            out["members"] = [{"user": x["user_id"], "name": name_of(c, x["user_id"]), "role": x["role"], "status": x["status"], "requested": x["requested"], "minutes": round(x["minutes"] or 0, 2)} for x in c.execute("SELECT * FROM event_members WHERE event_id=? ORDER BY requested", (e["id"],)).fetchall()]
        return out

    def r_event_put(r, eid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        e = visible_event(c, u, int_id(eid))
        if not manager(c, u, e):
            raise E(403, "Somente o organizador edita o evento")
        v = parse_event(b, e)
        moved = (v["starts"], v["ends"]) != (e["starts"], e["ends"])
        c.execute("UPDATE social_events SET title=?,description=?,kind=?,starts=?,ends=?,capacity=?,approval=?,visibility=?,consent=?,tags=?,recording_url=?,updated=? WHERE id=?",
                  (v["title"], v["description"], v["kind"], v["starts"], v["ends"], v["capacity"], v["approval"], v["visibility"], v["consent"], v["tags"], v["recording_url"], now_iso(), e["id"]))
        if moved:
            c.execute("DELETE FROM event_reminders WHERE event_id=?", (e["id"],))
            for m in c.execute("SELECT user_id FROM event_members WHERE event_id=? AND status='approved'", (e["id"],)).fetchall():
                notify(c, m["user_id"], "event_reminder", "Evento reagendado: %s" % v["title"][:80], "Novo horário: %s" % fmt(v["starts"]), "/static/learn.html#/events/%d" % e["id"], actor=u["id"])
        c.commit()
        return {"ok": True}

    def r_event_cancel(r, eid):
        H.need(r)
        c, u = r.conn, r.user
        e = visible_event(c, u, int_id(eid))
        if not manager(c, u, e):
            raise E(403, "Somente o organizador cancela")
        c.execute("UPDATE social_events SET status='cancelled',updated=? WHERE id=?", (now_iso(), e["id"]))
        for m in c.execute("SELECT user_id FROM event_members WHERE event_id=? AND status IN ('approved','requested','waitlist')", (e["id"],)).fetchall():
            notify(c, m["user_id"], "event_cancelled", "Evento cancelado: %s" % e["title"][:80], "Estava marcado para %s" % fmt(e["starts"]), "/static/learn.html#/events/%d" % e["id"], actor=u["id"])
        c.commit()
        return {"ok": True}

    def r_event_status(r, eid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        e = visible_event(c, u, int_id(eid))
        if not manager(c, u, e) or b.get("status") not in ("live", "ended"):
            raise E(403, "Somente o organizador muda o estado (live ou ended)")
        if e["status"] == "cancelled":
            raise E(409, "Evento cancelado")
        c.execute("UPDATE social_events SET status=?,updated=? WHERE id=?", (b["status"], now_iso(), e["id"]))
        c.commit()
        return {"status": b["status"]}

    def approved_count(c, eid):
        return c.execute("SELECT COUNT(*) FROM event_members WHERE event_id=? AND status='approved' AND role='attendee'", (eid,)).fetchone()[0]   # organizador e palestrantes não ocupam vaga

    def r_event_register(r, eid):
        H.need(r)
        c, u = r.conn, r.user
        e = visible_event(c, u, int_id(eid))
        if e["status"] in ("cancelled", "ended") or e["ends"] < time.time():
            raise E(409, "Inscrições encerradas")
        m = member(c, e["id"], u["id"])
        if m and m["status"] in ("approved", "requested", "waitlist"):
            return {"status": m["status"]}
        if e["host"] == u["id"]:
            return {"status": "approved"}
        if e["approval"]:
            status = "requested"
        elif e["capacity"] and approved_count(c, e["id"]) >= e["capacity"]:
            status = "waitlist"
        else:
            status = "approved"
        if m:
            c.execute("UPDATE event_members SET status=?,requested=?,decided=NULL WHERE event_id=? AND user_id=?", (status, now_iso(), e["id"], u["id"]))
        else:
            c.execute("INSERT INTO event_members(event_id,user_id,role,status,requested,decided) VALUES(?,?,'attendee',?,?,?)", (e["id"], u["id"], status, now_iso(), now_iso() if status == "approved" else None))
        if status == "requested":
            notify(c, e["host"], "event_requested", "%s pediu para participar: %s" % (u["name"], e["title"][:80]), link="/static/learn.html#/events/%d" % e["id"], actor=u["id"])
        c.commit()
        return {"status": status}

    def promote_waitlist(c, e):
        while not e["capacity"] or approved_count(c, e["id"]) < e["capacity"]:
            w = c.execute("SELECT * FROM event_members WHERE event_id=? AND status='waitlist' ORDER BY requested LIMIT 1", (e["id"],)).fetchone()
            if not w:
                break
            c.execute("UPDATE event_members SET status='approved',decided=? WHERE event_id=? AND user_id=?", (now_iso(), e["id"], w["user_id"]))
            notify(c, w["user_id"], "event_waitlist", "Vaga liberada: %s" % e["title"][:80], "Sua participação foi confirmada.", "/static/learn.html#/events/%d" % e["id"])

    def r_event_unregister(r, eid):
        H.need(r)
        c, u = r.conn, r.user
        e = visible_event(c, u, int_id(eid))
        m = member(c, e["id"], u["id"])
        if not m or e["host"] == u["id"]:
            raise E(404, "Inscrição não encontrada")
        c.execute("UPDATE event_members SET status='cancelled',decided=? WHERE event_id=? AND user_id=?", (now_iso(), e["id"], u["id"]))
        promote_waitlist(c, e)
        c.commit()
        return {"ok": True}

    def r_event_member(r, eid, uid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        e = visible_event(c, u, int_id(eid))
        if not manager(c, u, e):
            raise E(403, "Somente o organizador gerencia os participantes")
        uid, act = int_id(uid), b.get("action")
        m = member(c, e["id"], uid)
        if not m or uid == e["host"]:
            raise E(404, "Participante não encontrado")
        link = "/static/learn.html#/events/%d" % e["id"]
        if act == "approve":
            if e["capacity"] and approved_count(c, e["id"]) >= e["capacity"] and m["status"] != "approved":
                c.execute("UPDATE event_members SET status='waitlist' WHERE event_id=? AND user_id=?", (e["id"], uid))
                notify(c, uid, "event_waitlist", "Você está na lista de espera: %s" % e["title"][:80], link=link, actor=u["id"])
            else:
                c.execute("UPDATE event_members SET status='approved',decided=? WHERE event_id=? AND user_id=?", (now_iso(), e["id"], uid))
                notify(c, uid, "event_approved", "Participação aprovada: %s" % e["title"][:80], "Início: %s" % fmt(e["starts"]), link, actor=u["id"])
        elif act == "decline":
            c.execute("UPDATE event_members SET status='declined',decided=? WHERE event_id=? AND user_id=?", (now_iso(), e["id"], uid))
            notify(c, uid, "event_declined", "Participação não aprovada: %s" % e["title"][:80], link=link, actor=u["id"])
            promote_waitlist(c, e)
        elif act == "remove":
            c.execute("UPDATE event_members SET status='cancelled',decided=? WHERE event_id=? AND user_id=?", (now_iso(), e["id"], uid))
            promote_waitlist(c, e)
        elif act in ("speaker", "attendee"):
            c.execute("UPDATE event_members SET role=?,status='approved',decided=? WHERE event_id=? AND user_id=?", (act, now_iso(), e["id"], uid))
        else:
            raise E(400, "Ação inválida")
        c.commit()
        return {"ok": True}

    def r_event_invite(r, eid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        e = visible_event(c, u, int_id(eid))
        if not manager(c, u, e):
            raise E(403, "Somente o organizador convida")
        uid = int_id(b.get("user"))
        if not c.execute("SELECT 1 FROM users WHERE id=? AND active=1", (uid,)).fetchone() or X["blocked"](c, u["id"], uid):
            raise E(400, "Usuário inválido")
        role = "speaker" if b.get("role") == "speaker" else "attendee"
        if member(c, e["id"], uid):
            c.execute("UPDATE event_members SET role=?,status='approved',decided=? WHERE event_id=? AND user_id=?", (role, now_iso(), e["id"], uid))
        else:
            c.execute("INSERT INTO event_members(event_id,user_id,role,status,requested,decided) VALUES(?,?,?,'approved',?,?)", (e["id"], uid, role, now_iso(), now_iso()))
        notify(c, uid, "event_invite", "Convite: %s" % e["title"][:80], "%s convidou você%s. Início: %s" % (u["name"], " como palestrante" if role == "speaker" else "", fmt(e["starts"])), "/static/learn.html#/events/%d" % e["id"], actor=u["id"])
        c.commit()
        return {"ok": True}

    def r_event_join(r, eid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        e = visible_event(c, u, int_id(eid))
        m = member(c, e["id"], u["id"])
        st = join_state(e, m, u)
        if not st["ok"]:
            raise E(403, st["reason"])
        publisher = e["host"] == u["id"] or bool(m and m["role"] in ("host", "speaker") and m["status"] == "approved")
        if e["kind"] == "cirurgia_ao_vivo":
            if not e["consent"]:
                raise E(403, "Transmissão sem confirmação de consentimento do paciente")
            if not publisher and not b.get("ack"):
                raise E(409, "Confirme o aviso de privacidade para assistir a uma cirurgia ao vivo")
            if m and b.get("ack"):
                c.execute("UPDATE event_members SET ack=1 WHERE event_id=? AND user_id=?", (e["id"], u["id"]))
        t = time.time()
        if m:
            c.execute("UPDATE event_members SET first_join=COALESCE(first_join,?),last_seen=? WHERE event_id=? AND user_id=?", (t, t, e["id"], u["id"]))
        elif is_admin(u):
            c.execute("INSERT INTO event_members(event_id,user_id,role,status,requested,decided,first_join,last_seen) VALUES(?,?,'attendee','approved',?,?,?,?)", (e["id"], u["id"], now_iso(), now_iso(), t, t))
        if publisher and e["status"] == "scheduled":
            c.execute("UPDATE social_events SET status='live',updated=? WHERE id=?", (now_iso(), e["id"]))
        c.commit()
        force = b.get("provider") if b.get("provider") in ("agora", "jitsi") else None
        info = H.video.join_info(e["id"], u["id"], u["name"], publisher, force=force)
        info["providers"] = H.video.providers()
        info["notice"] = "Transmissão e gravação sem autorização são proibidas. Não exiba dados que identifiquem pacientes." if e["kind"] == "cirurgia_ao_vivo" else ""
        return info

    def r_event_presence(r, eid):
        H.need(r)
        c, u = r.conn, r.user
        e = get_event(c, int_id(eid))
        m = member(c, e["id"], u["id"])
        if not m:
            raise E(404, "Participação não encontrada")
        t = time.time()
        add = min(90.0, t - m["last_seen"]) / 60.0 if m["last_seen"] and t - m["last_seen"] < 120 else 0
        c.execute("UPDATE event_members SET last_seen=?,minutes=COALESCE(minutes,0)+? WHERE event_id=? AND user_id=?", (t, add, e["id"], u["id"]))
        c.commit()
        return {"ok": True}

    def r_ev_msgs(r, eid):
        H.need(r)
        c, u = r.conn, r.user
        e = visible_event(c, u, int_id(eid))
        m = member(c, e["id"], u["id"])
        if not (manager(c, u, e) or (m and m["status"] == "approved")):
            raise E(403, "Somente participantes aprovados")
        after = r.q.get("after", ["0"])[0]
        rows = c.execute("SELECT * FROM event_messages WHERE event_id=? AND id>? ORDER BY id DESC LIMIT 100", (e["id"], int(after) if after.isdigit() else 0)).fetchall()[::-1]
        return {"messages": [{"id": x["id"], "kind": x["kind"], "body": x["body"], "created": x["created"], "user": {"id": x["user_id"], "name": name_of(c, x["user_id"])}} for x in rows]}

    def r_ev_msg_post(r, eid):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        e = visible_event(c, u, int_id(eid))
        m = member(c, e["id"], u["id"])
        if not (manager(c, u, e) or (m and m["status"] == "approved")):
            raise E(403, "Somente participantes aprovados")
        if e["status"] in ("cancelled",):
            raise E(409, "Evento cancelado")
        rate(u["id"], "evmsg%d" % e["id"], 30, 60)
        kind = "question" if b.get("kind") == "question" else "chat"
        cur = c.execute("INSERT INTO event_messages(event_id,user_id,kind,body,created) VALUES(?,?,?,?,?)", (e["id"], u["id"], kind, lim(b.get("body"), 600, "Mensagem", True), time.time()))
        c.commit()
        return {"id": cur.lastrowid}

    def r_ev_attendance(r, eid):
        H.need(r)
        c, u = r.conn, r.user
        e = visible_event(c, u, int_id(eid))
        if not manager(c, u, e):
            raise E(403, "Somente o organizador")
        rows = c.execute("SELECT * FROM event_members WHERE event_id=? AND status='approved' ORDER BY requested", (e["id"],)).fetchall()
        return {"event": e["title"], "attendance": [{"user": x["user_id"], "name": name_of(c, x["user_id"]), "role": x["role"], "joined": bool(x["first_join"]), "first_join": x["first_join"], "minutes": round(x["minutes"] or 0, 2)} for x in rows]}

    # ------------------------------------------------------------------ notificações
    def r_notifs(r):
        H.need(r)
        c, u = r.conn, r.user
        after, unread = r.q.get("after", ["0"])[0], r.q.get("unread", [""])[0] == "1"
        sql = "SELECT * FROM notifications WHERE user_id=? AND id>?" + (" AND read=0" if unread else "") + " ORDER BY id DESC LIMIT 60"
        rows = c.execute(sql, (u["id"], int(after) if after.isdigit() else 0)).fetchall()
        return {"items": [{"id": x["id"], "kind": x["kind"], "title": x["title"], "body": x["body"], "link": x["link"], "read": bool(x["read"]), "created": x["created"]} for x in rows],
                "unread": c.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND read=0", (u["id"],)).fetchone()[0]}

    def r_notifs_read(r):
        H.need(r)
        b, c, u = r.json(), r.conn, r.user
        if b.get("all"):
            c.execute("UPDATE notifications SET read=1 WHERE user_id=?", (u["id"],))
        else:
            for i in (b.get("ids") or [])[:200]:
                c.execute("UPDATE notifications SET read=1 WHERE id=? AND user_id=?", (int_id(i), u["id"]))
        c.commit()
        return {"unread": c.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND read=0", (u["id"],)).fetchone()[0]}

    # ------------------------------------------------------------------ administração: integrações e moderação
    def integrations_view(c):
        S, M = H.secrets, H.mailer
        q = lambda st: c.execute("SELECT COUNT(*) FROM mail_queue WHERE status=?", (st,)).fetchone()[0]
        return {"secrets": S.view(), "ai": H.ai.status(), "mail": {"configured": M.configured(), "servers": [{"label": s["label"], "host": "%s:%d" % (s["host"], s["port"]), "secure": s["secure"], "auth": bool(s["user"])} for s in M.servers()],
                                                                    "sender": M.sender(), "queue": {"pending": q("pending"), "sent": q("sent"), "failed": q("failed")}, "imap": bool(S.get("IMAP_HOST"))},
                "video": {"providers": H.video.providers(), "agora": H.video.agora_ready(), "jitsi": S.get("JITSI_DOMAIN") or "meet.jit.si"}}

    def r_integ_get(r):
        H.need(r, "adm")
        return integrations_view(r.conn)

    def r_integ_put(r):
        H.need(r, "adm")
        b = r.json()
        vals = b.get("values") or {}
        if not isinstance(vals, dict):
            raise E(400, "Formato inválido")
        try:
            changed = H.secrets.set_many({k: v for k, v in vals.items() if isinstance(v, str)})
        except ValueError as e:
            raise E(400, str(e))
        H.after_secrets_changed()
        H.log_event(r.conn, r.user["id"], "integrações", "", "alterado: " + ", ".join(changed)[:300])
        r.conn.commit()
        return integrations_view(r.conn)

    def r_integ_import(r):
        H.need(r, "adm")
        text = str(r.json().get("text", ""))[:20000]
        names = H.secrets.import_text(text)
        H.after_secrets_changed()
        H.log_event(r.conn, r.user["id"], "integrações", "", "importado (.env): " + ", ".join(names)[:300])
        r.conn.commit()
        return {"imported": names, "view": integrations_view(r.conn)}

    def r_integ_test(r):
        H.need(r, "adm")
        b = r.json()
        target, out = b.get("target", "all"), {}
        if target in ("ai", "all"):
            out["ai"] = H.ai.test_all()
        if target in ("mail", "all"):
            out["mail"] = H.mailer.test_smtp()
            to = str(b.get("to", "")).strip()
            if to:
                if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", to):
                    raise E(400, "E-mail de destino inválido")
                try:
                    res = H.mailer.send(to, "[QXMind] E-mail de teste", "Se você recebeu esta mensagem, o envio de e-mails da plataforma está funcionando.")
                    out["mail_send"] = {"ok": True, "to": to, "server": res["server"]}
                except Exception as e:  # noqa: BLE001
                    out["mail_send"] = {"ok": False, "to": to, "detail": H.secrets.scrub(e)[:300]}
        if target in ("imap", "all"):
            out["imap"] = H.mailer.test_imap()
        if target in ("video", "all"):
            out["video"] = H.video.test()
        H.log_event(r.conn, r.user["id"], "integrações", "", "teste: %s" % target)
        r.conn.commit()
        return out

    def r_reports(r):
        H.need(r, "adm")
        c = r.conn
        rows = c.execute("SELECT * FROM reports WHERE status='open' ORDER BY id DESC LIMIT 100").fetchall()
        out = []
        for x in rows:
            p = c.execute("SELECT id,title,body,user_id,deleted FROM posts WHERE id=?", (x["post_id"],)).fetchone()
            out.append({"id": x["id"], "reason": x["reason"], "created": x["created"], "reporter": name_of(c, x["user_id"]), "post": ({"id": p["id"], "title": p["title"], "body": p["body"][:300], "author": name_of(c, p["user_id"]), "deleted": bool(p["deleted"])} if p else None)})
        return {"reports": out}

    def r_report_act(r, rid):
        H.need(r, "adm")
        b, c = r.json(), r.conn
        x = c.execute("SELECT * FROM reports WHERE id=?", (int_id(rid),)).fetchone()
        if not x:
            raise E(404, "Denúncia não encontrada")
        if b.get("action") == "remove" and x["post_id"]:
            c.execute("UPDATE posts SET deleted=1 WHERE id=?", (x["post_id"],))
        elif b.get("action") != "dismiss":
            raise E(400, "Ação inválida")
        c.execute("UPDATE reports SET status=? WHERE id=?", ("removed" if b["action"] == "remove" else "dismissed", x["id"]))
        H.log_event(c, r.user["id"], "moderação", str(x["id"]), b["action"])
        c.commit()
        return {"ok": True}

    routes = [
        ("GET", r"/api/social/events", r_events, True), ("POST", r"/api/social/events", r_event_create, True), ("GET", r"/api/social/events/(\d+)", r_event_get, True), ("PUT", r"/api/social/events/(\d+)", r_event_put, True),
        ("POST", r"/api/social/events/(\d+)/cancel", r_event_cancel, True), ("POST", r"/api/social/events/(\d+)/status", r_event_status, True), ("POST", r"/api/social/events/(\d+)/register", r_event_register, True),
        ("DELETE", r"/api/social/events/(\d+)/register", r_event_unregister, True), ("POST", r"/api/social/events/(\d+)/members/(\d+)", r_event_member, True), ("POST", r"/api/social/events/(\d+)/invite", r_event_invite, True),
        ("POST", r"/api/social/events/(\d+)/join", r_event_join, True), ("POST", r"/api/social/events/(\d+)/presence", r_event_presence, True), ("GET", r"/api/social/events/(\d+)/messages", r_ev_msgs, True),
        ("POST", r"/api/social/events/(\d+)/messages", r_ev_msg_post, True), ("GET", r"/api/social/events/(\d+)/attendance", r_ev_attendance, True),
        ("GET", r"/api/social/notifications", r_notifs, True), ("POST", r"/api/social/notifications/read", r_notifs_read, True),
        ("GET", r"/api/admin/integrations", r_integ_get, True), ("PUT", r"/api/admin/integrations", r_integ_put, True), ("POST", r"/api/admin/integrations/import", r_integ_import, True), ("POST", r"/api/admin/integrations/test", r_integ_test, True),
        ("GET", r"/api/admin/social/reports", r_reports, True), ("POST", r"/api/admin/social/reports/(\d+)", r_report_act, True)]

    def loop():
        """Rotina de fundo (a cada 60 s): envia e-mails da fila, dispara lembretes de eventos e encerra eventos esquecidos."""
        tick = float(os.environ.get("VSI_SOCIAL_TICK", "60"))   # (testes usam 1 s)
        last_sweep = 0
        while True:
            time.sleep(tick)
            if time.time() - last_sweep > 3600:
                last_sweep = time.time()
                try:
                    X["sweep"]()
                except Exception:  # noqa: BLE001
                    pass
            try:
                c = H.db()
                try:
                    if H.mailer.configured():
                        H.mailer.flush(c)
                    t = time.time()
                    for e in c.execute("SELECT * FROM social_events WHERE status IN ('scheduled','live')").fetchall():
                        if t > e["ends"] + 7200:
                            c.execute("UPDATE social_events SET status='ended' WHERE id=?", (e["id"],))
                            continue
                        left = e["starts"] - t
                        kind = "r0" if -600 <= left <= 600 else "r1" if 600 < left <= 3600 else "r24" if 3600 < left <= 86400 else None
                        if not kind:
                            continue
                        for m in c.execute("SELECT user_id FROM event_members WHERE event_id=? AND status='approved'", (e["id"],)).fetchall():
                            if c.execute("SELECT 1 FROM event_reminders WHERE event_id=? AND user_id=? AND kind=?", (e["id"], m["user_id"], kind)).fetchone():
                                continue
                            c.execute("INSERT INTO event_reminders(event_id,user_id,kind) VALUES(?,?,?)", (e["id"], m["user_id"], kind))
                            if kind == "r0":
                                notify(c, m["user_id"], "event_starting", "Começando agora: %s" % e["title"][:80], "Entre na sala pela página do evento.", "/static/learn.html#/events/%d" % e["id"])
                            else:
                                notify(c, m["user_id"], "event_reminder", "%s: %s" % ("Amanhã" if kind == "r24" else "Em 1 hora", e["title"][:80]), "Início: %s" % fmt(e["starts"]), "/static/learn.html#/events/%d" % e["id"])
                    c.commit()
                finally:
                    c.close()
            except Exception:  # noqa: BLE001
                pass
    X["tick"] = None
    return routes, loop


def build(H):
    """Monta todas as rotas do módulo social. Retorna (rotas, laço_de_fundo)."""
    r1, X = _part1(H)
    r2 = _part2(X)
    r3, loop = _part3(X)
    r5, X["game"] = vsi_game.build(X)
    r4, X["sweep"] = vsi_studio.build(X)
    return r1 + r2 + r3 + r4 + r5, loop
