#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VSI STUDIO — apoio visual e automação: avatares, ilustrações de eventos, prévia de documentos, presença e transcrição automática
===============================================================================================================================
* Avatares: o visual 3D é desenhado no navegador; aqui fica só a escolha (ou a ilustração gerada por IA, se a pessoa pedir). Nenhuma foto é enviada ao servidor.
* Eventos: imagem enviada → logomarca da página indicada → ilustração por IA → ícone 3D (navegador). Cada etapa é opcional.
* Busca de logomarca: só http(s), só IP público (checado e fixado na conexão, também a cada redirecionamento), tamanho e tipo limitados.
* Prévia: lê o texto de .docx/.pptx/.xlsx sem executar nem interpretar XML externo, com limites de tamanho.
* Transcrição: só começa com autorização explícita de quem envia (o áudio vai para o provedor de IA). Gemini → OpenAI.
Só biblioteca padrão.
"""
import base64, html, http.client, ipaddress, json, os, re, shutil, socket, ssl, subprocess, tempfile, threading, time, urllib.error, urllib.request, uuid, zipfile
from urllib.parse import quote, urljoin, urlsplit

from vsi_ai import AIError, _post, extract_json

SCHEMA = """
CREATE TABLE IF NOT EXISTS learn_drafts(fid TEXT PRIMARY KEY, created REAL NOT NULL);
"""
STYLE = "3D low-poly model, vibrant colors, clean topology, isolated on white background, Pixar style"
LOOK = {"skin": 8, "hair": 8, "shirt": 8, "iris": 4}
STYLES = ("short", "side", "bun", "long", "curly", "cap", "pony", "hijab", "bald")
ACCS = ("", "glasses", "beard", "steth")
GROUPS = {"materiais": ("material_request", "request_response"), "rede": ("connection_request", "connection_accepted"), "comunidade": ("post_comment", "post_answered", "report_new"),
          "eventos": ("event_invite", "event_requested", "event_approved", "event_declined", "event_waitlist", "event_reminder", "event_starting", "event_cancelled"), "conquistas": ("medal", "validation_new", "validation_done"), "sistema": ("system",)}


def migrate(conn):
    for tbl, add in (("profiles", {"avatar": "TEXT DEFAULT ''"}), ("social_events", {"image": "TEXT DEFAULT ''", "image_src": "TEXT DEFAULT ''"})):
        have = [r[1] for r in conn.execute("PRAGMA table_info(%s)" % tbl)]
        for name, ddl in add.items():
            if have and name not in have:
                conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (tbl, name, ddl))


# ------------------------------------------------------------------ imagens
def image_ext(b):
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if b[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return ".webp"
    if b[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    return None


def paint(router, prompt, timeout=70):
    """Gera uma imagem com a mesma ordem de contingência do texto (o Claude não gera imagem e é pulado). Retorna (bytes, provedor)."""
    st, errs = router.store, []
    for name in router.order():
        p = router.providers[name]
        for cred in p.credentials():
            try:
                if name == "gemini":
                    base = (st.get("GEMINI_BASE_URL") or "https://generativelanguage.googleapis.com").rstrip("/")
                    j = _post("%s/v1beta/models/%s:generateContent" % (base, st.get("GEMINI_IMAGE_MODEL") or "gemini-3.1-flash-image"), {"X-goog-api-key": cred["key"]},
                              {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}}, timeout)
                    parts = ((j.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
                    data = next((base64.b64decode((x.get("inlineData") or x.get("inline_data"))["data"]) for x in parts if x.get("inlineData") or x.get("inline_data")), b"")
                elif name == "openai":
                    j = _post(cred["base"] + "/images/generations", {"Authorization": "Bearer " + cred["key"]}, {"model": st.get("OPENAI_IMAGE_MODEL") or "gpt-image-1.5", "prompt": prompt, "size": "1024x1024", "n": 1}, timeout)
                    data = base64.b64decode((j.get("data") or [{}])[0].get("b64_json") or "")
                elif name == "pollinations":
                    if "/v1" in cred["base"]:
                        url = cred["base"].rsplit("/v1", 1)[0] + "/image/" + quote(prompt, safe="") + "?model=flux&width=512&height=512"
                    else:
                        url = "https://image.pollinations.ai/prompt/" + quote(prompt, safe="") + "?width=512&height=512&nologo=true&private=true"
                    req = urllib.request.Request(url, headers=dict({"User-Agent": "qxmind/1.1"}, **({"Authorization": "Bearer " + cred["key"]} if cred["key"] else {})))
                    with urllib.request.urlopen(req, timeout=timeout) as r:
                        data = r.read(8 << 20)
                else:
                    break
                if not image_ext(data):
                    raise AIError("bad", "sem imagem")
                return data, name
            except (AIError, urllib.error.URLError, OSError, ValueError, KeyError, TypeError) as e:
                errs.append("%s: %s" % (name, getattr(e, "kind", type(e).__name__)))
    raise AIError("server" if errs else "config", "; ".join(errs) or "nenhum provedor de imagem configurado")


# ------------------------------------------------------------------ busca segura de logomarca
ALLOW_PRIVATE = [False]   # ligado só nos testes


class _PinnedHTTP(http.client.HTTPConnection):
    ip = None

    def connect(self):
        self.sock = socket.create_connection((self.ip, self.port), self.timeout)


class _PinnedHTTPS(http.client.HTTPSConnection):
    ip = None

    def connect(self):
        s = socket.create_connection((self.ip, self.port), self.timeout)
        self.sock = ssl.create_default_context().wrap_socket(s, server_hostname=self.host)


def safe_get(url, limit, timeout=8, hops=4):
    """GET somente para IP público. O IP conferido é o mesmo usado na conexão (evita troca de DNS no meio do caminho)."""
    for _ in range(hops):
        u = urlsplit(url)
        if u.scheme not in ("http", "https") or not u.hostname or u.username:
            raise ValueError("endereço inválido")
        port = u.port or (443 if u.scheme == "https" else 80)
        if port not in (80, 443) and not ALLOW_PRIVATE[0]:
            raise ValueError("porta não permitida")
        ips = {i[4][0] for i in socket.getaddrinfo(u.hostname, port, type=socket.SOCK_STREAM)}
        if not ips or (not ALLOW_PRIVATE[0] and any(not ipaddress.ip_address(i.split("%")[0]).is_global for i in ips)):
            raise ValueError("endereço interno não permitido")
        c = (_PinnedHTTPS if u.scheme == "https" else _PinnedHTTP)(u.hostname, port, timeout=timeout)
        c.ip = sorted(ips, key=lambda i: ":" in i)[0]
        try:
            c.request("GET", (u.path or "/") + ("?" + u.query if u.query else ""), headers={"User-Agent": "qxmind/1.1", "Accept": "*/*"})
            r = c.getresponse()
            if r.status in (301, 302, 303, 307, 308) and r.getheader("Location"):
                url = urljoin(url, r.getheader("Location"))
                continue
            if r.status != 200:
                raise ValueError("HTTP %d" % r.status)
            return r.read(limit + 1)[:limit], url
        finally:
            c.close()
    raise ValueError("redirecionamentos demais")


def find_logo(page):
    """Logomarca de uma página: o próprio endereço (se for imagem), apple-touch-icon, og:image ou ícone PNG."""
    body, url = safe_get(page, 2 << 20)
    if image_ext(body):
        return body
    h = body.decode("utf-8", "replace")[:400000]
    cand = []
    for tag in re.findall(r"<(?:link|meta|img)\b[^>]{0,600}>", h, re.I):
        at = {k.lower(): html.unescape(v) for k, _, v in re.findall(r"([\w:-]+)\s*=\s*([\"'])(.*?)\2", tag)}
        rel, prop = at.get("rel", "").lower(), (at.get("property") or at.get("name") or "").lower()
        if "logo" in (at.get("class", "") + at.get("alt", "") + at.get("src", "")).lower() and at.get("src"):
            cand.append((0, at["src"]))
        elif "apple-touch-icon" in rel and at.get("href"):
            cand.append((1, at["href"]))
        elif prop == "og:image" and at.get("content"):
            cand.append((2, at["content"]))
        elif "icon" in rel and at.get("href"):
            cand.append((3, at["href"]))
    for _, c in sorted(cand, key=lambda x: x[0])[:6]:
        if c.startswith("data:"):
            continue
        try:
            b, _u = safe_get(urljoin(url, c), 3 << 20)
            if image_ext(b):
                return b
        except (ValueError, OSError, http.client.HTTPException):
            continue
    return None


# ------------------------------------------------------------------ prévia de documentos
def doc_preview(path, ext):
    """Texto das primeiras páginas/slides/linhas, sem dependências."""
    if ext in (".txt", ".md", ".csv"):
        with open(path, "rb") as f:
            t = f.read(60000).decode("utf-8", "replace")
        if ext == ".csv":
            import csv
            first = t.split("\n", 1)[0]
            rows = list(csv.reader(t.splitlines()[:41], delimiter=";" if first.count(";") > first.count(",") else ","))
            return {"type": "table", "rows": [[c[:120] for c in r[:12]] for r in rows[:40]]}
        return {"type": "text", "pages": [{"title": "", "text": t[:12000]}]}
    if ext not in (".docx", ".pptx", ".xlsx"):
        return {"type": "none"}
    un = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s))
    try:
        with zipfile.ZipFile(path) as z:
            def rd(n):
                with z.open(n) as f:
                    return f.read(4 << 20).decode("utf-8", "replace")
            names = z.namelist()
            if ext == ".docx":
                paras = [un("".join(re.findall(r"<w:t(?:\s[^>]*)?>[^<]*</w:t>|<w:tab/>", p))) for p in rd("word/document.xml").split("</w:p>")[:400]]
                return {"type": "text", "pages": [{"title": "", "text": "\n".join(p for p in paras if p.strip())[:12000]}]}
            if ext == ".pptx":
                sl = sorted((n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n)), key=lambda n: int(re.findall(r"\d+", n)[-1]))[:24]
                out = []
                for n in sl:
                    ps = [un("".join(re.findall(r"<a:t>[^<]*</a:t>", p))).strip() for p in rd(n).split("</a:p>")]
                    ps = [p for p in ps if p]
                    out.append({"title": ps[0][:160] if ps else "", "text": "\n".join(ps[1:])[:1500]})
                return {"type": "slides", "pages": out}
            ss = [un(x) for x in re.findall(r"<si>(.*?)</si>", rd("xl/sharedStrings.xml"), re.S)] if "xl/sharedStrings.xml" in names else []
            sh = sorted(n for n in names if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
            rows = []
            for row in re.findall(r"<row\b.*?</row>", rd(sh[0]), re.S)[:40] if sh else []:
                r = []
                for at, v in re.findall(r"<c\b([^>]*?)(?:/>|>(.*?)</c>)", row, re.S)[:12]:
                    m = re.search(r"<v>(.*?)</v>", v or "", re.S)
                    x = m.group(1) if m else un(v or "")
                    r.append((ss[int(x)] if 't="s"' in at and x.isdigit() and int(x) < len(ss) else html.unescape(x))[:120])
                rows.append(r)
            return {"type": "table", "rows": rows}
    except (zipfile.BadZipFile, KeyError, OSError, ValueError, RuntimeError):
        return {"type": "none"}


# ------------------------------------------------------------------ transcrição
def _cut(src, dst, start, secs, rate="32k"):
    subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-nostdin", "-y", "-ss", str(start), "-t", str(secs), "-i", src, "-vn", "-ac", "1", "-ar", "16000", "-b:a", rate, dst], check=True, timeout=600, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def _stt_openai(store, cred, path):
    b, bd = open(path, "rb").read(), "m3d" + uuid.uuid4().hex
    parts = b""
    for k, v in (("model", store.get("OPENAI_STT_MODEL") or "gpt-transcribe"), ("response_format", "json")):
        parts += ("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (bd, k, v)).encode()
    parts += ("--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.mp3\"\r\nContent-Type: audio/mpeg\r\n\r\n" % bd).encode() + b + ("\r\n--%s--\r\n" % bd).encode()
    req = urllib.request.Request(cred["base"] + "/audio/transcriptions", data=parts, headers={"Authorization": "Bearer " + cred["key"], "Content-Type": "multipart/form-data; boundary=" + bd, "User-Agent": "qxmind/1.1"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return str(json.loads(r.read().decode("utf-8")).get("text", ""))
    except urllib.error.HTTPError as e:
        raise AIError("auth" if e.code in (401, 403) else "server", "HTTP %d" % e.code)
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise AIError("network", str(e))


def transcribe(router, src, dur, progress=lambda p: None):
    """[{t,text}] com o instante em segundos. Gemini devolve os tempos; a OpenAI é usada em trechos curtos (o trecho dá o tempo)."""
    st, errs = router.store, []
    ask = ("Transcreva fielmente a fala deste áudio de ensino cirúrgico, no idioma original. Não invente nem complete falas; se não houver fala, devolva a lista vazia. "
           "Responda SOMENTE com JSON: {\"lines\":[{\"t\": segundos desde o início do áudio, \"text\": frase}]}, uma entrada por frase.")
    with tempfile.TemporaryDirectory(prefix="m3dstt_") as tmp:
        f = os.path.join(tmp, "a.mp3")
        for name in router.order():
            if name not in ("gemini", "openai"):
                continue
            step = 300 if name == "gemini" else 30
            for cred in router.providers[name].credentials():
                out, t0 = [], 0
                try:
                    while t0 < dur:
                        _cut(src, f, t0, step)
                        if name == "gemini":
                            base = (st.get("GEMINI_BASE_URL") or "https://generativelanguage.googleapis.com").rstrip("/")
                            j = _post("%s/v1beta/models/%s:generateContent" % (base, st.get("GEMINI_MODEL") or "gemini-flash-latest"), {"X-goog-api-key": cred["key"]},
                                      {"contents": [{"role": "user", "parts": [{"text": ask}, {"inlineData": {"mimeType": "audio/mp3", "data": base64.b64encode(open(f, "rb").read()).decode()}}]}],
                                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0, "maxOutputTokens": 16000}}, 240)
                            d = extract_json("".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"]))
                            if not isinstance(d, dict) or not isinstance(d.get("lines"), list):
                                raise AIError("bad", "formato inesperado")
                            for x in d["lines"]:
                                if isinstance(x, dict) and str(x.get("text", "")).strip():
                                    out.append({"t": int(min(dur, t0 + max(0, min(step, float(x.get("t") or 0))))), "text": str(x["text"]).strip()[:600]})
                        else:
                            txt = _stt_openai(st, cred, f).strip()
                            if txt:
                                out.append({"t": int(t0), "text": txt[:1500]})
                        t0 += step
                        progress(min(99, int(t0 * 100 / max(1, dur))))
                    return sorted(out, key=lambda x: x["t"]), name
                except (AIError, KeyError, IndexError, TypeError, ValueError, OSError, subprocess.SubprocessError) as e:
                    errs.append("%s: %s" % (name, getattr(e, "kind", type(e).__name__)))
    raise AIError("server" if errs else "config", "; ".join(errs) or "cadastre uma chave do Gemini ou da OpenAI em Integrações")


# ------------------------------------------------------------------ rotas
def build(X):
    E, H, int_id, jl, name_of, notify = X["E"], X["H"], X["int_id"], X["jl"], X["name_of"], X["notify"]
    rate, is_admin, is_writer, lim = X["rate"], X["is_admin"], X["is_writer"], X["lim"]
    SEEN, JOBS = {}, {}
    updir = os.path.join(H.DATA, "uploads", "social")

    def store_img(prefix, data):
        ext = image_ext(data)
        if not ext:
            raise E(400, "Envie uma imagem PNG, JPG, WEBP ou GIF")
        os.makedirs(updir, exist_ok=True)
        p = os.path.join(updir, "%s-%s%s" % (prefix, uuid.uuid4().hex[:10], ext))
        with open(p, "wb") as f:
            f.write(data)
        return p

    def drop(p):
        if p and os.path.dirname(os.path.abspath(p)) == os.path.abspath(updir):
            try:
                os.remove(p)
            except OSError:
                pass

    def av_get(c, uid):
        r = c.execute("SELECT avatar FROM profiles WHERE user_id=?", (uid,)).fetchone()
        try:
            return json.loads(r["avatar"]) if r and r["avatar"] else {}
        except ValueError:
            return {}

    def av_put(c, uid, a):
        c.execute("INSERT INTO profiles(user_id) VALUES(?) ON CONFLICT(user_id) DO NOTHING", (uid,))
        c.execute("UPDATE profiles SET avatar=? WHERE user_id=?", (json.dumps(a) if a else "", uid))
        c.commit()

    def av_pub(uid, a):
        out = {k: v for k, v in a.items() if k != "file"}
        if a.get("file"):
            out["img"] = "/api/social/avatars/%d/image?v=%s" % (uid, os.path.basename(a["file"])[-14:-4])
        return out

    def r_avatars(r):
        H.need(r)
        SEEN[r.user["id"]] = time.time()
        out = {}
        for x in r.conn.execute("SELECT p.user_id,p.avatar FROM profiles p JOIN users u ON u.id=p.user_id WHERE u.active=1 AND p.avatar<>'' LIMIT 5000").fetchall():
            try:
                out[x["user_id"]] = av_pub(x["user_id"], json.loads(x["avatar"]))
            except ValueError:
                pass
        return {"avatars": out}

    def clean_look(b):
        a = {}
        for k, n in LOOK.items():
            v = b.get(k)
            if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < n:
                a[k] = v
            elif isinstance(v, str) and re.match(r"^#[0-9a-fA-F]{6}$", v):
                a[k] = v.lower()
        if b.get("style") in STYLES:
            a["style"] = b["style"]
        if b.get("acc") in ACCS:
            a["acc"] = b["acc"]
        return a

    def r_avatar_put(r):
        H.need(r)
        old, a = av_get(r.conn, r.user["id"]), clean_look(r.json())
        drop(old.get("file"))
        av_put(r.conn, r.user["id"], a)
        return {"avatar": a}

    def r_avatar_ai(r):
        H.need(r)
        rate(r.user["id"], "paint", 6, 3600)
        a, b = av_get(r.conn, r.user["id"]), r.json()
        look = clean_look(b)
        desc = lim(b.get("description"), 160, "Descrição")
        prompt = "Friendly medical professional character portrait, head and shoulders, %s, facing the camera, smiling. %s. No text, no logos." % (desc or "modern scrubs", STYLE)
        try:
            data, prov = paint(H.ai, prompt)
        except AIError as e:
            raise E(503, "A ilustração por IA não respondeu agora (%s). Seu avatar 3D continua valendo." % e)
        p = store_img("av%d" % r.user["id"], data)
        drop(a.get("file"))
        look["file"] = p
        av_put(r.conn, r.user["id"], look)
        return {"avatar": av_pub(r.user["id"], look), "provider": prov}

    def r_avatar_img(r, uid):
        H.need(r)
        p = av_get(r.conn, int_id(uid)).get("file")
        if not p or not os.path.exists(p):
            raise E(404, "Sem imagem")
        return ("file", p, os.path.basename(p), True)

    # --- presença: só conexões aceitas veem quem está online
    def r_online(r):
        H.need(r)
        c, me, now = r.conn, r.user["id"], time.time()
        SEEN[me] = now
        X["game"](c, me)
        fr = []
        for x in c.execute("SELECT a,b FROM connections WHERE status='accepted' AND (a=? OR b=?)", (me, me)).fetchall():
            o = x["b"] if x["a"] == me else x["a"]
            u = c.execute("SELECT u.name,p.headline,p.specialty FROM users u LEFT JOIN profiles p ON p.user_id=u.id WHERE u.id=? AND u.active=1", (o,)).fetchone()
            if u and not X["blocked"](c, me, o):
                fr.append({"id": o, "name": u["name"], "headline": u["headline"] or u["specialty"] or "", "online": now - SEEN.get(o, 0) < 75})
        fr.sort(key=lambda x: (not x["online"], x["name"].lower()))
        inc = [{"id": x["id"], "user": x["a"], "name": name_of(c, x["a"])} for x in c.execute("SELECT id,a FROM connections WHERE b=? AND status='pending'", (me,)).fetchall()]
        return {"friends": fr, "online": sum(1 for f in fr if f["online"]), "incoming": inc}

    # --- prévia de materiais
    def r_mat_preview(r, mid):
        H.need(r)
        m = X["visible_mat"](r.conn, r.user, int_id(mid))
        if not m["path"] or not os.path.exists(m["path"]):
            return {"type": "link" if m["url"] else "none", "url": m["url"]}
        ext = os.path.splitext(m["path"])[1].lower()
        if ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
            return {"type": "image"}
        if ext == ".pdf":
            return {"type": "pdf"}
        return dict(doc_preview(m["path"], ext), ext=ext[1:])

    # --- imagem de eventos
    def ev_edit(r, eid):
        H.need(r)
        e = r.conn.execute("SELECT * FROM social_events WHERE id=?", (int_id(eid),)).fetchone()
        if not e or not (e["host"] == r.user["id"] or is_admin(r.user)):
            raise E(404, "Evento não encontrado")
        return e

    def ev_set(r, e, data, src):
        p = store_img("ev%d" % e["id"], data)
        drop(e["image"])
        r.conn.execute("UPDATE social_events SET image=?,image_src=? WHERE id=?", (p, src, e["id"]))
        r.conn.commit()
        return {"image": "/api/social/events/%d/image?v=%s" % (e["id"], os.path.basename(p)[-14:-4]), "source": src}

    def r_ev_img_put(r, eid):
        e = ev_edit(r, eid)
        fd, tmp = tempfile.mkstemp(prefix="evimg_")
        os.close(fd)
        try:
            r.save_body(tmp, 8 << 20)
            with open(tmp, "rb") as f:
                return ev_set(r, e, f.read(), "upload")
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)

    def r_ev_art(r, eid):
        """auto: procura a logomarca na página indicada; ai: ilustração por IA; none: volta ao ícone 3D."""
        e, b = ev_edit(r, eid), r.json()
        mode = b.get("mode", "auto")
        if mode == "none":
            drop(e["image"])
            r.conn.execute("UPDATE social_events SET image='',image_src='' WHERE id=?", (e["id"],))
            r.conn.commit()
            return {"image": None, "source": ""}
        rate(r.user["id"], "paint", 12, 3600)
        if mode == "auto":
            site = lim(b.get("url"), 500, "Endereço") or (re.findall(r"https?://[^\s<>\"')]+", e["description"] or "") or [""])[0]
            if site:
                try:
                    data = find_logo(site)
                except (ValueError, OSError, http.client.HTTPException):
                    data = None
                if data:
                    return ev_set(r, e, data, "logo")
            return {"image": None, "source": ""}
        if mode != "ai":
            raise E(400, "Opção inválida")
        theme = {"treinamento": "graduation cap and surgical instruments", "webinar": "computer screen with a play symbol", "conferencia": "podium with a microphone", "cirurgia_ao_vivo": "operating room surgical lamp", "discussao": "speech bubbles and a clipboard"}[e["kind"]]
        try:
            data, prov = paint(H.ai, "Icon illustration for an event called '%s': %s. %s. No text, no logos, no people." % (e["title"][:120], theme, STYLE))
        except AIError as x:
            raise E(503, "A ilustração por IA não respondeu agora (%s). O ícone 3D continua valendo." % x)
        return dict(ev_set(r, e, data, "ia"), provider=prov)

    def r_ev_img(r, eid):
        H.need(r)
        e = X["visible_event"](r.conn, r.user, int_id(eid))
        if not e["image"] or not os.path.exists(e["image"]):
            raise E(404, "Sem imagem")
        return ("file", e["image"], os.path.basename(e["image"]), True)

    # --- notificações: novas/histórico, etiqueta por tipo e busca
    def r_inbox(r):
        H.need(r)
        c, me = r.conn, r.user["id"]
        state, group, q = r.q.get("state", ["new"])[0], r.q.get("group", [""])[0], r.q.get("q", [""])[0].strip().lower()[:80]
        before = r.q.get("before", ["0"])[0]
        kind_group = {k: g for g, ks in GROUPS.items() for k in ks}
        rows = c.execute("SELECT * FROM notifications WHERE user_id=? AND read=? AND (?=0 OR id<?) ORDER BY id DESC LIMIT 3000", (me, 0 if state == "new" else 1) + (int(before) if before.isdigit() else 0,) * 2).fetchall()
        counts, out, more = {}, [], False
        for n in rows:
            g = kind_group.get(n["kind"], "sistema")
            if q and q not in (n["title"] + " " + n["body"]).lower():
                continue
            counts[g] = counts.get(g, 0) + 1
            if group and g != group:
                continue
            if len(out) >= 40:
                more = True
                continue
            it = {"id": n["id"], "kind": n["kind"], "group": g, "title": n["title"], "body": n["body"], "link": n["link"], "created": n["created"], "read": bool(n["read"])}
            if n["kind"] in ("material_request", "request_response"):
                try:
                    rid = json.loads(n["data"] or "{}").get("request_id")
                except ValueError:
                    rid = None
                q_ = c.execute("SELECT * FROM mat_requests WHERE id=? AND (to_user=? OR from_user=?)", (rid, me, me)).fetchone() if rid else None
                if q_:
                    o = q_["from_user"] if q_["to_user"] == me else q_["to_user"]
                    it["request"] = {"id": q_["id"], "status": q_["status"], "mine": q_["from_user"] == me, "material_id": q_["material_id"], "answer_material": q_["answer_material"], "who": {"id": o, "name": name_of(c, o)}, "message": q_["message"]}
            out.append(it)
        tot = lambda v: c.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND read=?", (me, v)).fetchone()[0]
        return {"items": out, "groups": counts, "more": more, "unread": tot(0), "history": tot(1)}

    # --- transcrição automática do áudio
    def stt_ready():
        return any(H.ai.providers[n].configured() for n in ("gemini", "openai"))

    def r_stt_status(r):
        H.need(r)
        return {"available": stt_ready() and bool(shutil.which("ffmpeg"))}

    def r_stt_start(r, fid):
        H.need(r)
        if r.json().get("consent") is not True:
            raise E(400, "Confirme que o áudio pode ser enviado ao provedor de IA para transcrição")
        f = r.conn.execute("SELECT * FROM learn_files WHERE fid=?", (fid,)).fetchone()
        if not f or not os.path.exists(f["path"]) or (f["owner"] != r.user["id"] and not is_admin(r.user)):
            raise E(404, "Vídeo não encontrado")
        if not stt_ready():
            raise E(503, "Cadastre uma chave do Gemini ou da OpenAI em Integrações para transcrever o áudio")
        rate(r.user["id"], "stt", 20, 3600)
        if JOBS.get(fid, {}).get("state") == "run":
            return {"state": "run", "pct": JOBS[fid]["pct"]}
        r.conn.execute("INSERT OR REPLACE INTO learn_drafts(fid,created) VALUES(?,?)", (fid, time.time()))
        H.log_event(r.conn, r.user["id"], "transcrição", fid, "áudio enviado ao provedor de IA com autorização do autor")
        r.conn.commit()
        job = JOBS[fid] = {"state": "run", "pct": 0, "owner": r.user["id"]}

        def go(path=f["path"]):
            try:
                p = subprocess.run([shutil.which("ffmpeg") or "ffmpeg", "-nostdin", "-i", path], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=60).stderr.decode("utf-8", "replace")
                m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", p)
                if "Audio:" not in p:
                    job.update(state="none", error="Este vídeo não tem áudio")
                    return
                dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0
                lines, prov = transcribe(H.ai, path, min(dur, 4 * 3600), lambda x: job.update(pct=x))
                job.update(state="ok" if lines else "none", pct=100, lines=lines, provider=prov, error="" if lines else "Nenhuma fala encontrada no áudio")
            except Exception as e:  # noqa: BLE001
                job.update(state="error", error="A transcrição não foi concluída (%s)" % H.secrets.scrub(e)[:160])
        threading.Thread(target=go, daemon=True).start()
        return {"state": "run", "pct": 0}

    def r_stt_get(r, fid):
        H.need(r)
        j = JOBS.get(fid)
        if not j or (j["owner"] != r.user["id"] and not is_admin(r.user)):
            raise E(404, "Transcrição não encontrada")
        return {k: v for k, v in j.items() if k != "owner"}

    def sweep():
        """Apaga rascunhos de vídeo enviados só para transcrição e nunca publicados (48 h)."""
        c = H.db()
        try:
            row = c.execute("SELECT data FROM learn_state WHERE scope='shared' AND owner=0").fetchone()
            if not row:
                return
            used = {v.get("fileId") or v.get("id") for v in json.loads(row["data"]).get("custom", [])}
            for d in c.execute("SELECT fid FROM learn_drafts WHERE created<?", (time.time() - 48 * 3600,)).fetchall():
                f = c.execute("SELECT path FROM learn_files WHERE fid=?", (d["fid"],)).fetchone()
                if d["fid"] not in used and f:
                    try:
                        os.remove(f["path"])
                    except OSError:
                        pass
                    c.execute("DELETE FROM learn_files WHERE fid=?", (d["fid"],))
                c.execute("DELETE FROM learn_drafts WHERE fid=?", (d["fid"],))
            c.commit()
        finally:
            c.close()

    fidp = r"(c[a-z0-9]{3,20})"
    return [
        ("GET", r"/api/social/avatars", r_avatars, True), ("PUT", r"/api/social/avatar", r_avatar_put, True), ("POST", r"/api/social/avatar/ai", r_avatar_ai, True), ("GET", r"/api/social/avatars/(\d+)/image", r_avatar_img, True),
        ("GET", r"/api/social/online", r_online, True), ("GET", r"/api/social/materials/(\d+)/preview", r_mat_preview, True), ("GET", r"/api/social/inbox", r_inbox, True),
        ("PUT", r"/api/social/events/(\d+)/image", r_ev_img_put, True), ("GET", r"/api/social/events/(\d+)/image", r_ev_img, True), ("POST", r"/api/social/events/(\d+)/art", r_ev_art, True),
        ("GET", r"/api/learn/transcribe", r_stt_status, True), ("POST", r"/api/learn/files/" + fidp + "/transcribe", r_stt_start, True), ("GET", r"/api/learn/files/" + fidp + "/transcribe", r_stt_get, True)], sweep
