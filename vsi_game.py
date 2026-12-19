#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QXMIND — gamificação baseada em validação
=========================================
Cada ponto e cada medalha tem um DESCRITIVO (o que precisa acontecer) e um VALIDADOR (quem confirma):
  sistema   — o servidor registrou o fato (selo conferido, presença em evento, dias de uso)
  pares     — outra pessoa confirmou (resposta aceita, pedido de material atendido)
  professor — um professor avaliou a evidência com uma rubrica (competências)
  estudo    — atividade do próprio usuário no navegador (vídeos, simulador, mapas, cards): vale pouco e tem teto
Os pontos são recalculados a partir do banco: se o fato deixa de existir (resposta excluída, selo revogado), o ponto sai.
Pontos e medalhas reconhecem estudo e colaboração na plataforma; NÃO são certificação profissional.
"""
import json, os, re, threading, time

SCHEMA = """
CREATE TABLE IF NOT EXISTS game_xp(user_id INTEGER NOT NULL, key TEXT NOT NULL, kind TEXT NOT NULL, pts INTEGER NOT NULL, ts REAL NOT NULL, PRIMARY KEY(user_id,key));
CREATE INDEX IF NOT EXISTS ix_game_ts ON game_xp(ts);
CREATE TABLE IF NOT EXISTS game_state(user_id INTEGER PRIMARY KEY, medals TEXT DEFAULT '{}', hidden INTEGER DEFAULT 0, level INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS game_validations(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, comp TEXT NOT NULL, evidence TEXT NOT NULL, link TEXT DEFAULT '', status TEXT DEFAULT 'pending', checks TEXT DEFAULT '[]', reply TEXT DEFAULT '', by_user INTEGER, created REAL, decided REAL);
"""
# tipo: (pontos, teto de itens que contam, validador, descritivo)
RULES = {
    "comp": (150, 99, "professor", "Competência validada por um professor, com todos os critérios da rubrica cumpridos"),
    "seal": (80, 99, "sistema", "Vídeo seu publicado com selo de autenticidade conferido pelo servidor"),
    "host": (60, 99, "sistema", "Evento seu realizado com pelo menos 2 participantes por 10 minutos ou mais"),
    "answer": (40, 99, "pares", "Resposta sua aceita por quem fez a pergunta"),
    "event": (30, 99, "sistema", "Presença registrada de 10 minutos ou mais em um evento"),
    "give": (25, 99, "pares", "Pedido de material de um colega atendido por você"),
    "quest": (20, 999, "sistema", "Missão semanal concluída"),
    "sim": (30, 20, "estudo", "Cenário do simulador concluído com 70% ou mais"),
    "map": (15, 10, "estudo", "Mapa de complicações com 6 cartas ou mais"),
    "video": (10, 60, "estudo", "Vídeo assistido até 90% ou mais"),
    "cards": (10, 50, "estudo", "A cada 10 revisões de cards"),
    "day": (5, 366, "sistema", "Dia de estudo com 5 minutos ou mais na plataforma"),
}
LEVELS = [(0, "Aprendiz"), (150, "Praticante"), (500, "Colaborador"), (1200, "Mentor"), (2500, "Referência")]
# id: (nome, figura, métrica, meta, validador, descritivo)
MEDALS = [
    ("selo1", "Autêntico", "shield", "seal", 1, "sistema", "Publicou 1 vídeo com selo conferido"),
    ("selo5", "Acervo certificado", "film", "seal", 5, "sistema", "Publicou 5 vídeos com selo conferido"),
    ("ajuda1", "Primeira ajuda", "chat", "answer", 1, "pares", "Teve 1 resposta aceita por um colega"),
    ("ajuda10", "Voz de confiança", "star", "answer", 10, "pares", "Teve 10 respostas aceitas por colegas"),
    ("doa3", "Biblioteca aberta", "book", "give", 3, "pares", "Atendeu 3 pedidos de material"),
    ("pres1", "Na sala", "ev_webinar", "event", 1, "sistema", "Participou de 1 evento por 10 minutos ou mais"),
    ("pres5", "Presença constante", "cal", "event", 5, "sistema", "Participou de 5 eventos por 10 minutos ou mais"),
    ("anfi1", "Anfitrião", "ev_conferencia", "host", 1, "sistema", "Realizou 1 evento com 2 participantes ou mais"),
    ("sim4", "Sangue-frio", "sim", "sim", 4, "estudo", "Concluiu 4 cenários do simulador com 70% ou mais"),
    ("simp", "Resgate perfeito", "target", "perfect", 1, "estudo", "Concluiu um cenário com 85% ou mais: todas as respostas certas e rápidas"),
    ("mapa3", "Cartógrafo", "map", "map", 3, "estudo", "Montou 3 mapas de complicações com 6 cartas ou mais"),
    ("vid10", "Olhar treinado", "eye", "video", 10, "estudo", "Assistiu 10 vídeos até 90% ou mais"),
    ("card50", "Memória ativa", "brain", "reps", 50, "estudo", "Fez 50 revisões de cards"),
    ("seq7", "Semana inteira", "clock", "streak", 7, "sistema", "Estudou 7 dias seguidos"),
    ("seq30", "Mês de disciplina", "trophy", "streak", 30, "sistema", "Estudou 30 dias seguidos"),
    ("comp1", "Competência validada", "check", "comp", 1, "professor", "Teve 1 competência validada por um professor"),
    ("comp5", "Formação completa", "ev_treinamento", "comp", 5, "professor", "Teve as 5 competências validadas por professores"),
]
COMPS = [
    ("planejamento", "Planejamento e posicionamento", "bed", ["Justifica a via de acesso a partir do alvo e dos exames", "Descreve posicionamento, fixação e pontos de proteção", "Lista o plano alternativo se a via não for suficiente"]),
    ("anatomia", "Anatomia aplicada", "brain", ["Identifica as estruturas de referência na ordem em que aparecem", "Aponta as estruturas em risco em cada etapa", "Relaciona variações anatômicas à mudança de conduta"]),
    ("complicacoes", "Reconhecimento e resgate de complicações", "alert", ["Reconhece os sinais precoces da complicação escolhida", "Ordena os passos de resgate e justifica a prioridade", "Indica quando pedir ajuda ou interromper"]),
    ("comunicacao", "Comunicação com a equipe", "call", ["Anuncia as etapas críticas antes de executá-las", "Faz pedidos claros, dirigidos e confirmados", "Registra a discussão após o procedimento"]),
    ("registro", "Registro ético e autenticidade", "shield", ["Confirma consentimento e remove dados que identifiquem o paciente", "Documenta etapas e intercorrências sem omitir problemas", "Publica com selo de autenticidade verificável"]),
]
QUESTS = [("dias", "Estudar em 3 dias da semana", "clock", ("day",), 3), ("videos", "Concluir 2 vídeos novos", "eye", ("video",), 2), ("colab", "Fazer 1 contribuição confirmada (resposta, material, evento ou selo)", "star", ("answer", "give", "event", "host", "seal", "comp"), 1)]
DEMO_VID = re.compile(r"^v([1-9]|1\d|2\d)$")


def build(X):
    E, H, int_id, notify = X["E"], X["H"], X["int_id"], X["notify"]
    name_of, rate, is_admin, lim = X["name_of"], X["rate"], X["is_admin"], X["lim"]
    LOCK, LAST = threading.Lock(), {}
    cfgp = os.path.join(H.DATA, "game.json")

    def cfg():
        try:
            c = json.load(open(cfgp, encoding="utf-8"))
        except (OSError, ValueError):
            c = {}
        return {"enabled": c.get("enabled", True) is not False, "ranking": c.get("ranking", True) is not False, "points": {k: int(c.get("points", {}).get(k, v[0])) for k, v in RULES.items()}}

    def is_prof(u):
        return is_admin(u) or H.learn_role(u) in ("admin", "prof")

    def facts(c, uid):
        """Tudo o que o banco comprova sobre a pessoa: {tipo: [chaves]} e métricas auxiliares."""
        f, extra = {k: [] for k in RULES}, {"perfect": 0, "reps": 0}
        one = lambda q, *a: [r[0] for r in c.execute(q, a).fetchall()]
        row = c.execute("SELECT data FROM learn_state WHERE scope='shared' AND owner=0").fetchone()
        custom = json.loads(row["data"]).get("custom", []) if row else []
        f["seal"] = [v["id"] for v in custom if v.get("owner") == "s%d" % uid and v.get("seal") == "valid" and (v.get("sealInfo") or {}).get("verified") is True]
        f["answer"] = one("SELECT x.id FROM posts p JOIN comments x ON x.id=p.accepted_comment WHERE x.user_id=? AND p.user_id<>x.user_id AND p.deleted=0 AND x.deleted=0", uid)
        f["give"] = one("SELECT MIN(id) FROM mat_requests WHERE to_user=? AND from_user<>to_user AND status='fulfilled' GROUP BY from_user,answer_material", uid)
        f["event"] = one("SELECT m.event_id FROM event_members m JOIN social_events e ON e.id=m.event_id WHERE m.user_id=? AND e.host<>m.user_id AND m.minutes>=10", uid)
        f["host"] = one("SELECT e.id FROM social_events e JOIN event_members m ON m.event_id=e.id WHERE e.host=? AND m.user_id<>e.host AND m.minutes>=10 GROUP BY e.id HAVING COUNT(*)>=2", uid)
        f["comp"] = one("SELECT DISTINCT comp FROM game_validations WHERE user_id=? AND status='approved'", uid)
        f["day"] = one("SELECT day FROM usage_daily WHERE user_id=? AND seconds>=300 ORDER BY day", uid)
        extra["reps"] = int(c.execute("SELECT COALESCE(SUM(reps),0) FROM cards WHERE user_id=?", (uid,)).fetchone()[0])
        f["cards"] = list(range(1, extra["reps"] // 10 + 1))
        row = c.execute("SELECT data FROM learn_state WHERE scope='user' AND owner=?", (uid,)).fetchone()
        try:
            d = json.loads(row["data"]) if row else {}
        except ValueError:
            d = {}
        ids, num = {v["id"] for v in custom}, lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else 0
        sub = lambda k: d.get(k) if isinstance(d.get(k), dict) else {}
        f["video"] = [k for k, v in sub("prog").items() if num(v) >= .9 and (k in ids or DEMO_VID.match(str(k)))]
        pct = {k: num(v) / float(SIM_MAX[k]) for k, v in sub("sim").items() if k in SIM_MAX}
        f["sim"], extra["perfect"] = [k for k, v in pct.items() if v >= .7], sum(1 for v in pct.values() if v >= .85)
        f["map"] = [k for k, v in sub("maps").items() if isinstance(v, dict) and isinstance(v.get("nodes"), list) and len(v["nodes"]) >= 7]
        return f, extra

    def week(t=None):
        g = time.gmtime(t or time.time())
        mon = int(time.time() // 86400 - g.tm_wday) * 86400
        return mon, time.strftime("%G-S%V", g)

    def streak(days):
        s, k = set(days), 0
        t = int(time.time() // 86400)
        iso = lambda n: time.strftime("%Y-%m-%d", time.gmtime(n * 86400))
        if iso(t) not in s:
            t -= 1   # o dia de hoje ainda pode ser cumprido
        while iso(t) in s:
            k, t = k + 1, t - 1
        return k

    def level(xp):
        n = max(i for i, (m, _) in enumerate(LEVELS) if xp >= m)
        nx = LEVELS[n + 1][0] if n + 1 < len(LEVELS) else None
        return {"n": n + 1, "name": LEVELS[n][1], "from": LEVELS[n][0], "next": nx}

    def sync(c, uid):
        """Recalcula os pontos a partir dos fatos. Retorna o retrato atual."""
        with LOCK:
            pts, (f, extra) = cfg()["points"], facts(c, uid)
            now, (mon, wk) = time.time(), week()
            st = c.execute("SELECT * FROM game_state WHERE user_id=?", (uid,)).fetchone()
            first = st is None
            have = {r["key"]: r for r in c.execute("SELECT * FROM game_xp WHERE user_id=?", (uid,)).fetchall()}
            want = {"%s:%s" % (k, x): k for k, xs in f.items() if k != "quest" for x in xs[:RULES[k][1]]}
            for key, k in want.items():
                if key not in have:   # no primeiro cálculo, o histórico entra como antigo (não distorce o ranking da semana)
                    c.execute("INSERT INTO game_xp(user_id,key,kind,pts,ts) VALUES(?,?,?,?,?)", (uid, key, k, pts[k], 1 if first else now))
                elif have[key]["pts"] != pts[k]:
                    c.execute("UPDATE game_xp SET pts=? WHERE user_id=? AND key=?", (pts[k], uid, key))
            for key, r in have.items():
                if r["kind"] != "quest" and key not in want:
                    c.execute("DELETE FROM game_xp WHERE user_id=? AND key=?", (uid, key))
            quests = []
            for qid, label, art, kinds, goal in QUESTS:
                n = c.execute("SELECT COUNT(*) FROM game_xp WHERE user_id=? AND ts>=? AND kind IN (%s)" % ",".join("?" * len(kinds)), (uid, mon) + kinds).fetchone()[0]
                if n >= goal:
                    c.execute("INSERT OR IGNORE INTO game_xp(user_id,key,kind,pts,ts) VALUES(?,?,?,?,?)", (uid, "quest:%s:%s" % (wk, qid), "quest", pts["quest"], now))
                quests.append({"id": qid, "label": label, "art": art, "n": min(n, goal), "goal": goal, "pts": pts["quest"]})
            m = {k: len(v) for k, v in f.items()}
            m.update(extra, streak=streak(f["day"]))
            old = json.loads(st["medals"] or "{}") if st else {}
            new = {i: old.get(i, now) for i, _n, _a, metric, goal, _v, _d in MEDALS if m[metric] >= goal or (metric == "streak" and i in old)}
            xp = int(c.execute("SELECT COALESCE(SUM(pts),0) FROM game_xp WHERE user_id=?", (uid,)).fetchone()[0])
            lv = level(xp)
            c.execute("INSERT INTO game_state(user_id,medals,level) VALUES(?,?,?) ON CONFLICT(user_id) DO UPDATE SET medals=excluded.medals,level=excluded.level", (uid, json.dumps(new), lv["n"]))
            if not first:
                for i, n, _a, _m, _g, _v, desc in MEDALS:
                    if i in new and i not in old:
                        notify(c, uid, "medal", "Nova medalha: " + n, desc + ".", "/static/learn.html#/game")
                if lv["n"] > (st["level"] or 1):
                    notify(c, uid, "medal", "Você chegou ao nível %d: %s" % (lv["n"], lv["name"]), "", "/static/learn.html#/game")
            c.commit()
            return {"xp": xp, "level": lv, "streak": m["streak"], "metrics": m, "medals": new, "quests": quests, "hidden": bool(st["hidden"]) if st else False}

    def maybe(c, uid):
        """Chamado pela presença (a cada ~30 s): no máximo uma recontagem por minuto por pessoa."""
        if cfg()["enabled"] and time.time() - LAST.get(uid, 0) > 60:
            LAST[uid] = time.time()
            sync(c, uid)

    def need_on(r):
        H.need(r)
        if not cfg()["enabled"]:
            raise E(404, "A gamificação está desligada nesta plataforma")

    def val_pub(c, v):
        return {"id": v["id"], "comp": v["comp"], "evidence": v["evidence"], "link": v["link"], "status": v["status"], "checks": json.loads(v["checks"] or "[]"), "reply": v["reply"], "created": v["created"], "user": {"id": v["user_id"], "name": name_of(c, v["user_id"])}, "by": name_of(c, v["by_user"]) if v["by_user"] else None}

    def r_me(r):
        need_on(r)
        c, uid, cf = r.conn, r.user["id"], cfg()
        s = sync(c, uid)
        mine = {}
        for v in c.execute("SELECT * FROM game_validations WHERE user_id=? ORDER BY id", (uid,)).fetchall():
            if not (mine.get(v["comp"]) and mine[v["comp"]]["status"] == "approved"):
                mine[v["comp"]] = val_pub(c, v)
        s["medals"] = [{"id": i, "name": n, "art": a, "n": min(s["metrics"][mt], g), "goal": g, "validator": v, "desc": d, "when": s["medals"].get(i)} for i, n, a, mt, g, v, d in MEDALS]
        s["comps"] = [{"id": i, "name": n, "art": a, "rubric": ru, "mine": mine.get(i)} for i, n, a, ru in COMPS]
        s["rules"] = [{"id": k, "pts": cf["points"][k], "max": v[1], "validator": v[2], "desc": v[3]} for k, v in RULES.items()]
        s["levels"] = [{"from": a, "name": b} for a, b in LEVELS]
        s["ranking_on"], s["can_validate"], s["is_admin"] = cf["ranking"], is_prof(r.user), is_admin(r.user)
        s["pending"] = c.execute("SELECT COUNT(*) FROM game_validations WHERE status='pending' AND user_id<>?", (uid,)).fetchone()[0] if s["can_validate"] else 0
        s["recent"] = [{"kind": x["kind"], "pts": x["pts"], "ts": x["ts"]} for x in c.execute("SELECT * FROM game_xp WHERE user_id=? AND ts>1 ORDER BY ts DESC LIMIT 8", (uid,)).fetchall()]
        return s

    def r_rank(r):
        need_on(r)
        c, me = r.conn, r.user["id"]
        if not cfg()["ranking"]:
            return {"rows": []}
        since = week()[0] if r.q.get("period", ["week"])[0] == "week" else 0
        rows = c.execute("SELECT u.id,u.name,SUM(g.pts) xp,COALESCE(s.level,1) level FROM game_xp g JOIN users u ON u.id=g.user_id LEFT JOIN game_state s ON s.user_id=u.id WHERE u.active=1 AND g.ts>=? AND COALESCE(s.hidden,0)=0 GROUP BY u.id ORDER BY xp DESC,u.id", (since,)).fetchall()
        net, out = r.q.get("scope", ["all"])[0] == "network", []
        for x in rows:
            if x["id"] != me and (X["blocked"](c, me, x["id"]) or (net and not X["connected"](c, me, x["id"]))):
                continue
            out.append({"pos": len(out) + 1, "id": x["id"], "name": x["name"], "xp": x["xp"], "level": x["level"], "me": x["id"] == me})
        return {"rows": [x for x in out if x["pos"] <= 20 or x["me"]]}

    def r_user(r, uid):
        need_on(r)
        uid = int_id(uid)
        c = r.conn
        s = c.execute("SELECT s.* FROM game_state s JOIN users u ON u.id=s.user_id WHERE s.user_id=? AND u.active=1", (uid,)).fetchone()
        if not s or (s["hidden"] and uid != r.user["id"]) or X["blocked"](c, r.user["id"], uid):
            return {"visible": False}
        got = json.loads(s["medals"] or "{}")
        return {"visible": True, "level": s["level"], "level_name": LEVELS[s["level"] - 1][1], "medals": [{"name": n, "art": a, "desc": d, "validator": v} for i, n, a, _m, _g, v, d in MEDALS if i in got],
                "comps": [n for i, n, _a, _r in COMPS if c.execute("SELECT 1 FROM game_validations WHERE user_id=? AND comp=? AND status='approved'", (uid, i)).fetchone()]}

    def r_prefs(r):
        need_on(r)
        c = r.conn
        sync(c, r.user["id"])
        c.execute("UPDATE game_state SET hidden=? WHERE user_id=?", (1 if r.json().get("hidden") else 0, r.user["id"]))
        c.commit()
        return {"ok": True}

    def r_val_new(r):
        need_on(r)
        c, uid, b = r.conn, r.user["id"], r.json()
        comp = next((x for x in COMPS if x[0] == b.get("comp")), None)
        if not comp:
            raise E(400, "Competência inválida")
        ev = lim(b.get("evidence"), 3000, "Evidência", True)
        if len(ev) < 40:
            raise E(400, "Descreva a evidência com mais detalhe (40 caracteres ou mais), citando cada critério")
        link = lim(b.get("link"), 200, "Link")
        if link and not re.match(r"^#/(watch|map|events|community|materials)[/\w?=.-]*$", link):
            raise E(400, "Use um link de dentro da plataforma, por exemplo #/watch/v2")
        if c.execute("SELECT 1 FROM game_validations WHERE user_id=? AND comp=? AND status IN ('pending','approved')", (uid, comp[0])).fetchone():
            raise E(409, "Esta competência já está em avaliação ou já foi validada")
        rate(uid, "gameval", 10, 86400)
        cur = c.execute("INSERT INTO game_validations(user_id,comp,evidence,link,created) VALUES(?,?,?,?,?)", (uid, comp[0], ev, link, time.time()))
        for u in c.execute("SELECT * FROM users WHERE active=1 AND id<>?", (uid,)).fetchall():
            if H.learn_role(u) == "prof" or is_admin(u):
                notify(c, u["id"], "validation_new", "%s pediu validação: %s" % (r.user["name"], comp[1]), ev[:200], "/static/learn.html#/game", actor=uid)
        c.commit()
        return {"id": cur.lastrowid}

    def r_val_list(r):
        need_on(r)
        if not is_prof(r.user):
            raise E(403, "Só professores e administradores avaliam")
        return {"items": [val_pub(r.conn, v) for v in r.conn.execute("SELECT * FROM game_validations WHERE status='pending' AND user_id<>? ORDER BY id LIMIT 100", (r.user["id"],)).fetchall()], "comps": [{"id": i, "name": n, "art": a, "rubric": ru} for i, n, a, ru in COMPS]}

    def r_val_do(r, vid):
        need_on(r)
        c, b = r.conn, r.json()
        if not is_prof(r.user):
            raise E(403, "Só professores e administradores avaliam")
        v = c.execute("SELECT * FROM game_validations WHERE id=?", (int_id(vid),)).fetchone()
        if not v:
            raise E(404, "Pedido não encontrado")
        if v["user_id"] == r.user["id"]:
            raise E(403, "Ninguém valida a própria competência")
        comp = next(x for x in COMPS if x[0] == v["comp"])
        ck = [x is True for x in (b.get("checks") if isinstance(b.get("checks"), list) else [])][:len(comp[3])]
        ok = b.get("approve") is True
        reply = lim(b.get("reply"), 1000, "Comentário")
        if ok and (len(ck) != len(comp[3]) or not all(ck)):
            raise E(400, "Para validar, confirme todos os critérios da rubrica")
        if not ok and not reply:
            raise E(400, "Explique o que falta, para orientar o próximo envio")
        cur = c.execute("UPDATE game_validations SET status=?,checks=?,reply=?,by_user=?,decided=? WHERE id=? AND status='pending'", ("approved" if ok else "declined", json.dumps(ck), reply, r.user["id"], time.time(), v["id"]))
        if not cur.rowcount:
            raise E(409, "Este pedido já foi avaliado")
        notify(c, v["user_id"], "validation_done", ("Competência validada: " if ok else "Validação com pendências: ") + comp[1], reply, "/static/learn.html#/game", actor=r.user["id"])
        H.log_event(c, r.user["id"], "validação", str(v["id"]), "%s: %s" % (comp[0], "aprovada" if ok else "devolvida"))
        c.commit()
        sync(c, v["user_id"])
        return {"ok": True}

    def r_cfg(r):
        H.need(r)
        if not is_admin(r.user):
            raise E(403, "Só administradores")
        b, cf = r.json(), cfg()
        for k, v in (b.get("points") or {}).items():
            if k in RULES and isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 500:
                cf["points"][k] = v
            else:
                raise E(400, "Cada regra vale de 0 a 500 pontos")
        for k in ("enabled", "ranking"):
            if isinstance(b.get(k), bool):
                cf[k] = b[k]
        tmp = cfgp + ".tmp"
        json.dump(cf, open(tmp, "w", encoding="utf-8"))
        os.replace(tmp, cfgp)
        H.log_event(r.conn, r.user["id"], "gamificação", "", "regras alteradas")
        r.conn.commit()
        return cf

    g = r"/api/social/game"
    return [("GET", g, r_me, True), ("GET", g + "/ranking", r_rank, True), ("GET", g + r"/user/(\d+)", r_user, True), ("PUT", g + "/prefs", r_prefs, True), ("PUT", g + "/config", r_cfg, True),
            ("GET", g + "/validations", r_val_list, True), ("POST", g + "/validations", r_val_new, True), ("POST", g + r"/validations/(\d+)", r_val_do, True)], maybe


# pontuação máxima de cada cenário do simulador (150 por etapa; ver SCEN em qxmind_src/data.js)
SIM_MAX = {"s1": 450, "s2": 450, "s3": 300, "s4": 300}
