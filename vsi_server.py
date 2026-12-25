#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VSI PLATFORM — servidor multiusuário (SQLite) com autoinstalador pelo navegador
==============================================================================
Somente biblioteca padrão do Python 3.8+ (o processamento de vídeo é opcional e usa
OpenCV/NumPy/ffmpeg via vsi_stego.py).

  python3 vsi_server.py --host 0.0.0.0 --port 8080

1º acesso: abra http://SERVIDOR:8080 -> o instalador pede o CÓDIGO DE INSTALAÇÃO que
aparece no terminal (e em data/INSTALL_CODE.txt), verifica o ambiente, cria o banco,
a chave secreta e a conta administradora. Depois disso o instalador é desativado.

Dados: data/vsi.db (SQLite, WAL), data/config.json, data/uploads/{orig,out}/.
Segurança: senhas com scrypt, sessões em cookie HttpOnly + CSRF, bloqueio por tentativas,
limite de taxa, CSP, verificação de Origin, caminhos de arquivo aleatórios.
"""
import argparse, ipaddress, base64, hashlib, hmac, json, mimetypes, os, queue, re, secrets, shutil, sqlite3
import sys, tempfile, threading, time, traceback, calendar
from html import escape as html_escape
import vsi_env as ENV
import vsi_selfcheck as SC
import vsi_update
import vsi_secrets as VS
import vsi_oauth as OA
import vsi_ai as AI
import vsi_mail as VM
import vsi_video as VV
import vsi_social as SO
from datetime import datetime, timedelta
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlparse

VERSION = "2.3.0"
APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)
STATIC = os.path.join(APP_DIR, "static")
DATA = os.environ.get("VSI_DATA", os.path.join(APP_DIR, "data"))
DB_PATH = os.path.join(DATA, "vsi.db")
CFG_PATH = os.path.join(DATA, "config.json")
LOCK_PATH = os.path.join(DATA, "install.lock")
CODE_PATH = os.path.join(DATA, "INSTALL_CODE.txt")
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}

CFG = {}
INSTALL_CODE = None
ENGINE = {"ok": False, "why": "não verificado"}
JOBS = queue.Queue()
DECODE_SLOTS = threading.Semaphore(2)
START_TIME = time.time()
MQ = queue.Queue()
INFLIGHT = [0, 0]  # [atual, pico no minuto]
LAST_PING = {}
DATA_GB = [0.0, 0.0]  # [valor, quando foi medido]
RATE = defaultdict(deque)
LOCK = threading.Lock()


# ----------------------------------------------------------------------------
# utilidades
# ----------------------------------------------------------------------------
def utcnow():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def future(seconds):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + seconds))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def hmac_hex(key, msg):
    return hmac.new(bytes.fromhex(key) if re.fullmatch(r"[0-9a-f]{64}", key) else key.encode(), msg.encode(), hashlib.sha256).hexdigest()


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class ApiError(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code, self.msg = code, msg


def rate_ok(ip, key, limit, window):
    now = time.time()
    with LOCK:
        q = RATE[(ip, key)]
        while q and q[0] < now - window:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True


def db():
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.execute("PRAGMA busy_timeout=30000")
    return c


def rows(cur):
    return [dict(r) for r in cur.fetchall()]


def pw_hash(pw, salt=None):
    salt = salt or secrets.token_bytes(16)
    try:
        h = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
        return "scrypt$%s$%s" % (salt.hex(), h.hex())
    except (AttributeError, ValueError):
        h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 300000, 32)
        return "pbkdf2$%s$%s" % (salt.hex(), h.hex())


def pw_check(pw, stored):
    try:
        kind, salt, _ = stored.split("$")
        salt_b = bytes.fromhex(salt)
        if kind == "scrypt":
            h = hashlib.scrypt(pw.encode(), salt=salt_b, n=2 ** 14, r=8, p=1, dklen=32)
            return hmac.compare_digest("scrypt$%s$%s" % (salt, h.hex()), stored)
        h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt_b, 300000, 32)
        return hmac.compare_digest("pbkdf2$%s$%s" % (salt, h.hex()), stored)
    except Exception:
        return False


def tok_hash(t):
    return hashlib.sha256(re.sub(r"[^A-Z0-9]", "", t.upper()).encode()).hexdigest()


def new_invite_token():
    al = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
    raw = "".join(secrets.choice(al) for _ in range(12))
    return "VSI-%s-%s-%s" % (raw[:4], raw[4:8], raw[8:])


def valid_email(e):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e or "")) and len(e) <= 160


def log_event(conn, user_id, typ, ref="", info=""):
    conn.execute("INSERT INTO events(ts,user_id,type,ref,info) VALUES(?,?,?,?,?)", (utcnow(), user_id, typ, ref, str(info)[:500]))


def save_cfg():
    tmp = CFG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(CFG, f, indent=2, ensure_ascii=False)
    os.replace(tmp, CFG_PATH)
    try:
        os.chmod(CFG_PATH, 0o600)
    except OSError:
        pass


def installed():
    return os.path.exists(LOCK_PATH) and os.path.exists(DB_PATH)


# ----------------------------------------------------------------------------
# banco de dados
# ----------------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  role TEXT NOT NULL CHECK(role IN('adm','req')), pw TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
  failed INTEGER NOT NULL DEFAULT 0, lock_until REAL NOT NULL DEFAULT 0, created TEXT NOT NULL, last_login TEXT,
  username TEXT, must_change INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS sessions(
  sid TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  csrf TEXT NOT NULL, created TEXT NOT NULL, expires TEXT NOT NULL, ip TEXT, ua TEXT);
CREATE TABLE IF NOT EXISTS invites(
  id INTEGER PRIMARY KEY AUTOINCREMENT, token_hash TEXT NOT NULL UNIQUE, role TEXT NOT NULL, email TEXT,
  expires TEXT NOT NULL, created TEXT NOT NULL, created_by INTEGER, used_by TEXT, used_at TEXT, revoked INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS access_requests(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL, role TEXT NOT NULL, reason TEXT,
  created TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', invite_id INTEGER, decided_by INTEGER, decided_at TEXT);
CREATE TABLE IF NOT EXISTS badges(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, text TEXT NOT NULL, emoji TEXT, color TEXT NOT NULL,
  shape TEXT NOT NULL, icon TEXT, methods TEXT NOT NULL DEFAULT '{}', created TEXT NOT NULL, created_by INTEGER, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS stamps(
  id INTEGER PRIMARY KEY AUTOINCREMENT, public_id TEXT NOT NULL UNIQUE, owner_id INTEGER NOT NULL REFERENCES users(id),
  owner_name TEXT NOT NULL, file_name TEXT NOT NULL, orig_path TEXT, orig_sha256 TEXT NOT NULL, out_path TEXT, out_sha256 TEXT,
  badge_id INTEGER, badge_json TEXT NOT NULL, purpose TEXT, robust TEXT NOT NULL DEFAULT 'std', embed_qr INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL, hc TEXT, auth_id INTEGER, created TEXT NOT NULL, approved_at TEXT, removed_at TEXT, restored_at TEXT,
  proc_ms INTEGER, duration_s REAL, size_mb REAL, verifs INTEGER NOT NULL DEFAULT 0, last_verif TEXT, manifest TEXT, error TEXT,
  progress REAL NOT NULL DEFAULT 0, stage TEXT, started_at TEXT);
CREATE INDEX IF NOT EXISTS ix_stamps_owner ON stamps(owner_id);
CREATE INDEX IF NOT EXISTS ix_stamps_out ON stamps(out_sha256);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, user_id INTEGER, type TEXT NOT NULL, ref TEXT, info TEXT);
CREATE TABLE IF NOT EXISTS verifications(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, ip TEXT, method TEXT, stamp_id INTEGER, present INTEGER, integrity TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS metrics(ts TEXT NOT NULL, grp TEXT NOT NULL, route TEXT NOT NULL, status INTEGER NOT NULL, ms INTEGER NOT NULL, user_id INTEGER);
CREATE INDEX IF NOT EXISTS ix_metrics_ts ON metrics(ts);
CREATE TABLE IF NOT EXISTS downloads(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, stamp_id INTEGER, user_id INTEGER, bytes INTEGER);
CREATE TABLE IF NOT EXISTS usage_daily(user_id INTEGER NOT NULL, day TEXT NOT NULL, seconds INTEGER NOT NULL DEFAULT 0, pings INTEGER NOT NULL DEFAULT 0, last_seen TEXT, PRIMARY KEY(user_id, day));
CREATE TABLE IF NOT EXISTS health(ts TEXT NOT NULL, load1 REAL, cores INTEGER, mem_pct REAL, disk_free_gb REAL, data_gb REAL, queue_len INTEGER, inflight_peak INTEGER, db_mb REAL);
CREATE INDEX IF NOT EXISTS ix_health_ts ON health(ts);
CREATE TABLE IF NOT EXISTS starts(ts TEXT NOT NULL, version TEXT);
CREATE TABLE IF NOT EXISTS learn_state(scope TEXT NOT NULL, owner INTEGER NOT NULL DEFAULT 0, version INTEGER NOT NULL DEFAULT 0, data TEXT NOT NULL, updated TEXT, PRIMARY KEY(scope, owner));
CREATE TABLE IF NOT EXISTS learn_files(fid TEXT PRIMARY KEY, owner INTEGER NOT NULL, path TEXT NOT NULL, size INTEGER, sha256 TEXT, created TEXT);
"""
SCHEMA = SCHEMA + SO.SCHEMA
PRESETS = [("QXMind Original", "QXMind Original", "QX", "#7c6cf0", "pill"), ("Autêntico", "Autêntico", "🎬", "#ff7a9c", "pill"),
           ("Protegido", "Protegido", "🛡️", "#3bb4e5", "shield")]


def migrate(conn):
    cols = [r[1] for r in conn.execute("PRAGMA table_info(users)")]
    if "username" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN username TEXT")
    if "learn_role" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN learn_role TEXT")
    if "must_change" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN must_change INTEGER NOT NULL DEFAULT 0")
    SO.vsi_studio.migrate(conn)
    scols = [r[1] for r in conn.execute("PRAGMA table_info(stamps)")]
    for name, ddl in (("progress", "REAL NOT NULL DEFAULT 0"), ("stage", "TEXT"), ("started_at", "TEXT")):
        if name not in scols:
            conn.execute("ALTER TABLE stamps ADD COLUMN %s %s" % (name, ddl))
    for tbl, add in (("verifications", {"ms": "INTEGER", "bytes": "INTEGER"}), ("stamps", {"downloads": "INTEGER NOT NULL DEFAULT 0", "last_download": "TEXT", "queue_ms": "INTEGER"})):
        have = [r[1] for r in conn.execute("PRAGMA table_info(%s)" % tbl)]
        for name, ddl in add.items():
            if name not in have:
                conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (tbl, name, ddl))
    conn.execute("CREATE TABLE IF NOT EXISTS login_links(token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, next TEXT, expires REAL NOT NULL, used INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS user_identities(provider TEXT NOT NULL, sub TEXT NOT NULL, user_id INTEGER NOT NULL, email TEXT, created TEXT NOT NULL, PRIMARY KEY(provider, sub))")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_username ON users(username) WHERE username IS NOT NULL")
    conn.commit()


DEFAULT_ROOT_PW = "root123456"


def client_ip(h):
    """IP real do cliente. X-Forwarded-For só é confiável quando vem de um proxy local (nginx)."""
    peer = h.client_address[0]
    xff = h.headers.get("X-Forwarded-For", "")
    if xff and peer in ("127.0.0.1", "::1"):
        return xff.split(",")[-1].strip()
    return peer


def is_private_ip(ip):
    try:
        a = ipaddress.ip_address(ip)
        a = getattr(a, "ipv4_mapped", None) or a
        return a.is_private or a.is_loopback or a.is_link_local
    except ValueError:
        return False


def init_db(conn):
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    migrate(conn)
    if not conn.execute("SELECT 1 FROM badges LIMIT 1").fetchone():
        for n, t, e, c, s in PRESETS:
            conn.execute("INSERT INTO badges(name,text,emoji,color,shape,methods,created) VALUES(?,?,?,?,?,?,?)",
                         (n, t, e, c, s, '{"dct":true}', utcnow()))


# ----------------------------------------------------------------------------
# motor de selos (opcional)
# ----------------------------------------------------------------------------
def importlib_import(name):
    import importlib
    return importlib.import_module(name)


def probe_engine():
    global ENGINE
    why = []
    ENV.activate(DATA)
    if not shutil.which("ffmpeg"):
        why.append("ffmpeg ausente")
    for m in ("numpy", "cv2"):
        try:
            importlib_import(m)
        except Exception:
            why.append(("opencv-python-headless" if m == "cv2" else m) + " ausente")
    if not why:
        try:
            import vsi_stego  # noqa: F401
        except Exception as e:  # noqa: BLE001
            why.append("vsi_stego: %s" % e)
    ENGINE = {"ok": not why, "why": "; ".join(why), "ffprobe": bool(shutil.which("ffprobe"))}


def seal_key():
    return hmac_hex(CFG["secret"], "stego-key")


def seal_text(pid):
    return "%s.%s" % (pid, hmac_hex(CFG["secret"], "id:" + pid)[:6])


def parse_seal(text):
    m = re.fullmatch(r"([A-Z0-9]{10})\.([0-9a-f]{6})", text or "")
    if m and hmac.compare_digest(hmac_hex(CFG["secret"], "id:" + m.group(1))[:6], m.group(2)):
        return m.group(1)
    return None


def make_overlay(b):
    """Badge visível (canto inferior esquerdo): texto completo nos 3 primeiros segundos, depois só o ícone."""
    import unicodedata
    import cv2
    import numpy as np
    col = tuple(int(b["color"][i:i + 2], 16) for i in (5, 3, 1))
    text = unicodedata.normalize("NFKD", b.get("text") or "").encode("ascii", "ignore").decode()[:16]
    img = None
    if (b.get("icon") or "").startswith("data:image/"):
        try:
            img = cv2.imdecode(np.frombuffer(base64.b64decode(b["icon"].split(",", 1)[1]), np.uint8), cv2.IMREAD_UNCHANGED)
        except Exception:
            img = None
    shape = b.get("shape", "pill")
    lum = lambda c: sum(w * (v / 255.0 / 12.92 if v / 255.0 <= 0.03928 else ((v / 255.0 + 0.055) / 1.055) ** 2.4) for w, v in zip((0.0722, 0.7152, 0.2126), c))  # c em BGR
    L = lum(col)
    fg = (255, 255, 255) if (1.05 / (L + 0.05)) >= ((L + 0.05) / (lum((0, 0, 0)) + 0.05)) else (0, 0, 0)  # texto/ícone com contraste mínimo 4.5:1

    def hook(frame, idx, fps):
        H = frame.shape[0]
        s = max(int(H * 0.075), 28)
        full = (idx / float(fps or 25)) < 3
        label = (text + "  VSI") if full and text else ""
        scale = s / 52.0
        (tw, _), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, scale, 2)
        w = int(s * 1.1 + (tw + s * 0.3 if label else 0))
        x, y = s // 2, H - int(s * 1.6)
        ov = frame.copy()
        if shape == "shield":
            pts = np.array([[x, y], [x + w, y], [x + w, y + int(s * .65)], [x + w // 2, y + s], [x, y + int(s * .65)]], np.int32)
            cv2.fillPoly(ov, [pts], col)
        else:
            r = s // 2 if shape == "pill" else s // 4
            cv2.rectangle(ov, (x + r, y), (x + w - r, y + s), col, -1)
            cv2.rectangle(ov, (x, y + r), (x + w, y + s - r), col, -1)
            for cx, cy in ((x + r, y + r), (x + w - r, y + r), (x + r, y + s - r), (x + w - r, y + s - r)):
                cv2.circle(ov, (cx, cy), r, col, -1)
        cx, cy = x + int(s * .55), y + int(s * .5)
        if img is not None:
            k = int(s * .7)
            ic = cv2.resize(img, (k, k))
            x0, y0 = cx - k // 2, cy - k // 2
            roi = ov[y0:y0 + k, x0:x0 + k]
            if ic.ndim == 3 and ic.shape[2] == 4:
                a = ic[:, :, 3:4] / 255.0
                roi[:] = (ic[:, :, :3] * a + roi * (1 - a)).astype(np.uint8)
            elif ic.ndim == 3:
                roi[:] = ic[:, :, :3]
        else:  # ícone padrão: marca de verificação
            cv2.polylines(ov, [np.array([[cx - s * .17, cy], [cx - s * .04, cy + s * .14], [cx + s * .2, cy - s * .14]], np.int32)],
                          False, fg, max(2, s // 12), cv2.LINE_AA)
        if label:
            cv2.putText(ov, label, (x + int(s * 1.05), y + int(s * .66)), cv2.FONT_HERSHEY_SIMPLEX, scale, fg, 2, cv2.LINE_AA)
        return cv2.addWeighted(ov, 0.94, frame, 0.06, 0)

    return hook


def ffprobe_tags(path):
    """Tags do contêiner (ffprobe; sem ele, lê a saída do ffmpeg)."""
    try:
        return (ENV.media_probe(path) or {}).get("tags", {})
    except Exception:  # noqa: BLE001
        return {}


def set_stage(conn, sid, stage, pct):
    conn.execute("UPDATE stamps SET stage=?,progress=? WHERE id=? AND status='processing'", (stage, round(float(pct), 1), sid))
    conn.commit()


def normalize_source(src, tmpdir):
    """Recodifica para H.264/AAC quando o OpenCV não consegue abrir o arquivo original."""
    import subprocess
    out = os.path.join(tmpdir, "normalizado.mp4")
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-map", "0:v:0", "-map", "0:a?", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", out], capture_output=True, text=True, timeout=7200)
    if r.returncode != 0 or not os.path.exists(out):
        raise RuntimeError("Não foi possível ler este vídeo: " + (r.stderr.strip().splitlines() or ["formato não suportado"])[-1][:200])
    return out


def process_stamp(sid):
    conn = db()
    tmpd, dst = None, None
    try:
        s = conn.execute("SELECT * FROM stamps WHERE id=?", (sid,)).fetchone()
        if not s or s["status"] != "processing":
            return
        t0 = time.time()
        try:
            queue_ms = int((t0 - calendar.timegm(time.strptime(s["approved_at"], "%Y-%m-%dT%H:%M:%SZ"))) * 1000)
        except Exception:  # noqa: BLE001
            queue_ms = None
        conn.execute("UPDATE stamps SET started_at=?,progress=1,stage=? WHERE id=?", (utcnow(), "Iniciando o processamento", sid))
        conn.commit()
        import subprocess
        import cv2
        import vsi_stego as vs
        src = s["orig_path"]
        if not src or not os.path.exists(src):
            raise RuntimeError("O arquivo original não foi encontrado no servidor")
        set_stage(conn, sid, "Verificando se o vídeo pode ser lido", 3)
        cap = cv2.VideoCapture(src)
        readable = cap.isOpened() and cap.read()[0]
        cap.release()
        if not readable:
            set_stage(conn, sid, "Convertendo o vídeo para um formato compatível (o original não abriu direto)", 4)
            tmpd = tempfile.mkdtemp(prefix="vsi_norm_", dir=os.path.join(DATA, "uploads"))
            src = normalize_source(src, tmpd)
        dst = os.path.join(DATA, "uploads", "out", s["public_id"] + ".mp4")
        badge = json.loads(s["badge_json"])
        last = [0.0]

        def prog(n, total):
            now = time.time()
            if now - last[0] < 0.6:
                return
            last[0] = now
            set_stage(conn, sid, "Aplicando o selo invisível e o selo visível — quadro %d de %d" % (n, total), 6 + 84.0 * min(n / float(max(total, 1)), 1.0))

        set_stage(conn, sid, "Aplicando o selo invisível e o selo visível", 6)
        try:
            info = vs.encode(src, dst, seal_text(s["public_id"]), seal_key(), "dct", "x264", 16, None, False, s["robust"], overlay=make_overlay(badge), progress=prog)
        except SystemExit as e:  # o motor usa sys.exit() em erros; não pode matar a thread
            raise RuntimeError(str(e.code) if e.code else "falha ao gravar o vídeo")
        set_stage(conn, sid, "Gravando o áudio original e finalizando o MP4", 92)
        hc = hashlib.sha256((s["orig_sha256"] + str(s["owner_id"]) + str(s["owner_id"]) + str(s["auth_id"]) + str(s["badge_id"])).encode()).hexdigest()
        if s["embed_qr"]:
            set_stage(conn, sid, "Gravando a chave QR nos metadados do vídeo", 94)
            key = "VSI1:" + base64.b64encode(json.dumps({"p": s["public_id"], "h": hc}).encode()).decode()
            tmp = dst + ".q.mp4"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", dst, "-c", "copy", "-movflags", "+faststart+use_metadata_tags", "-metadata", "vsi_qr=" + key, tmp], check=True)
            os.replace(tmp, dst)
        set_stage(conn, sid, "Calculando a impressão digital e assinando o manifesto", 96)
        out_sha = sha256_file(dst)
        owner = conn.execute("SELECT name FROM users WHERE id=?", (s["owner_id"],)).fetchone()
        auth = conn.execute("SELECT name FROM users WHERE id=?", (s["auth_id"],)).fetchone()
        claim = {"title": s["file_name"], "public_id": s["public_id"], "hc": hc, "source_sha256": s["orig_sha256"], "derived_sha256": out_sha,
                 "author": owner["name"] if owner else "", "authorizer": auth["name"] if auth else "", "badge": badge.get("text"),
                 "purpose": s["purpose"], "issued_at": utcnow(),
                 "layers": ["sha256+timestamp", "dct-steganography/" + s["robust"], "visible-badge", "signed-manifest"] + (["qr-metadata"] if s["embed_qr"] else [])}
        manifest = {"format": "VSI-Manifest/1", "claim": claim, "signature": {"alg": "HMAC-SHA256", "value": hmac_hex(CFG["secret"], canon(claim))}}
        ms = int((time.time() - t0) * 1000)
        conn.execute("UPDATE stamps SET status='active',out_path=?,out_sha256=?,hc=?,manifest=?,proc_ms=?,duration_s=?,size_mb=?,error=NULL,progress=100,stage='Concluído',queue_ms=? WHERE id=? AND status='processing'",
                     (dst, out_sha, hc, json.dumps(manifest), ms, info["frames"] / float(info["fps"] or 25), os.path.getsize(dst) / 1048576.0, queue_ms, sid))
        log_event(conn, s["auth_id"], "processamento", s["public_id"], "%d ms" % ms)
        conn.commit()
    except BaseException as e:  # noqa: BLE001  (inclui SystemExit: nunca deixar o selo preso em "processando")
        traceback.print_exc()
        msg = (str(e.code) if isinstance(e, SystemExit) and e.code else str(e)) or e.__class__.__name__
        try:
            conn.execute("UPDATE stamps SET status='failed',error=?,stage='Falhou' WHERE id=? AND status='processing'", (msg[:400], sid))
            conn.commit()
        except Exception:  # noqa: BLE001
            pass
        if dst and os.path.exists(dst) and conn.execute("SELECT status FROM stamps WHERE id=?", (sid,)).fetchone()["status"] == "failed":
            try:
                os.remove(dst)
            except OSError:
                pass
    finally:
        if tmpd:
            shutil.rmtree(tmpd, ignore_errors=True)
        conn.close()


def worker():
    while True:
        sid = JOBS.get()
        try:
            process_stamp(sid)
        except BaseException:  # noqa: BLE001
            traceback.print_exc()


def watchdog():
    """Marca como 'falhou' o que passar do tempo limite, para nada ficar preso em 'processando'."""
    while True:
        time.sleep(30)
        try:
            lim = int(CFG.get("job_timeout_min", 120))
            c = db()
            c.execute("UPDATE stamps SET status='failed',stage='Falhou',error=? WHERE status='processing' AND started_at IS NOT NULL AND started_at<?",
                      ("Tempo limite de processamento excedido (%d min)" % lim, future(-lim * 60)))
            c.commit()
            c.close()
        except Exception:  # noqa: BLE001
            pass


# ----------------------------------------------------------------------------
# contexto da requisição
# ----------------------------------------------------------------------------
class Req:
    def __init__(self, h, method, parts, params):
        self.h, self.method, self.q = h, method, params
        self.path = parts
        self.user = None
        self.csrf = None
        self.ip = client_ip(h)
        self._json = None
        self.conn = None

    def json(self):
        if self._json is None:
            n = int(self.h.headers.get("Content-Length") or 0)
            if n > 2_000_000:
                raise ApiError(413, "Corpo grande demais")
            raw = self.h.rfile.read(n) if n else b"{}"
            self.h._body_read = True
            try:
                self._json = json.loads(raw.decode("utf-8") or "{}")
            except ValueError:
                raise ApiError(400, "JSON inválido")
        return self._json

    def save_body(self, dest, limit):
        n = int(self.h.headers.get("Content-Length") or 0)
        if n <= 0:
            raise ApiError(411, "Content-Length obrigatório")
        if n > limit:
            raise ApiError(413, "Arquivo maior que o limite de %d MB" % (limit // 1048576))
        h, left = hashlib.sha256(), n
        self.h._body_read = True   # (se vier incompleto, a conexão é fechada logo abaixo)
        with open(dest, "wb") as f:
            while left > 0:
                b = self.h.rfile.read(min(1 << 20, left))
                if not b:
                    break
                f.write(b)
                h.update(b)
                left -= len(b)
        if left:
            self.h.close_connection = True
            os.remove(dest)
            raise ApiError(400, "Envio interrompido")
        return h.hexdigest()


def need(r, role=None):
    if not r.user:
        raise ApiError(401, "Entre na sua conta")
    if role == "adm" and r.user["role"] != "adm":
        raise ApiError(403, "Apenas Autorizador/Admin")


def public_user(u):
    return {"id": u["id"], "name": u["name"], "email": u["email"], "role": u["role"], "username": u["username"], "must_change": bool(u["must_change"]), "learn_role": learn_role(u)}


# ----------------------------------------------------------------------------
# rotas: instalador
# ----------------------------------------------------------------------------
def checks():
    out = []
    v = sys.version_info
    out.append(("Python " + ".".join(map(str, v[:3])), v >= (3, 8), "requer 3.8 ou superior", True))
    out.append(("SQLite " + sqlite3.sqlite_version, True, "", True))
    try:
        os.makedirs(os.path.join(DATA, "uploads", "orig"), exist_ok=True)
        os.makedirs(os.path.join(DATA, "uploads", "out"), exist_ok=True)
        t = os.path.join(DATA, ".w")
        open(t, "w").close()
        os.remove(t)
        w = True
    except OSError:
        w = False
    out.append(("Pasta de dados gravável (%s)" % DATA, w, "ajuste as permissões da pasta", True))
    free = shutil.disk_usage(DATA if os.path.exists(DATA) else APP_DIR).free / 1073741824.0
    out.append(("Espaço livre %.1f GB" % free, free > 1, "pouco espaço para vídeos", False))
    for t in ("ffmpeg", "ffprobe"):
        out.append((t, bool(shutil.which(t)), "necessário para processar vídeos", False))
    for m in ("cv2", "numpy"):
        try:
            __import__(m)
            ok = True
        except Exception:
            ok = False
        out.append((m + (" (opencv-python-headless)" if m == "cv2" else ""), ok, "pip install opencv-python-headless numpy", False))
    return [{"name": n, "ok": o, "hint": h, "required": req} for n, o, h, req in out]


def r_install_status(r):
    return {"installed": installed(), "version": VERSION}


INSTALL_TOK = {}
PORT = [None]
HOST = ["127.0.0.1"]
WORKERS = []
SECRETS = AIR = MAILER = VIDEO = None


def inst_guard(r):
    """Instalador e instalação de dependências exigem o código de instalação (token de 30 min)."""
    if installed():
        raise ApiError(403, "Já instalado")
    tok = r.h.headers.get("X-Install-Token", "")
    if not tok or INSTALL_TOK.get(tok, 0) < time.time():
        raise ApiError(401, "Informe o código de instalação")


def r_install_auth(r):
    if installed():
        raise ApiError(403, "Já instalado")
    if not rate_ok(r.ip, "iauth", 10, 600):
        raise ApiError(429, "Muitas tentativas")
    if not INSTALL_CODE or not hmac.compare_digest(str(r.json().get("code", "")).strip().upper(), INSTALL_CODE):
        raise ApiError(403, "Código de instalação incorreto (veja o terminal do servidor ou data/INSTALL_CODE.txt)")
    tok = secrets.token_hex(16)
    INSTALL_TOK[tok] = time.time() + 1800
    return {"token": tok}


def env_report(net=True):
    env = ENV.detect(DATA, PORT[0], net=net)
    return {"env": env, "plan": ENV.plan(env), "config": ENV.recommend_config(env), "checks": checks()}


def r_install_check(r):
    inst_guard(r)
    d = env_report(net=True)
    d["defaults"] = install_defaults()
    return d


def parse_choices(b):
    ch = b.get("choices") or {}
    if not isinstance(ch, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in ch.items()) or not ch:
        raise ApiError(400, "Escolha o que instalar")
    return ch


def r_install_deps(r):
    inst_guard(r)
    b = r.json()
    return {"job": ENV.start_job(DATA, ENV.detect(DATA, PORT[0], net=False), parse_choices(b), upgrade=bool(b.get("upgrade")))}


def r_install_job(r, jid):
    inst_guard(r)
    v = ENV.job_view(jid, int(r.q.get("from", ["0"])[0]))
    if not v:
        raise ApiError(404, "Trabalho não encontrado")
    if v["status"] != "running":
        probe_engine()
        v["engine"] = ENGINE
    return v


def ensure_workers(n):
    while len(WORKERS) < max(1, int(n)):
        th = threading.Thread(target=worker, daemon=True)
        th.start()
        WORKERS.append(th)


def r_install(r):
    if installed():
        raise ApiError(403, "Já instalado")
    if not rate_ok(r.ip, "install", 10, 600):
        raise ApiError(429, "Muitas tentativas")
    b = r.json()
    if not INSTALL_CODE or not hmac.compare_digest(str(b.get("code", "")).strip().upper(), INSTALL_CODE):
        raise ApiError(403, "Código de instalação incorreto (veja o terminal do servidor ou data/INSTALL_CODE.txt)")
    name, email, pw = str(b.get("admin_name", "")).strip(), str(b.get("admin_email", "")).strip().lower(), str(b.get("admin_password", ""))
    create_root = bool(b.get("create_root"))
    make_admin = bool(name or email or pw) or not create_root
    if make_admin:
        if not name or not valid_email(email):
            raise ApiError(400, "Informe nome e e-mail válidos do administrador")
        if len(pw) < 10:
            raise ApiError(400, "A senha do administrador precisa ter 10 ou mais caracteres")
    if any(not c["ok"] for c in checks() if c["required"]):
        raise ApiError(400, "O ambiente não atende aos requisitos obrigatórios")
    global CFG, DECODE_SLOTS
    reco = ENV.recommend_config(ENV.detect(DATA, PORT[0], net=False))
    CFG = {"site_name": str(b.get("site_name") or "QXMind")[:60], "base_url": str(b.get("base_url") or "").rstrip("/")[:200],
           "secret": secrets.token_hex(32), "public_verify": bool(b.get("public_verify", True)), "allow_requests": True,
           "max_upload_mb": max(1, min(int(b.get("max_upload_mb") or 500), 20000)), "session_hours": max(1, min(int(b.get("session_hours") or 8), 720)),
           "secure_cookies": bool(b.get("secure_cookies", False)), "embed_qr_default": False, "installed_at": utcnow(), "version": VERSION,
           "backup_daily": True, "backup_keep": 14, "workers": max(1, min(int(b.get("workers") or reco["workers"]), 16)), "verify_slots": max(1, min(int(b.get("verify_slots") or reco["verify_slots"]), 32)),
           "job_timeout_min": max(5, min(int(b.get("job_timeout_min") or reco["job_timeout_min"]), 1440)), "metrics_retention_days": max(7, min(int(b.get("metrics_retention_days") or reco["metrics_retention_days"]), 730))}
    conn = db()
    try:
        init_db(conn)
        if make_admin:
            conn.execute("INSERT INTO users(name,email,role,pw,created) VALUES(?,?,?,?,?)", (name, email, "adm", pw_hash(pw), utcnow()))
        if create_root:
            conn.execute("INSERT INTO users(name,email,role,pw,created,username,must_change) VALUES(?,?,?,?,?,?,1)",
                         ("Superusuário root", "root@localhost.local", "adm", pw_hash(DEFAULT_ROOT_PW), utcnow(), "root"))
        log_event(conn, 1, "instalação", "", "sistema instalado" + (" (com superusuário root provisório)" if create_root else ""))
        conn.commit()
    finally:
        conn.close()
    save_cfg()
    open(LOCK_PATH, "w").write(utcnow())
    try:
        os.remove(CODE_PATH)
    except OSError:
        pass
    ENV.activate(DATA)
    refresh_csp()
    probe_engine()
    DECODE_SLOTS = threading.Semaphore(CFG["verify_slots"])
    ensure_workers(CFG["workers"])
    try:
        c2 = db()
        c2.execute("INSERT INTO starts(ts,version) VALUES(?,?)", (utcnow(), VERSION))
        c2.commit()
        c2.close()
        sample_health()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    try:
        rep = run_selfcheck(full=True, live=True, save_as="INSTALL_REPORT.json")
        c3 = db()
        log_event(c3, 1, "verificação", "", "instalação: %s (%d ok, %d atenção, %d falha)" % ("certificado" if rep["certified"] else "NÃO certificado", rep["summary"]["ok"], rep["summary"]["warn"], rep["summary"]["fail"]))
        c3.commit()
        c3.close()
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        rep = {"certified": False, "error": str(e), "results": [], "summary": {"ok": 0, "warn": 0, "fail": 1, "skip": 0}, "groups": []}
    return {"ok": True, "report": rep}


# ----------------------------------------------------------------------------
# rotas: autenticação
# ----------------------------------------------------------------------------
def start_session(r, conn, user):
    tok, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(16)
    conn.execute("INSERT INTO sessions(sid,user_id,csrf,created,expires,ip,ua) VALUES(?,?,?,?,?,?,?)",
                 (hashlib.sha256(tok.encode()).hexdigest(), user["id"], csrf, utcnow(), future(CFG["session_hours"] * 3600), r.ip, (r.h.headers.get("User-Agent") or "")[:200]))
    conn.execute("UPDATE users SET last_login=?,failed=0,lock_until=0 WHERE id=?", (utcnow(), user["id"]))
    r.h.set_cookie = "vsi_sid=%s; HttpOnly; Path=/; SameSite=Lax; Max-Age=%d%s" % (tok, CFG["session_hours"] * 3600, "; Secure" if CFG.get("secure_cookies") else "")
    return csrf


def r_login(r):
    if not rate_ok(r.ip, "login", 20, 300):
        raise ApiError(429, "Muitas tentativas. Aguarde alguns minutos.")
    b = r.json()
    email, pw = str(b.get("email", "")).strip().lower(), str(b.get("password", ""))
    u = r.conn.execute("SELECT * FROM users WHERE email=? OR username=?", (email, email)).fetchone()
    bad = ApiError(401, "E-mail/usuário ou senha incorretos")
    if not u:
        pw_hash(pw or "x")  # equaliza o tempo de resposta
        raise bad
    if u["lock_until"] > time.time():
        raise ApiError(423, "Conta bloqueada por tentativas excessivas. Tente em %d min." % (int(u["lock_until"] - time.time()) // 60 + 1))
    if not u["active"]:
        raise ApiError(403, "Conta desativada. Fale com um administrador.")
    if not pw_check(pw, u["pw"]):
        f = u["failed"] + 1
        r.conn.execute("UPDATE users SET failed=?,lock_until=? WHERE id=?", (0 if f >= 5 else f, time.time() + 300 if f >= 5 else 0, u["id"]))
        log_event(r.conn, u["id"], "login falhou", email)
        r.conn.commit()
        raise bad
    if u["username"] == "root" and u["must_change"] and not is_private_ip(r.ip):
        log_event(r.conn, u["id"], "login bloqueado", email, "senha provisória do root usada fora da rede local (%s)" % r.ip)
        r.conn.commit()
        raise ApiError(403, "O superusuário root, com a senha provisória, só entra pela rede local. Acesse de dentro da rede do servidor ou redefina a senha pelo terminal (vsi_server.py --reset-admin).")
    csrf = start_session(r, r.conn, u)
    log_event(r.conn, u["id"], "login", email)
    r.conn.commit()
    return {"user": public_user(u), "csrf": csrf}


# ---------------------------------------------------------------- entrar com Google / Apple
OAUTH_NEXT = {"gallery": "/static/learn.html", "panel": "/#/dash"}
OAUTH_ERR = {"gallery": "/static/learn.html?login_error=%s", "panel": "/?login_error=%s#/login"}


def oauth_redirect_uri(p):
    return "%s/api/auth/oauth/%s/callback" % ((CFG.get("base_url") or "http://127.0.0.1:%d" % PORT[0]).rstrip("/"), p)


def oauth_cookie(val, age):
    sec = CFG.get("secure_cookies")
    return "vsi_oa=%s; HttpOnly; Path=/api/auth/oauth/; Max-Age=%d; %s" % (val, age, "SameSite=None; Secure" if sec else "SameSite=Lax")


def r_oauth_providers(r):
    out, fb = [], OA.firebase_configured(SECRETS)
    if fb:
        out = [{"id": p, "name": OA.FB_PROVIDERS[p], "via": "firebase"} for p in OA.firebase_provider_ids(SECRETS)]
    have = {x["id"] for x in out}
    out += [{"id": p, "name": OA.PROVIDERS[p]["name"], "via": "oauth"} for p in ("apple", "google") if p not in have and OA.configured(SECRETS, p)]
    out.sort(key=lambda x: ["google", "microsoft", "apple", "github"].index(x["id"]))
    icons = {x["id"]: True for x in out if os.path.isfile(os.path.join(STATIC, "brand", "sso", x["id"] + ".svg"))}
    return {"providers": out, "icons": icons, "magic": bool(MAILER and MAILER.configured()), "firebase": OA.firebase_client_config(SECRETS) if fb else None,
            "redirect_uris": {p: oauth_redirect_uri(p) for p in OA.PROVIDERS}}


def r_firebase_login(r):
    if not rate_ok(r.ip, "oauth", 30, 300):
        raise ApiError(429, "Muitas tentativas. Aguarde alguns minutos.")
    if not OA.firebase_configured(SECRETS):
        raise ApiError(400, "O login pelo Firebase não está configurado")
    b = r.json()
    nxt = b.get("next") if b.get("next") in OAUTH_NEXT else "gallery"
    try:
        claims = OA.verify_firebase(b.get("id_token", ""), SECRETS.get("FIREBASE_PROJECT_ID"))
        u = oauth_user(r.conn, "firebase", claims, str(claims.get("name") or ""))
    except OA.OAuthError as e:
        r.conn.rollback()
        raise ApiError(401, str(e))
    csrf = start_session(r, r.conn, u)
    log_event(r.conn, u["id"], "login", u["email"], "com Firebase (%s)" % claims["provider"][:30])
    r.conn.commit()
    return {"ok": True, "csrf": csrf, "user": public_user(u), "next": "/" if u["must_change"] else OAUTH_NEXT[nxt]}


def r_oauth_start(r, p):
    nxt = (r.q.get("next") or ["gallery"])[0]
    nxt = nxt if nxt in OAUTH_NEXT else "gallery"
    if not OA.configured(SECRETS, p):
        return ("redirect", OAUTH_ERR[nxt] % quote("Entrar com %s ainda não foi configurado pelo administrador." % OA.PROVIDERS[p]["name"]), [])
    if not rate_ok(r.ip, "oauth", 30, 300):
        raise ApiError(429, "Muitas tentativas. Aguarde alguns minutos.")
    st, nonce, bind = OA.new_state(p, nxt)
    return ("redirect", OA.auth_url(SECRETS, p, oauth_redirect_uri(p), st, nonce), [oauth_cookie(bind, OA.STATE_TTL)])


def oauth_user(conn, p, claims, name):
    pname = OA.PROVIDERS[p]["name"] if p in OA.PROVIDERS else "Firebase"
    u = conn.execute("SELECT u.* FROM user_identities i JOIN users u ON u.id=i.user_id WHERE i.provider=? AND i.sub=?", (p, claims["sub"])).fetchone()
    if not u:
        email = claims["email"]
        if not email or not claims["email_verified"] or not valid_email(email):
            raise OA.OAuthError("Sua conta %s não informou um e-mail verificado." % pname)
        u = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not u:
            if str(SECRETS.get("OAUTH_SIGNUP") or "auto").strip().lower() in ("existing", "existentes", "false", "0", "off", "nao", "não"):
                raise OA.OAuthError("Não há conta com o e-mail %s. Use um convite ou solicite acesso." % email)
            nm = (name or claims.get("name") or email.split("@")[0]).strip()[:80] or "Usuário"
            cur = conn.execute("INSERT INTO users(name,email,role,pw,created) VALUES(?,?,?,?,?)", (nm, email, "req", pw_hash(secrets.token_urlsafe(24)), utcnow()))
            u = conn.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
            log_event(conn, u["id"], "cadastro", email, "conta criada ao entrar com %s" % pname)
        conn.execute("INSERT OR IGNORE INTO user_identities(provider,sub,user_id,email,created) VALUES(?,?,?,?,?)", (p, claims["sub"], u["id"], email, utcnow()))
    if not u["active"]:
        raise OA.OAuthError("Conta desativada. Fale com um administrador.")
    return u


def r_oauth_cb(r, p):
    q = {k: v[0] for k, v in r.q.items() if v}
    if r.method == "POST":
        n = int(r.h.headers.get("Content-Length") or 0)
        if n > 65536:
            raise ApiError(413, "Corpo grande demais")
        r.h._body_read = True
        q.update({k: v[0] for k, v in parse_qs(r.h.rfile.read(n).decode("utf-8", "replace")).items() if v})
    m = re.search(r"(?:^|;\s*)vsi_oa=([A-Za-z0-9_\-]+)", r.h.headers.get("Cookie") or "")
    clear, nxt = [oauth_cookie("", 0)], "gallery"
    try:
        if q.get("error"):
            raise OA.OAuthError("Entrada cancelada." if q["error"] in ("access_denied", "user_cancelled_authorize") else "O provedor recusou a entrada (%s)." % q["error"][:40])
        st = OA.take_state(q.get("state"), p, m.group(1) if m else "")
        nxt = st["next"]
        claims = OA.exchange(SECRETS, p, q.get("code", ""), oauth_redirect_uri(p), st["nonce"])
        name = ""
        if q.get("user"):   # a Apple manda o nome só na primeira autorização
            try:
                nj = json.loads(q["user"]).get("name") or {}
                name = ("%s %s" % (nj.get("firstName", ""), nj.get("lastName", ""))).strip()
            except (ValueError, AttributeError):
                pass
        u = oauth_user(r.conn, p, claims, name)
        start_session(r, r.conn, u)
        log_event(r.conn, u["id"], "login", u["email"], "com %s" % OA.PROVIDERS[p]["name"])
        r.conn.commit()
        return ("redirect", "/" if u["must_change"] else OAUTH_NEXT[nxt], clear)
    except OA.OAuthError as e:
        r.conn.rollback()
        return ("redirect", OAUTH_ERR[nxt] % quote(str(e)), clear)


# ---------------------------------------------------------------- link de acesso por e-mail ("continuar com e-mail")
MAGIC_TTL = 900


def r_magic_send(r):
    b = r.json()
    who = str(b.get("email") or "").strip().lower()[:200]
    nxt = b.get("next") if b.get("next") in OAUTH_NEXT else "gallery"
    if not MAILER.configured():
        raise ApiError(400, "O envio de e-mail não está configurado. Entre com a senha.")
    if not who or not rate_ok(r.ip, "magic", 6, 900) or not rate_ok("m:" + who, "magic", 3, 900):
        raise ApiError(429, "Muitos pedidos de link. Aguarde alguns minutos.")
    u = r.conn.execute("SELECT * FROM users WHERE (email=? OR username=?) AND active=1", (who, who)).fetchone()
    if u and valid_email(u["email"]):
        tok = secrets.token_urlsafe(32)
        r.conn.execute("DELETE FROM login_links WHERE expires<?", (time.time(),))
        r.conn.execute("INSERT INTO login_links(token_hash,user_id,next,expires,created) VALUES(?,?,?,?,?)", (hashlib.sha256(tok.encode()).hexdigest(), u["id"], nxt, time.time() + MAGIC_TTL, utcnow()))
        link = "%s/static/learn.html?magic=%s" % ((CFG.get("base_url") or "http://127.0.0.1:%d" % PORT[0]).rstrip("/"), tok)
        txt = ("Olá, %s.\n\nPara entrar no QXMind, abra o link abaixo (vale por 15 minutos e só uma vez):\n%s\n\n"
               "Se você não pediu, ignore esta mensagem: ninguém entra sem abrir o link.") % (u["name"], link)
        htm = ('<p>Olá, %s.</p><p><a href="%s" style="display:inline-block;padding:12px 22px;background:#1c766b;color:#fff;border-radius:999px;text-decoration:none;font-weight:700">Entrar no QXMind</a></p>'
               '<p style="color:#555">O link vale por 15 minutos e só uma vez. Se você não pediu, ignore esta mensagem.</p>') % (html_escape(u["name"]), html_escape(link))
        MAILER.enqueue(r.conn, u["email"], "Seu link de acesso ao QXMind", txt, htm, kind="login")
        log_event(r.conn, u["id"], "login_link", u["email"], "link de acesso enviado")
        r.conn.commit()
        kick_mail()
    return {"ok": True, "message": "Se houver uma conta com esse e-mail, enviamos um link de acesso. Ele vale por 15 minutos."}


def r_magic_confirm(r):
    tok = str(r.json().get("token") or "")
    if not rate_ok(r.ip, "magicc", 20, 900):
        raise ApiError(429, "Muitas tentativas. Aguarde alguns minutos.")
    row = r.conn.execute("SELECT * FROM login_links WHERE token_hash=?", (hashlib.sha256(tok.encode()).hexdigest(),)).fetchone() if 20 <= len(tok) <= 80 else None
    if not row or row["used"] or row["expires"] < time.time():
        raise ApiError(401, "Este link é inválido, já foi usado ou expirou. Peça outro.")
    cur = r.conn.execute("UPDATE login_links SET used=1 WHERE token_hash=? AND used=0", (row["token_hash"],))
    u = r.conn.execute("SELECT * FROM users WHERE id=? AND active=1", (row["user_id"],)).fetchone()
    if cur.rowcount != 1 or not u:
        raise ApiError(401, "Este link é inválido, já foi usado ou expirou. Peça outro.")
    csrf = start_session(r, r.conn, u)
    log_event(r.conn, u["id"], "login", u["email"], "com link por e-mail")
    r.conn.commit()
    return {"ok": True, "csrf": csrf, "user": public_user(u), "next": "/" if u["must_change"] else OAUTH_NEXT.get(row["next"], "/static/learn.html")}


def r_logout(r):
    if r.user:
        r.conn.execute("DELETE FROM sessions WHERE sid=?", (r.user["_sid"],))
        r.conn.commit()
    r.h.set_cookie = "vsi_sid=; HttpOnly; Path=/; SameSite=Lax; Max-Age=0"
    return {"ok": True}


def r_me(r):
    need(r)
    return {"user": public_user(r.user), "csrf": r.csrf}


def r_token_check(r):
    if not rate_ok(r.ip, "tok", 15, 300):
        raise ApiError(429, "Muitas tentativas. Aguarde alguns minutos.")
    t = r.conn.execute("SELECT * FROM invites WHERE token_hash=?", (tok_hash(str(r.json().get("token", ""))),)).fetchone()
    if not t:
        raise ApiError(400, "Token inválido")
    if t["revoked"]:
        raise ApiError(400, "Este token foi revogado")
    if t["used_at"]:
        raise ApiError(400, "Este token já foi usado")
    if t["expires"] < utcnow():
        raise ApiError(400, "Este token expirou")
    return {"valid": True, "role": t["role"], "email": t["email"] or ""}


def r_register(r):
    if not rate_ok(r.ip, "reg", 10, 600):
        raise ApiError(429, "Muitas tentativas")
    b = r.json()
    t = r.conn.execute("SELECT * FROM invites WHERE token_hash=?", (tok_hash(str(b.get("token", ""))),)).fetchone()
    if not t or t["revoked"] or t["used_at"] or t["expires"] < utcnow():
        raise ApiError(400, "Token indisponível")
    name, email, pw = str(b.get("name", "")).strip(), str(b.get("email", "")).strip().lower(), str(b.get("password", ""))
    if t["email"] and t["email"] != email:
        raise ApiError(400, "Este token foi emitido para outro e-mail")
    if not name or not valid_email(email):
        raise ApiError(400, "Informe nome e e-mail válidos")
    if len(pw) < 8:
        raise ApiError(400, "A senha precisa ter 8 ou mais caracteres")
    if r.conn.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
        raise ApiError(409, "Esse e-mail já está cadastrado")
    cur = r.conn.execute("INSERT INTO users(name,email,role,pw,created) VALUES(?,?,?,?,?)", (name[:80], email, t["role"], pw_hash(pw), utcnow()))
    r.conn.execute("UPDATE invites SET used_by=?,used_at=? WHERE id=?", (email, utcnow(), t["id"]))
    u = r.conn.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
    csrf = start_session(r, r.conn, u)
    log_event(r.conn, u["id"], "usuário", email, "conta criada com convite %d" % t["id"])
    r.conn.commit()
    return {"user": public_user(u), "csrf": csrf}


def r_request_access(r):
    if not CFG.get("allow_requests", True) or not rate_ok(r.ip, "req", 5, 3600):
        raise ApiError(429, "Pedidos indisponíveis ou limite atingido")
    b = r.json()
    name, email, why = str(b.get("name", "")).strip()[:80], str(b.get("email", "")).strip().lower(), str(b.get("reason", "")).strip()[:300]
    if not name or not valid_email(email) or len(why) < 5:
        raise ApiError(400, "Informe nome, e-mail válido e o motivo")
    if r.conn.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
        raise ApiError(409, "Esse e-mail já tem conta")
    if r.conn.execute("SELECT 1 FROM access_requests WHERE email=? AND status='pending'", (email,)).fetchone():
        raise ApiError(409, "Já existe um pedido pendente para esse e-mail")
    r.conn.execute("INSERT INTO access_requests(name,email,role,reason,created) VALUES(?,?,?,?,?)", (name, email, "adm" if b.get("role") == "adm" else "req", why, utcnow()))
    log_event(r.conn, None, "pedido", email, "pedido de acesso")
    r.conn.commit()
    return {"ok": True}


def r_password(r):
    need(r)
    b = r.json()
    if not pw_check(str(b.get("old", "")), r.user["pw"]):
        raise ApiError(400, "Senha atual incorreta")
    new = str(b.get("new", ""))
    if len(new) < (10 if r.user["must_change"] else 8):
        raise ApiError(400, "A nova senha precisa ter %d ou mais caracteres" % (10 if r.user["must_change"] else 8))
    if new == DEFAULT_ROOT_PW or new == str(b.get("old", "")):
        raise ApiError(400, "Escolha uma senha diferente da atual/provisória")
    r.conn.execute("UPDATE users SET pw=?,must_change=0 WHERE id=?", (pw_hash(new), r.user["id"]))
    r.conn.execute("DELETE FROM sessions WHERE user_id=? AND sid<>?", (r.user["id"], r.user["_sid"]))
    log_event(r.conn, r.user["id"], "usuário", r.user["email"], "senha alterada")
    r.conn.commit()
    return {"ok": True}


# ----------------------------------------------------------------------------
# rotas: selos
# ----------------------------------------------------------------------------
PUB_FIELDS = "id,public_id,owner_id,owner_name,file_name,orig_sha256,out_sha256,badge_json,purpose,robust,embed_qr,status,created,approved_at,removed_at,restored_at,proc_ms,duration_s,size_mb,verifs,last_verif,error,progress,stage"


def stamp_view(s, adm):
    d = dict(s)
    d["badge"] = json.loads(d.pop("badge_json"))
    if not adm:
        d.pop("orig_sha256", None)
        d.pop("out_sha256", None)
    for k in ("orig_path", "out_path", "manifest"):
        d.pop(k, None)
    if not adm:
        d.pop("hc", None)
        d.pop("auth_id", None)
    d["downloadable"] = bool(s["status"] == "active")
    return d


def get_stamp(r, sid):
    s = r.conn.execute("SELECT * FROM stamps WHERE id=?", (sid,)).fetchone()
    if not s or (r.user["role"] != "adm" and s["owner_id"] != r.user["id"]):
        raise ApiError(404, "Selo não encontrado")
    return s


def r_stamps(r):
    need(r)
    adm = r.user["role"] == "adm"
    q, args = "SELECT %s FROM stamps" % PUB_FIELDS, []
    if not adm:
        q, args = q + " WHERE owner_id=?", [r.user["id"]]
    return {"stamps": [stamp_view(s, adm) for s in r.conn.execute(q + " ORDER BY id DESC LIMIT 500", args).fetchall()]}


def probe_video(path):
    try:
        mi = ENV.media_probe(path)
        v = next((x for x in (mi or {}).get("streams", []) if x["type"] == "video"), None)
        return v, (mi or {}).get("duration")
    except Exception:  # noqa: BLE001
        return None, None


def r_stamp_upload(r):
    need(r)
    if not ENGINE["ok"]:
        raise ApiError(503, "Processamento de vídeo indisponível neste servidor: " + ENGINE["why"])
    try:
        meta = json.loads(unquote(r.h.headers.get("X-Meta") or "{}"))
    except ValueError:
        raise ApiError(400, "Metadados inválidos")
    if not meta.get("declare"):
        raise ApiError(400, "É necessário declarar que você é o autor e responsável pelos dados")
    fname = re.sub(r"[^\w.\- ]", "_", os.path.basename(str(meta.get("fileName", "video.mp4"))))[:120]
    ext = os.path.splitext(fname)[1].lower()
    if ext not in VIDEO_EXT:
        raise ApiError(400, "Formato não aceito. Use: " + ", ".join(sorted(VIDEO_EXT)))
    badge = r.conn.execute("SELECT * FROM badges WHERE id=? AND active=1", (meta.get("badge_id"),)).fetchone()
    if not badge:
        raise ApiError(400, "Escolha um modelo de selo válido")
    robust = meta.get("robust") if meta.get("robust") in ("std", "resize", "crop") else "std"
    pid = "".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(10))
    dest = os.path.join(DATA, "uploads", "orig", pid + ext)
    sha = r.save_body(dest, int(CFG["max_upload_mb"]) * 1048576)
    st_v, dur = probe_video(dest)
    if not st_v:
        os.remove(dest)
        raise ApiError(400, "O arquivo não parece ser um vídeo legível (nenhum fluxo de vídeo encontrado). Verifique se ele abre em um player.")
    adm = r.user["role"] == "adm"
    bj = {"name": badge["name"], "text": badge["text"], "emoji": badge["emoji"], "color": badge["color"], "shape": badge["shape"], "icon": badge["icon"]}
    cur = r.conn.execute("INSERT INTO stamps(public_id,owner_id,owner_name,file_name,orig_path,orig_sha256,badge_id,badge_json,purpose,robust,embed_qr,status,auth_id,created,approved_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (pid, r.user["id"], r.user["name"], fname, dest, sha, badge["id"], json.dumps(bj), str(meta.get("purpose", ""))[:300], robust,
                          ((1 if meta.get("embed_qr") else 0) if adm else int(bool(CFG.get("embed_qr_default")))), "processing" if adm else "pending", r.user["id"] if adm else None, utcnow(), utcnow() if adm else None))
    r.conn.execute("UPDATE stamps SET stage=? WHERE id=?", ("Na fila de processamento" if adm else "Aguardando aprovação de um Autorizador", cur.lastrowid))
    log_event(r.conn, r.user["id"], "emissão" if adm else "solicitação", pid, fname)
    r.conn.commit()
    if adm:
        JOBS.put(cur.lastrowid)
    return {"id": cur.lastrowid, "public_id": pid, "status": "processing" if adm else "pending"}


def r_stamp_action(r, sid, action):
    need(r, "adm")
    s = r.conn.execute("SELECT * FROM stamps WHERE id=?", (sid,)).fetchone()
    if not s:
        raise ApiError(404, "Selo não encontrado")
    st, queue_it = s["status"], False
    if action == "approve" and st == "pending":
        r.conn.execute("UPDATE stamps SET status='processing',auth_id=?,approved_at=?,progress=0,stage='Na fila de processamento' WHERE id=?", (r.user["id"], utcnow(), sid))
        queue_it = True
    elif action == "reject" and st == "pending":
        r.conn.execute("UPDATE stamps SET status='rejected' WHERE id=?", (sid,))
    elif action == "revoke" and st == "active":
        r.conn.execute("UPDATE stamps SET status='revoked',removed_at=? WHERE id=?", (utcnow(), sid))
    elif action == "restore" and st == "revoked":
        r.conn.execute("UPDATE stamps SET status='active',restored_at=? WHERE id=?", (utcnow(), sid))
    elif action == "retry" and st == "failed":
        r.conn.execute("UPDATE stamps SET status='processing',error=NULL,progress=0,stage='Na fila de processamento' WHERE id=?", (sid,))
        queue_it = True
    else:
        raise ApiError(409, "Ação '%s' não permitida no estado '%s'" % (action, st))
    log_event(r.conn, r.user["id"], {"approve": "aprovação", "reject": "rejeição", "revoke": "remoção", "restore": "restauração", "retry": "reprocesso"}[action], s["public_id"], s["owner_name"])
    r.conn.commit()
    if queue_it:
        JOBS.put(sid)  # só depois do commit, senão o worker lê o estado antigo
    return {"ok": True}


def r_stamp_delete(r, sid):
    need(r)
    s = get_stamp(r, sid)
    if r.user["role"] != "adm" and s["status"] not in ("pending", "rejected", "failed"):
        raise ApiError(403, "Só um Autorizador/Admin remove selos já emitidos (use Revogar)")
    for p in (s["orig_path"], s["out_path"]):
        if p and os.path.exists(p):
            os.remove(p)
    r.conn.execute("DELETE FROM stamps WHERE id=?", (sid,))
    log_event(r.conn, r.user["id"], "exclusão", s["public_id"], s["file_name"])
    r.conn.commit()
    return {"ok": True}


def r_stamp_download(r, sid):
    need(r)
    s = get_stamp(r, sid)
    if s["status"] != "active" or not s["out_path"] or not os.path.exists(s["out_path"]):
        raise ApiError(409, "O vídeo com selo ainda não está disponível")
    r.conn.execute("INSERT INTO downloads(ts,stamp_id,user_id,bytes) VALUES(?,?,?,?)", (utcnow(), s["id"], r.user["id"], os.path.getsize(s["out_path"])))
    r.conn.execute("UPDATE stamps SET downloads=downloads+1,last_download=? WHERE id=?", (utcnow(), s["id"]))
    r.conn.commit()
    return ("file", s["out_path"], os.path.splitext(s["file_name"])[0] + "_selo.mp4", "inline" in r.q)


def r_stamp_manifest(r, sid):
    need(r, "adm")
    s = get_stamp(r, sid)
    if not s["manifest"]:
        raise ApiError(409, "Manifesto indisponível")
    return ("bytes", s["manifest"].encode(), os.path.splitext(s["file_name"])[0] + "_manifesto.json", "application/json")


def r_stamp_key(r, sid):
    need(r, "adm")
    s = get_stamp(r, sid)
    if not s["hc"]:
        raise ApiError(409, "Selo ainda não assinado")
    key = "VSI1:" + base64.b64encode(json.dumps({"p": s["public_id"], "h": s["hc"]}).encode()).decode()
    return {"key": key, "public_url": "%s/#/v/%s" % (CFG.get("base_url", ""), s["public_id"])}


def r_unlock(r):
    need(r, "adm")
    try:
        o = json.loads(base64.b64decode(str(r.json().get("key", "")).strip().replace("VSI1:", "")))
    except Exception:
        raise ApiError(400, "Chave inválida")
    s = r.conn.execute("SELECT * FROM stamps WHERE public_id=? AND hc=?", (o.get("p"), o.get("h"))).fetchone()
    if not s:
        raise ApiError(404, "A chave não corresponde a nenhum selo")
    auth = r.conn.execute("SELECT name,email FROM users WHERE id=?", (s["auth_id"],)).fetchone()
    owner = r.conn.execute("SELECT name,email FROM users WHERE id=?", (s["owner_id"],)).fetchone()
    return {"stamp": stamp_view(s, True), "author": dict(owner) if owner else None, "authorizer": dict(auth) if auth else None, "hc": s["hc"]}


# ----------------------------------------------------------------------------
# rotas: verificação pública
# ----------------------------------------------------------------------------
def verify_result(conn, ip, method, st, hash_hit, dct_hit, qr_meta, present_by, t0=None, nbytes=0):
    present = st is not None
    status = (("valid" if st["status"] == "active" else "revoked") if present and st["status"] in ("active", "revoked") else None)
    if present:
        conn.execute("UPDATE stamps SET verifs=verifs+1,last_verif=? WHERE id=?", (utcnow(), st["id"]))
    integrity = ("intact" if hash_hit else "altered") if present else None
    conn.execute("INSERT INTO verifications(ts,ip,method,stamp_id,present,integrity,status,ms,bytes) VALUES(?,?,?,?,?,?,?,?,?)",
                 (utcnow(), ip, method, st["id"] if present else None, int(present), integrity, status, int((time.time() - t0) * 1000) if t0 else None, nbytes))
    conn.commit()
    return {"present": present, "integrity": integrity, "status": status, "ref": st["public_id"] if present else None,
            "layers": {"sha256": bool(hash_hit), "dct": dct_hit, "qr_metadata": qr_meta}, "locked": True,
            "note": None if present else "Nenhum selo reconhecido neste arquivo."}


def r_public_verify(r):
    if not CFG.get("public_verify", True):
        raise ApiError(403, "A verificação pública está desativada")
    if not rate_ok(r.ip, "verify", 20, 60):
        raise ApiError(429, "Muitas verificações. Aguarde um minuto.")
    t0 = time.time()
    ct = (r.h.headers.get("Content-Type") or "").split(";")[0]
    if ct == "application/json":
        h = str(r.json().get("sha256", "")).strip().lower()
        if not re.fullmatch(r"[0-9a-f]{64}", h):
            raise ApiError(400, "Hash inválido")
        st = r.conn.execute("SELECT * FROM stamps WHERE out_sha256=? AND hc IS NOT NULL", (h,)).fetchone()
        return verify_result(r.conn, r.ip, "hash", st, bool(st), None, False, "hash", t0)
    tmp = tempfile.NamedTemporaryFile(delete=False, dir=os.path.join(DATA, "uploads"), suffix=".bin").name
    try:
        sha = r.save_body(tmp, int(CFG["max_upload_mb"]) * 1048576)
        st = r.conn.execute("SELECT * FROM stamps WHERE out_sha256=? AND hc IS NOT NULL", (sha,)).fetchone()
        qr_meta = bool(ENGINE["ok"] and "vsi_qr" in ffprobe_tags(tmp))
        dct = None
        if st is None and ENGINE["ok"]:
            if not DECODE_SLOTS.acquire(timeout=60):
                raise ApiError(503, "Servidor ocupado. Tente novamente.")
            try:
                import vsi_stego as vs
                res = vs.decode(tmp, seal_key(), "dct", None, 24, "auto")
            finally:
                DECODE_SLOTS.release()
            pid = parse_seal(res.get("payload")) if res.get("present") else None
            dct = bool(pid)
            if pid:
                st = r.conn.execute("SELECT * FROM stamps WHERE public_id=? AND hc IS NOT NULL", (pid,)).fetchone()
        elif ENGINE["ok"]:
            dct = True
        return verify_result(r.conn, r.ip, "file", st, bool(st and st["out_sha256"] == sha), dct, qr_meta, "file", t0, int(r.h.headers.get("Content-Length") or 0))
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def r_public_stamp(r, pid):
    st = r.conn.execute("SELECT status,created FROM stamps WHERE public_id=? AND hc IS NOT NULL", (str(pid).upper(),)).fetchone()
    if not st:
        return {"present": False}
    return {"present": True, "status": "valid" if st["status"] == "active" else "revoked", "issued_at": st["created"][:10]}


def r_public_info(r):
    return {"site_name": CFG.get("site_name"), "public_verify": CFG.get("public_verify", True), "engine": ENGINE["ok"],
            "allow_requests": CFG.get("allow_requests", True), "max_upload_mb": CFG.get("max_upload_mb"), "version": VERSION}


# ----------------------------------------------------------------------------
# rotas: modelos de selo
# ----------------------------------------------------------------------------
def badge_clean(b):
    t = str(b.get("text", "")).strip()[:16]
    if not t:
        raise ApiError(400, "Informe o texto do selo")
    col = str(b.get("color", "#7c6cf0"))
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", col):
        col = "#7c6cf0"
    ic = b.get("icon") if isinstance(b.get("icon"), str) and re.match(r"data:image/(png|jpeg|webp);base64,", b.get("icon", "")) and len(b["icon"]) < 400000 else None
    return (str(b.get("name") or t)[:40], t, str(b.get("emoji") or "")[:8], col, b.get("shape") if b.get("shape") in ("pill", "square", "shield") else "pill", ic)


def r_badges(r):
    need(r)
    return {"badges": [dict(b, methods=json.loads(b["methods"])) for b in rows(r.conn.execute("SELECT * FROM badges WHERE active=1 ORDER BY id"))]}


def r_badge_create(r):
    need(r, "adm")
    items = r.json()
    items = items if isinstance(items, list) else [items]
    n = 0
    for b in items[:50]:
        if isinstance(b, dict):
            r.conn.execute("INSERT INTO badges(name,text,emoji,color,shape,icon,methods,created,created_by) VALUES(?,?,?,?,?,?,?,?,?)", badge_clean(b) + ('{"dct":true}', utcnow(), r.user["id"]))
            n += 1
    log_event(r.conn, r.user["id"], "importação", "", "%d modelo(s) de selo" % n)
    r.conn.commit()
    return {"created": n}


def r_badge_delete(r, bid):
    need(r, "adm")
    if r.conn.execute("SELECT COUNT(*) FROM badges WHERE active=1").fetchone()[0] <= 1:
        raise ApiError(409, "Mantenha ao menos um modelo")
    r.conn.execute("UPDATE badges SET active=0 WHERE id=?", (bid,))
    r.conn.commit()
    return {"ok": True}


# ----------------------------------------------------------------------------
# rotas: administração
# ----------------------------------------------------------------------------
def r_stats(r):
    need(r)
    c, adm = r.conn, r.user["role"] == "adm"
    where, a = ("", []) if adm else (" WHERE owner_id=?", [r.user["id"]])
    cnt = {row[0]: row[1] for row in c.execute("SELECT status,COUNT(*) FROM stamps%s GROUP BY status" % where, a)}
    out = {"stamps": cnt, "total": sum(cnt.values())}
    if adm:
        out["requesters"] = rows(c.execute("SELECT owner_name AS name,COUNT(*) AS total,SUM(status='active') AS active,SUM(status IN('pending','processing')) AS waiting,SUM(status='revoked') AS removed,MAX(created) AS last FROM stamps GROUP BY owner_id ORDER BY total DESC LIMIT 50"))
        out["processing"] = dict(c.execute("SELECT COUNT(*) AS videos,COALESCE(SUM(proc_ms),0) AS ms,COALESCE(SUM(duration_s),0) AS seconds,COALESCE(SUM(size_mb),0) AS mb FROM stamps WHERE status IN('active','revoked')").fetchone())
        out["verifications"] = dict(c.execute("SELECT COUNT(*) AS total,SUM(present=0) AS no_seal,SUM(integrity='altered') AS altered FROM verifications").fetchone())
        out["never_verified"] = rows(c.execute("SELECT public_id,file_name,owner_name,created FROM stamps WHERE status='active' AND verifs=0 ORDER BY id DESC LIMIT 30"))
        out["users"] = c.execute("SELECT COUNT(*) FROM users WHERE active=1").fetchone()[0]
        out["pending_requests"] = c.execute("SELECT COUNT(*) FROM access_requests WHERE status='pending'").fetchone()[0]
    else:
        out["verifications"] = {"total": c.execute("SELECT COALESCE(SUM(verifs),0) FROM stamps WHERE owner_id=?", (r.user["id"],)).fetchone()[0]}
    return out


def r_events(r):
    need(r, "adm")
    lim = min(int(r.q.get("limit", ["100"])[0]), 500)
    return {"events": rows(r.conn.execute("SELECT e.ts,e.type,e.ref,e.info,u.name AS user FROM events e LEFT JOIN users u ON u.id=e.user_id ORDER BY e.id DESC LIMIT ?", (lim,)))}


def r_users(r):
    need(r, "adm")
    return {"users": rows(r.conn.execute("SELECT id,name,email,role,active,created,last_login,learn_role,lock_until>? AS locked FROM users ORDER BY id", (time.time(),)))}


def r_user_create(r):
    need(r, "adm")
    b = r.json()
    name, email, pw = str(b.get("name", "")).strip()[:80], str(b.get("email", "")).strip().lower(), str(b.get("password", ""))
    if not name or not valid_email(email) or len(pw) < 8:
        raise ApiError(400, "Informe nome, e-mail válido e senha temporária de 8+ caracteres")
    if r.conn.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
        raise ApiError(409, "E-mail já cadastrado")
    r.conn.execute("INSERT INTO users(name,email,role,pw,created) VALUES(?,?,?,?,?)", (name, email, "adm" if b.get("role") == "adm" else "req", pw_hash(pw), utcnow()))
    log_event(r.conn, r.user["id"], "usuário", email, "criado")
    r.conn.commit()
    return {"ok": True}


def admins_left(c, uid):
    return c.execute("SELECT COUNT(*) FROM users WHERE role='adm' AND active=1 AND id<>?", (uid,)).fetchone()[0]


def r_user_update(r, uid):
    need(r, "adm")
    b, u = r.json(), r.conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not u:
        raise ApiError(404, "Usuário não encontrado")
    role = b.get("role", u["role"])
    active = int(bool(b.get("active", u["active"])))
    if u["role"] == "adm" and u["active"] and (role != "adm" or not active) and not admins_left(r.conn, uid):
        raise ApiError(409, "Mantenha ao menos um administrador ativo")
    if uid == r.user["id"] and not active:
        raise ApiError(409, "Você não pode desativar a própria conta")
    if b.get("password"):
        if len(str(b["password"])) < 8:
            raise ApiError(400, "Senha: mínimo de 8 caracteres")
        r.conn.execute("UPDATE users SET pw=?,failed=0,lock_until=0 WHERE id=?", (pw_hash(b["password"]), uid))
        r.conn.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
    r.conn.execute("UPDATE users SET role=?,active=?,name=? WHERE id=?", ("adm" if role == "adm" else "req", active, str(b.get("name", u["name"]))[:80], uid))
    if b.get("learn_role"):
        if b["learn_role"] not in LEARN_ROLES:
            raise ApiError(400, "Papel inválido na galeria")
        r.conn.execute("UPDATE users SET learn_role=? WHERE id=?", (b["learn_role"], uid))
    if not active:
        r.conn.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
    log_event(r.conn, r.user["id"], "usuário", u["email"], "atualizado")
    r.conn.commit()
    return {"ok": True}


def r_user_delete(r, uid):
    need(r, "adm")
    u = r.conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not u:
        raise ApiError(404, "Usuário não encontrado")
    if uid == r.user["id"] or (u["role"] == "adm" and u["active"] and not admins_left(r.conn, uid)):
        raise ApiError(409, "Não é possível excluir a si mesmo nem o último administrador")
    if r.conn.execute("SELECT 1 FROM stamps WHERE owner_id=?", (uid,)).fetchone():
        raise ApiError(409, "Este usuário possui selos: desative a conta em vez de excluir")
    r.conn.execute("DELETE FROM users WHERE id=?", (uid,))
    log_event(r.conn, r.user["id"], "usuário", u["email"], "excluído")
    r.conn.commit()
    return {"ok": True}


def make_invite(c, by, role, email, days):
    tok = new_invite_token()
    cur = c.execute("INSERT INTO invites(token_hash,role,email,expires,created,created_by) VALUES(?,?,?,?,?,?)",
                    (tok_hash(tok), "adm" if role == "adm" else "req", (email or "").strip().lower() or None, future(max(1, min(int(days or 7), 90)) * 86400), utcnow(), by))
    return tok, cur.lastrowid


def r_invites(r):
    need(r, "adm")
    return {"invites": rows(r.conn.execute("SELECT id,role,email,expires,created,used_by,used_at,revoked FROM invites ORDER BY id DESC LIMIT 100"))}


def r_invite_create(r):
    need(r, "adm")
    b = r.json()
    tok, iid = make_invite(r.conn, r.user["id"], b.get("role"), b.get("email"), b.get("days"))
    log_event(r.conn, r.user["id"], "convite", str(iid), b.get("email") or "")
    r.conn.commit()
    return {"token": tok, "id": iid}


def r_invite_revoke(r, iid):
    need(r, "adm")
    r.conn.execute("UPDATE invites SET revoked=1 WHERE id=?", (iid,))
    r.conn.commit()
    return {"ok": True}


def r_requests(r):
    need(r, "adm")
    return {"requests": rows(r.conn.execute("SELECT * FROM access_requests ORDER BY id DESC LIMIT 100"))}


def r_request_decide(r, rid, action):
    need(r, "adm")
    q = r.conn.execute("SELECT * FROM access_requests WHERE id=? AND status='pending'", (rid,)).fetchone()
    if not q:
        raise ApiError(404, "Pedido não encontrado ou já decidido")
    tok = None
    if action == "approve":
        tok, iid = make_invite(r.conn, r.user["id"], r.json().get("role") or q["role"], q["email"], 7)
        r.conn.execute("UPDATE access_requests SET status='approved',invite_id=?,decided_by=?,decided_at=? WHERE id=?", (iid, r.user["id"], utcnow(), rid))
    else:
        r.conn.execute("UPDATE access_requests SET status='denied',decided_by=?,decided_at=? WHERE id=?", (r.user["id"], utcnow(), rid))
    log_event(r.conn, r.user["id"], "pedido", q["email"], "aprovado" if tok else "recusado")
    r.conn.commit()
    return {"token": tok}


def r_settings_get(r):
    need(r, "adm")
    d = {k: v for k, v in CFG.items() if k != "secret"}
    d["engine"] = ENGINE
    return d


def r_settings_put(r):
    need(r, "adm")
    b = r.json()
    for k, cast in (("site_name", lambda v: str(v)[:60]), ("base_url", lambda v: str(v).rstrip("/")[:200]), ("public_verify", bool), ("allow_requests", bool),
                    ("embed_qr_default", bool), ("secure_cookies", bool), ("max_upload_mb", lambda v: max(1, min(int(v), 20000))), ("session_hours", lambda v: max(1, min(int(v), 720))),
                    ("workers", lambda v: max(1, min(int(v), 16))), ("verify_slots", lambda v: max(1, min(int(v), 32))), ("metrics_retention_days", lambda v: max(7, min(int(v), 730))), ("job_timeout_min", lambda v: max(5, min(int(v), 1440)))):
        if k in b:
            CFG[k] = cast(b[k])
    if "media_origins" in b:
        origins = [o for o in str(b["media_origins"]).replace(",", " ").split()]
        if len(origins) > 10 or any(not ORIGIN_RE.match(o) for o in origins):
            raise ApiError(400, "Origens inválidas: use https://dominio[:porta], até 10, separadas por espaço")
        CFG["media_origins"] = " ".join(origins)
    save_cfg()
    refresh_csp()
    log_event(r.conn, r.user["id"], "configuração", "", "atualizada")
    r.conn.commit()
    return {"ok": True}


def r_backup(r):
    need(r, "adm")
    tmp = os.path.join(DATA, "backup_%d.db" % int(time.time()))
    dst = sqlite3.connect(tmp)
    with dst:
        r.conn.backup(dst)
    dst.close()
    data = open(tmp, "rb").read()
    os.remove(tmp)
    return ("bytes", data, "vsi-backup-%s.db" % time.strftime("%Y%m%d-%H%M"), "application/octet-stream")



# ----------------------------------------------------------------------------
# métricas, saúde do servidor e relatório gerencial
# ----------------------------------------------------------------------------
GROUPS = {"public_verify": "verificação", "stamp_upload": "criação", "stamp_download": "download", "login": "login", "public_stamp": "consulta QR"}
NO_METRIC = {"ping", "health", "install_status"}


def metrics_flusher():
    while True:
        time.sleep(5)
        items = []
        try:
            while len(items) < 5000:
                items.append(MQ.get_nowait())
        except queue.Empty:
            pass
        if items and installed():
            try:
                c = db()
                c.executemany("INSERT INTO metrics(ts,grp,route,status,ms,user_id) VALUES(?,?,?,?,?,?)", items)
                c.commit()
                c.close()
            except Exception:  # noqa: BLE001
                traceback.print_exc()


def mem_pct():
    try:
        m = {}
        for line in open("/proc/meminfo"):
            k, v = line.split(":")
            m[k] = int(v.split()[0])
        return round(100.0 * (1 - m["MemAvailable"] / float(m["MemTotal"])), 1)
    except Exception:  # noqa: BLE001
        return None


def data_size_gb():
    now = time.time()
    if now - DATA_GB[1] > 600:
        total = 0
        for root, _, fs in os.walk(DATA):
            for f in fs:
                try:
                    total += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
        DATA_GB[:] = [total / 1073741824.0, now]
    return DATA_GB[0]


def sample_health(prune=False):
    c = db()
    try:
        with LOCK:
            peak = INFLIGHT[1]
            INFLIGHT[1] = INFLIGHT[0]
        c.execute("INSERT INTO health(ts,load1,cores,mem_pct,disk_free_gb,data_gb,queue_len,inflight_peak,db_mb) VALUES(?,?,?,?,?,?,?,?,?)",
                  (utcnow(), os.getloadavg()[0] if hasattr(os, "getloadavg") else None, os.cpu_count() or 1, mem_pct(), round(shutil.disk_usage(DATA).free / 1073741824.0, 2),
                   round(data_size_gb(), 3), JOBS.qsize(), peak, round(os.path.getsize(DB_PATH) / 1048576.0, 2)))
        if prune:
            cut = future(-int(CFG.get("metrics_retention_days", 90)) * 86400)
            c.execute("DELETE FROM metrics WHERE ts<?", (cut,))
            c.execute("DELETE FROM health WHERE ts<?", (cut,))
        c.commit()
    finally:
        c.close()


def sampler():
    n = 0
    while True:
        if installed():
            try:
                sample_health(prune=(n % 60 == 59))
            except Exception:  # noqa: BLE001
                traceback.print_exc()
            n += 1
            time.sleep(60)
        else:
            time.sleep(5)


def r_health(r):
    d = {"ok": True, "version": VERSION, "uptime_s": int(time.time() - START_TIME), "installed": installed(), "ts": utcnow(), "queue": JOBS.qsize()}
    if r.conn is not None:
        r.conn.execute("SELECT 1").fetchone()
        d["db"] = "ok"
    return d


def r_ping(r):
    need(r)
    now, sid = time.time(), r.user["_sid"]
    last = LAST_PING.get(sid)
    if len(LAST_PING) > 2000:
        LAST_PING.clear()
    if last is None:
        delta = 30
    elif now - last < 10:
        return {"ok": True}
    else:
        delta = min(now - last, 90)
    LAST_PING[sid] = now
    day, ts = utcnow()[:10], utcnow()
    r.conn.execute("INSERT INTO usage_daily(user_id,day,seconds,pings,last_seen) VALUES(?,?,?,1,?) ON CONFLICT(user_id,day) DO UPDATE SET seconds=seconds+?,pings=pings+1,last_seen=?",
                   (r.user["id"], day, int(delta), ts, int(delta), ts))
    r.conn.commit()
    return {"ok": True}


def _pct(v, p):
    if not v:
        return None
    v = sorted(v)
    k = (len(v) - 1) * p / 100.0
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


def _ts(t):
    return calendar.timegm(time.strptime(t[:19], "%Y-%m-%dT%H:%M:%S"))


def r_report(r):
    need(r, "adm")
    days = max(1, min(int(r.q.get("days", ["7"])[0]), 90))
    tz = max(-840, min(int(r.q.get("tz", ["0"])[0]), 840))
    c, now = r.conn, time.time()
    since, off = future(-days * 86400), tz * 60
    today = datetime.utcfromtimestamp(now + off).date()
    labels = [(today - timedelta(days=days - 1 - i)).isoformat() for i in range(days)]
    idx = {d: i for i, d in enumerate(labels)}

    def loc(ts):
        return datetime.utcfromtimestamp(_ts(ts) + off)

    def new_heat():
        return [[0] * 24 for _ in range(7)]

    # --- verificações
    vd, vn, va, hv, vms, vmin = [0] * days, [0] * days, [0] * days, new_heat(), [], {}
    for ts, pr, integ, ms in c.execute("SELECT ts,present,integrity,ms FROM verifications WHERE ts>=?", (since,)):
        l = loc(ts)
        i = idx.get(l.date().isoformat())
        if i is not None:
            vd[i] += 1
            vn[i] += 0 if pr else 1
            va[i] += 1 if integ == "altered" else 0
        hv[(l.weekday() + 1) % 7][l.hour] += 1
        vmin[ts[:16]] = vmin.get(ts[:16], 0) + 1
        if ms is not None:
            vms.append(ms)
    # --- criações
    cd, hc, robust_n = [0] * days, new_heat(), {}
    for ts, rb in c.execute("SELECT created,robust FROM stamps WHERE created>=?", (since,)):
        l = loc(ts)
        i = idx.get(l.date().isoformat())
        if i is not None:
            cd[i] += 1
        hc[(l.weekday() + 1) % 7][l.hour] += 1
        robust_n[rb] = robust_n.get(rb, 0) + 1
    # --- conversão
    conv = c.execute("SELECT proc_ms,duration_s,size_mb,queue_ms,robust,approved_at FROM stamps WHERE proc_ms IS NOT NULL AND approved_at>=?", (since,)).fetchall()
    pm = [x[0] for x in conv]
    qm = [x[3] for x in conv if x[3] is not None]
    vid_s, pdays, by_rb = sum(x[1] or 0 for x in conv), [0.0] * days, {}
    for x in conv:
        i = idx.get(loc(x[5]).date().isoformat())
        if i is not None:
            pdays[i] += (x[1] or 0) / 60.0
        by_rb.setdefault(x[4], []).append(x[0])
    failed = c.execute("SELECT COUNT(*) FROM stamps WHERE status='failed' AND created>=?", (since,)).fetchone()[0]
    conversion = {"count": len(conv), "failed": failed, "avg_s": (sum(pm) / len(pm) / 1000.0) if pm else None, "median_s": (_pct(pm, 50) or 0) / 1000.0 if pm else None,
                  "p95_s": (_pct(pm, 95) or 0) / 1000.0 if pm else None, "avg_queue_s": (sum(qm) / len(qm) / 1000.0) if qm else None,
                  "max_queue_s": (max(qm) / 1000.0) if qm else None, "rtf": (vid_s / (sum(pm) / 1000.0)) if pm and sum(pm) else None,
                  "video_minutes": vid_s / 60.0, "mb": sum(x[2] or 0 for x in conv), "fail_rate": (failed / float(len(conv) + failed) * 100.0) if (len(conv) + failed) else 0.0,
                  "by_mode": {k: round(sum(v) / len(v) / 1000.0, 2) for k, v in by_rb.items()}, "robust_n": robust_n, "per_day_video_min": [round(x, 2) for x in pdays]}
    # --- downloads
    dd, dl_bytes = [0] * days, 0
    for ts, b in c.execute("SELECT ts,bytes FROM downloads WHERE ts>=?", (since,)):
        i = idx.get(loc(ts).date().isoformat())
        if i is not None:
            dd[i] += 1
        dl_bytes += b or 0
    top_dl = rows(c.execute("SELECT s.public_id,s.file_name,s.owner_name,COUNT(*) n,MAX(d.ts) last FROM downloads d JOIN stamps s ON s.id=d.stamp_id WHERE d.ts>=? GROUP BY s.id ORDER BY n DESC LIMIT 10", (since,)))
    top_v = rows(c.execute("SELECT s.public_id,s.file_name,s.owner_name,s.status,COUNT(*) n,SUM(v.integrity='altered') altered,MAX(v.ts) last,AVG(v.ms) avg_ms FROM verifications v JOIN stamps s ON s.id=v.stamp_id WHERE v.ts>=? GROUP BY s.id ORDER BY n DESC LIMIT 10", (since,)))
    tv = sum(vd)
    for x in top_v:
        x["share"] = round(100.0 * x["n"] / tv, 1) if tv else 0
        x["per_week"] = round(x["n"] / (days / 7.0), 1)
    # --- usuários
    dls = dict(c.execute("SELECT user_id,COUNT(*) FROM downloads WHERE ts>=? GROUP BY user_id", (since,)).fetchall())
    crs = dict(c.execute("SELECT owner_id,COUNT(*) FROM stamps WHERE created>=? GROUP BY owner_id", (since,)).fetchall())
    lgs = dict(c.execute("SELECT user_id,COUNT(*) FROM events WHERE type='login' AND ts>=? GROUP BY user_id", (since,)).fetchall())
    users = []
    for u in c.execute("SELECT u.id,u.name,u.role,COALESCE(SUM(d.seconds),0) sec,COUNT(d.day) active_days,MAX(d.last_seen) last_seen FROM users u LEFT JOIN usage_daily d ON d.user_id=u.id AND d.day>=? GROUP BY u.id ORDER BY sec DESC", (since[:10],)).fetchall():
        users.append({"name": u["name"], "role": u["role"], "seconds": u["sec"], "active_days": u["active_days"], "last_seen": u["last_seen"], "created": crs.get(u["id"], 0), "downloads": dls.get(u["id"], 0), "logins": lgs.get(u["id"], 0)})
    # --- desempenho (tempo de resposta)
    M = c.execute("SELECT ts,grp,route,status,ms FROM metrics WHERE ts>=? LIMIT 400000", (since,)).fetchall()
    by_route, hour_ms, hour_n, per_min = {}, [[] for _ in range(24)], [0] * 24, {}
    e5 = e4 = 0
    for ts, grp, route, st, ms in M:
        rr = by_route.setdefault(route, {"grp": grp, "ms": [], "e4": 0, "e5": 0})
        rr["ms"].append(ms)
        if st >= 500:
            rr["e5"] += 1
            e5 += 1
        elif st >= 400:
            rr["e4"] += 1
            e4 += 1
        h = loc(ts).hour
        hour_n[h] += 1
        if grp in ("api", "verificação", "login", "consulta QR"):
            hour_ms[h].append(ms)
        per_min[ts[:16]] = per_min.get(ts[:16], 0) + 1
    routes = sorted(({"route": k, "grp": v["grp"], "n": len(v["ms"]), "avg": sum(v["ms"]) / len(v["ms"]), "p50": _pct(v["ms"], 50), "p95": _pct(v["ms"], 95), "max": max(v["ms"]), "e4": v["e4"], "e5": v["e5"]} for k, v in by_route.items()), key=lambda x: -x["n"])
    resp_all = [ms for h in hour_ms for ms in h]
    perf = {"routes": routes, "requests": len(M), "e4": e4, "e5": e5, "hour_labels": list(range(24)), "hour_p50": [_pct(h, 50) for h in hour_ms], "hour_p95": [_pct(h, 95) for h in hour_ms], "hour_requests": hour_n,
            "peak_req_min": max(per_min.values()) if per_min else 0, "peak_verify_min": max(vmin.values()) if vmin else 0, "p95_all": _pct(resp_all, 95), "p50_all": _pct(resp_all, 50),
            "verify_p50": _pct(vms, 50), "verify_p95": _pct(vms, 95), "verify_avg": (sum(vms) / len(vms)) if vms else None}
    # --- disponibilidade e recursos
    H = c.execute("SELECT * FROM health WHERE ts>=? ORDER BY ts", (since,)).fetchall()
    outages, down = [], 0
    for a, b in zip(H, H[1:]):
        gap = _ts(b["ts"]) - _ts(a["ts"])
        if gap > 150:
            outages.append({"from": a["ts"], "to": b["ts"], "seconds": int(gap - 60)})
            down += gap - 60
    first = max(_ts(since), _ts(H[0]["ts"])) if H else now
    expected = now - first
    availability = max(0.0, min(100.0, 100.0 * (1 - down / expected))) if expected > 600 else None
    starts = [x[0] for x in c.execute("SELECT ts FROM starts WHERE ts>=? ORDER BY ts", (since,))]
    load_h = [[] for _ in range(24)]
    for x in H:
        if x["load1"] is not None:
            load_h[loc(x["ts"]).hour].append(x["load1"] / float(x["cores"] or 1))
    step = max(1, (len(H) + 239) // 240)
    samples = [{"ts": x["ts"], "load": (x["load1"] / float(x["cores"] or 1)) if x["load1"] is not None else None, "mem": x["mem_pct"], "queue": x["queue_len"], "inflight": x["inflight_peak"], "disk": x["disk_free_gb"]} for x in H[::step]]
    growth = None
    if len(H) >= 2 and H[-1]["data_gb"] is not None and H[0]["data_gb"] is not None:
        span = (_ts(H[-1]["ts"]) - _ts(H[0]["ts"])) / 86400.0
        growth = (H[-1]["data_gb"] - H[0]["data_gb"]) / span if span > 0.04 else None
    disk_free = H[-1]["disk_free_gb"] if H else None
    health = {"availability": availability, "monitored_hours": expected / 3600.0 if H else 0, "outages": outages[-20:], "restarts": starts, "uptime_s": int(now - START_TIME), "samples": samples, "cores": (H[-1]["cores"] if H else os.cpu_count()),
              "peak_load": max([x["load1"] / float(x["cores"] or 1) for x in H if x["load1"] is not None] or [None]) if H else None, "peak_mem": max([x["mem_pct"] for x in H if x["mem_pct"] is not None] or [None]) if H else None,
              "max_queue": max([x["queue_len"] or 0 for x in H] or [0]), "max_inflight": max([x["inflight_peak"] or 0 for x in H] or [0]), "disk_free_gb": disk_free, "data_gb": H[-1]["data_gb"] if H else None,
              "growth_gb_day": growth, "days_left": (disk_free / growth) if growth and growth > 0.001 and disk_free is not None else None, "db_mb": H[-1]["db_mb"] if H else None,
              "load_by_hour": [(sum(h) / len(h)) if h else None for h in load_h]}
    usage_total = sum(u["seconds"] for u in users)
    kpi = {"created": sum(cd), "verifs": tv, "verifs_per_day": tv / float(days), "downloads": sum(dd), "download_gb": dl_bytes / 1073741824.0, "conv_avg_s": conversion["avg_s"], "conv_p95_s": conversion["p95_s"], "queue_avg_s": conversion["avg_queue_s"],
           "fail_rate": conversion["fail_rate"], "active_users": sum(1 for u in users if u["seconds"] > 0), "usage_hours": usage_total / 3600.0, "availability": availability, "verify_p95_ms": perf["verify_p95"],
           "resp_p95_ms": perf["p95_all"], "err5xx_pct": (100.0 * e5 / len(M)) if M else 0.0, "no_seal_pct": (100.0 * sum(vn) / tv) if tv else 0.0, "altered_pct": (100.0 * sum(va) / tv) if tv else 0.0,
           "stamps_active": c.execute("SELECT COUNT(*) FROM stamps WHERE status='active'").fetchone()[0]}
    rec = recommend(kpi, conversion, perf, health, days)
    return {"period": {"days": days, "since": since, "tz": tz, "generated": utcnow()}, "kpi": kpi, "daily": {"labels": labels, "verifs": vd, "no_seal": vn, "altered": va, "created": cd, "downloads": dd},
            "heat": {"verifs": hv, "created": hc}, "conversion": conversion, "perf": perf, "health": health, "top_verified": top_v, "top_downloaded": top_dl, "users": users,
            "settings": {"workers": CFG.get("workers", 1), "verify_slots": CFG.get("verify_slots", 2)}, "recommendations": rec}


def recommend(k, conv, perf, hl, days):
    out = []

    def add(level, title, detail):
        out.append({"level": level, "title": title, "detail": detail})

    av = k["availability"]
    if av is None:
        add("info", "Disponibilidade", "Ainda há pouco histórico de monitoramento (menos de 10 minutos). Os indicadores melhoram com o uso.")
    elif av < 99.0:
        add("crit", "Disponibilidade baixa (%.2f%%)" % av, "Houve %d queda(s)/reinício(s) no período. Coloque o serviço sob systemd/supervisor com reinício automático e investigue as causas nos logs." % max(len(hl["outages"]), len(hl["restarts"])))
    elif av < 99.9:
        add("warn", "Disponibilidade %.2f%%" % av, "Abaixo de 99,9%%. Verifique as quedas listadas e considere monitoramento externo em /api/health.")
    else:
        add("ok", "Disponibilidade %.2f%%" % av, "Servidor estável no período monitorado.")
    v95 = perf["verify_p95"]
    if v95 is not None:
        lvl = "crit" if v95 > 3000 else "warn" if v95 > 1500 else "ok"
        add(lvl, "Verificação: p95 de %.0f ms" % v95, "Acima de 3 s o visitante percebe lentidão: aumente 'verify_slots' e a CPU, ou limite o tamanho dos arquivos enviados." if lvl != "ok" else "Tempo de resposta da verificação adequado.")
        avg = perf["verify_avg"] or 1
        cap = 60000.0 / avg * float(CFG.get("verify_slots", 2))
        if perf["peak_verify_min"] > 0.6 * cap:
            add("warn", "Pico de verificações perto da capacidade", "Pico de %d verificações/min contra capacidade estimada de ~%.0f/min (%d vagas simultâneas). Aumente 'verify_slots' e os núcleos de CPU." % (perf["peak_verify_min"], cap, CFG.get("verify_slots", 2)))
    q = k["queue_avg_s"]
    if q is not None:
        lvl = "crit" if q > 600 else "warn" if q > 120 else "ok"
        add(lvl, "Fila de conversão: média de %s" % ("%.0f s" % q if q < 120 else "%.1f min" % (q / 60.0)), "Vídeos esperam muito para começar. Suba 'workers' (processos de conversão em paralelo) e CPU." if lvl != "ok" else "Fila curta: a capacidade de conversão acompanha a demanda.")
    if conv["rtf"] is not None and conv["rtf"] < 0.5:
        add("warn", "Conversão lenta (%.2f× tempo real)" % conv["rtf"], "O servidor leva mais que o dobro da duração do vídeo para selá-lo. Mais núcleos, CPU mais rápida ou resolução de entrada menor ajudam.")
    elif conv["rtf"] is not None:
        add("ok", "Velocidade de conversão: %.2f× tempo real" % conv["rtf"], "Cada minuto de vídeo leva ~%.1f s para ser selado." % (60.0 / conv["rtf"]))
    if k["fail_rate"] > 5:
        add("warn", "Falhas de conversão: %.1f%%" % k["fail_rate"], "Veja a lista de selos com status 'Falhou' (motivo na tela) e a pasta de logs do servidor.")
    pl = hl["peak_load"]
    if pl is not None:
        lvl = "crit" if pl > 1.0 else "warn" if pl > 0.7 else "ok"
        add(lvl, "CPU: pico de carga %.0f%% da capacidade" % (pl * 100), "Carga acima de 70% nos picos: reserve mais núcleos ou separe o processamento em outro servidor." if lvl != "ok" else "Folga de CPU nos picos.")
    pm = hl["peak_mem"]
    if pm is not None and pm > 80:
        add("crit" if pm > 90 else "warn", "Memória: pico de %.0f%%" % pm, "Aumente a RAM ou reduza 'workers'/'verify_slots'.")
    if hl["days_left"] is not None:
        d = hl["days_left"]
        add("crit" if d < 30 else "warn" if d < 90 else "ok", "Disco: ~%.0f dias até encher" % d, "Crescimento de %.2f GB/dia e %.1f GB livres. Planeje mais armazenamento ou rotina de limpeza de originais antigos." % (hl["growth_gb_day"], hl["disk_free_gb"]))
    elif hl["disk_free_gb"] is not None and hl["disk_free_gb"] < 5:
        add("crit", "Pouco espaço em disco (%.1f GB)" % hl["disk_free_gb"], "Libere espaço ou amplie o volume dos dados.")
    if k["err5xx_pct"] > 1:
        add("crit", "Erros do servidor: %.2f%% das requisições" % k["err5xx_pct"], "Verifique o log do serviço (tracebacks) e os limites de memória/disco.")
    elif k["err5xx_pct"] > 0.2:
        add("warn", "Erros do servidor: %.2f%%" % k["err5xx_pct"], "Poucos, mas vale conferir o log.")
    if not any(x["level"] in ("warn", "crit") for x in out):
        add("ok", "Infraestrutura adequada à demanda atual", "Nenhum indicador pede ampliação. Reavalie ao crescer o número de usuários ou de verificações.")
    return out


def r_admin_env(r):
    need(r, "adm")
    probe_engine()
    d = env_report(net=r.q.get("net", ["1"])[0] != "0")
    d["current"] = {k: CFG.get(k) for k in ("workers", "verify_slots", "max_upload_mb", "job_timeout_min", "metrics_retention_days", "session_hours")}
    d["engine"] = ENGINE
    return d


def r_admin_deps(r):
    need(r, "adm")
    b = r.json()
    jid = ENV.start_job(DATA, ENV.detect(DATA, PORT[0], net=False), parse_choices(b), upgrade=bool(b.get("upgrade")))
    log_event(r.conn, r.user["id"], "dependências", jid, ",".join("%s=%s" % kv for kv in parse_choices(b).items()))
    r.conn.commit()
    return {"job": jid}


def r_admin_job(r, jid):
    need(r, "adm")
    v = ENV.job_view(jid, int(r.q.get("from", ["0"])[0]))
    if not v:
        raise ApiError(404, "Trabalho não encontrado")
    if v["status"] != "running":
        probe_engine()
        v["engine"] = ENGINE
    return v


def r_admin_autoconfig(r):
    need(r, "adm")
    global DECODE_SLOTS
    reco = ENV.recommend_config(ENV.detect(DATA, PORT[0], net=False))
    for k in ("workers", "verify_slots", "max_upload_mb", "job_timeout_min", "metrics_retention_days"):
        CFG[k] = reco[k]
    save_cfg()
    DECODE_SLOTS = threading.Semaphore(CFG["verify_slots"])
    ensure_workers(CFG["workers"])
    log_event(r.conn, r.user["id"], "configuração", "", "ajuste automático aos recursos do servidor")
    r.conn.commit()
    return {"applied": {k: CFG[k] for k in ("workers", "verify_slots", "max_upload_mb", "job_timeout_min", "metrics_retention_days")}, "why": reco["why"]}



# ----------------------------------------------------------------------------
# galeria educacional (QXMind): dados compartilhados, dados por usuário e vídeos no servidor
# ----------------------------------------------------------------------------
LEARN_ROLES = ("admin", "author", "prof", "resident", "intern", "other")
LEARN_WRITERS = ("admin", "author", "prof")
REL_TYPES = ("prerequisite", "variation", "next", "complication", "outcome_good", "outcome_bad")
FID_RE = re.compile(r"^c[a-z0-9]{3,20}$")


def learn_role(u):
    try:
        lr = u["learn_role"]
    except (KeyError, IndexError):
        lr = None
    return lr if lr in LEARN_ROLES else ("admin" if u["role"] == "adm" else "other")


def get_doc(conn, scope, owner=0):
    row = conn.execute("SELECT version,data FROM learn_state WHERE scope=? AND owner=?", (scope, owner)).fetchone()
    return (row["version"], json.loads(row["data"])) if row else (0, {})


def put_doc(conn, scope, owner, version, data):
    conn.execute("INSERT INTO learn_state(scope,owner,version,data,updated) VALUES(?,?,?,?,?) ON CONFLICT(scope,owner) DO UPDATE SET version=excluded.version,data=excluded.data,updated=excluded.updated",
                 (scope, owner, version, json.dumps(data, ensure_ascii=False), utcnow()))


def clean_video(v, owner):
    v = {k: x for k, x in v.items() if k not in ("sealInfo", "seal", "_prepped", "_prepKey", "views")}
    v["owner"] = owner
    if v.get("kind") == "file":
        src = v.get("src")
        v["src"] = src if isinstance(src, str) and (src.startswith("/api/learn/files/") or re.match(r"^https?://", src)) else None
    if len(json.dumps(v)) > 600000:
        raise ApiError(413, "Registro de vídeo grande demais")
    return v


def apply_changes(doc, ch, u):
    """Aplica as mudanças enviadas pelo cliente ao documento compartilhado, checando a permissão de cada item."""
    role, uid = learn_role(u), "s%d" % u["id"]   # identificação textual, a mesma usada pela galeria
    adm, writer = role == "admin", role in LEARN_WRITERS
    rej, doc = [], json.loads(json.dumps(doc))
    ch = ch if isinstance(ch, dict) else {}
    # --- vídeos enviados
    custom = {v["id"]: v for v in doc.get("custom", [])}
    c = ch.get("custom") or {}
    for v in c.get("up", []):
        if not isinstance(v, dict) or not FID_RE.match(str(v.get("id", ""))):
            continue
        old = custom.get(v["id"])
        if old is None:
            if writer:
                custom[v["id"]] = clean_video(v, uid)
            else:
                rej.append("seu perfil não pode publicar vídeos")
        elif adm or old.get("owner") == uid:
            custom[v["id"]] = clean_video(v, old.get("owner", uid))
        else:
            rej.append("só o dono ou um administrador edita o vídeo " + v["id"])
    for vid in c.get("del", []):
        old = custom.get(vid)
        if old and (adm or old.get("owner") == uid):
            del custom[vid]
            fr = ROWCONN[0].execute("SELECT path FROM learn_files WHERE fid=?", (vid,)).fetchone()
            if fr:
                try:
                    os.remove(fr["path"])
                except OSError:
                    pass
                ROWCONN[0].execute("DELETE FROM learn_files WHERE fid=?", (vid,))
        elif old:
            rej.append("só o dono ou um administrador exclui o vídeo " + vid)
    doc["custom"] = list(custom.values())
    # --- ajustes em vídeos de demonstração (visibilidade, decisões, tags)
    o = ch.get("ovr") or {}
    if o.get("set"):
        if writer:
            doc.setdefault("ovr", {}).update({k: v for k, v in o["set"].items() if isinstance(v, dict) and len(json.dumps(v)) < 200000})
        else:
            rej.append("seu perfil não edita vídeos")
    # --- relações do grafo
    e = ch.get("edges") or {}
    keyf = lambda x: "%s|%s|%s" % (x.get("a"), x.get("b"), x.get("type"))
    if e.get("add") or e.get("del"):
        if writer:
            cur = {keyf(x): x for x in doc.get("edges", [])}
            for x in e.get("del", []):
                cur.pop(keyf(x), None)
            for x in e.get("add", []):
                if isinstance(x, dict) and x.get("type") in REL_TYPES and isinstance(x.get("a"), str) and isinstance(x.get("b"), str) and len(x["a"]) < 40 and len(x["b"]) < 40:
                    cur[keyf(x)] = {"a": x["a"], "b": x["b"], "type": x["type"]}
            doc["edges"] = list(cur.values())
        else:
            rej.append("seu perfil não edita o fluxograma")
    # --- comentários: qualquer usuário comenta, curte e responde; só o autor/administrador exclui
    cm = {x["id"]: x for x in doc.get("comments", [])}
    k = ch.get("comments") or {}
    for x in k.get("up", []):
        if not isinstance(x, dict) or not re.match(r"^[A-Za-z0-9_-]{3,40}$", str(x.get("id", ""))):
            continue
        old = cm.get(x["id"])
        text = str(x.get("text", ""))[:2000]
        if old is None:
            if text.strip():
                cm[x["id"]] = {"id": x["id"], "vid": str(x.get("vid", ""))[:40], "user": uid, "name": u["name"], "t": max(0, int(x.get("t", 0) or 0)), "text": text, "ts": utcnow(), "likes": 0, "replies": []}
        else:
            nl = int(x.get("likes", 0) or 0)
            if nl > old.get("likes", 0):
                old["likes"] = old.get("likes", 0) + 1
            reps = x.get("replies") or []
            for rp in reps[len(old.get("replies", [])):][:5]:
                old.setdefault("replies", []).append({"name": u["name"], "text": str(rp.get("text", ""))[:1000], "ts": utcnow()})
    for cid in k.get("del", []):
        old = cm.get(cid)
        if old and (adm or old.get("user") == uid):
            del cm[cid]
        elif old:
            rej.append("só o autor do comentário ou um administrador o exclui")
    doc["comments"] = list(cm.values())
    # --- selos de autenticidade
    s = ch.get("seals") or {}
    seals = doc.setdefault("seals", {})
    for vid, val in (s.get("set") or {}).items():
        if not isinstance(val, dict):
            continue
        old, mine = seals.get(vid), custom.get(vid)
        if old is None:
            if adm or (writer and mine and mine.get("owner") == uid):
                seals[vid] = val
            else:
                rej.append("seu perfil não emite selo para " + vid)
        elif adm:
            seals[vid] = val
        elif mine and mine.get("owner") == uid and {k2: v2 for k2, v2 in val.items() if k2 not in ("verified", "verifiedAt")} == {k2: v2 for k2, v2 in old.items() if k2 not in ("verified", "verifiedAt")}:
            seals[vid] = val
        else:
            rej.append("só um administrador altera o selo de " + vid)
    # --- configurações, complicações e níveis (administrador)
    for name in ("settings", "kb", "levels"):
        if name in ch:
            if adm and len(json.dumps(ch[name])) < 400000:
                doc[name] = ch[name]
            else:
                rej.append("somente administradores alteram " + name)
    return doc, rej


ROWCONN = [None]


def r_learn_state(r):
    need(r)
    v, sh = get_doc(r.conn, "shared")
    qv = r.q.get("v", [""])[0]
    if qv.isdigit() and int(qv) == v and v:
        return {"changed": False, "v": v}
    uv, ud = get_doc(r.conn, "user", r.user["id"])
    return {"changed": True, "shared": {"v": v, "data": sh}, "user": {"v": uv, "data": ud}, "me": {"id": r.user["id"], "name": r.user["name"], "email": r.user["email"], "role": learn_role(r.user)}}


def r_learn_sync(r):
    need(r)
    b = r.json()
    ROWCONN[0] = r.conn
    v, doc = get_doc(r.conn, "shared")
    if b.get("init"):
        if learn_role(r.user) != "admin":
            raise ApiError(403, "Somente um administrador inicializa a galeria")
        if v:
            return {"v": v, "data": doc, "rejected": [], "initialized": False}
        doc = {k: x for k, x in (b["init"] or {}).items() if k in ("edges", "comments", "seals", "settings", "kb", "levels") and len(json.dumps(x)) < 600000}
        doc["custom"], doc["ovr"] = [], {}
        put_doc(r.conn, "shared", 0, 1, doc)
        log_event(r.conn, r.user["id"], "galeria", "", "inicializada")
        r.conn.commit()
        return {"v": 1, "data": doc, "rejected": [], "initialized": True}
    new, rej = apply_changes(doc, b.get("changes"), r.user)
    if new != doc:
        v += 1
        put_doc(r.conn, "shared", 0, v, new)
    r.conn.commit()
    return {"v": v, "data": new, "rejected": rej}


def r_learn_user(r):
    need(r)
    b = r.json()
    data = b.get("data")
    if not isinstance(data, dict) or len(json.dumps(data)) > 500000:
        raise ApiError(400, "Dados inválidos")
    keep = {k: data[k] for k in ("fav", "prog", "hist", "follows", "playlists", "consent", "sim", "maps", "authorId") if k in data}
    v, _ = get_doc(r.conn, "user", r.user["id"])
    put_doc(r.conn, "user", r.user["id"], v + 1, keep)
    r.conn.commit()
    return {"v": v + 1}


def r_learn_file_put(r, fid):
    need(r)
    if learn_role(r.user) not in LEARN_WRITERS:
        raise ApiError(403, "Seu perfil não pode enviar vídeos")
    ext = "." + re.sub(r"[^a-z0-9]", "", r.q.get("ext", ["mp4"])[0].lower())
    if ext not in VIDEO_EXT:
        raise ApiError(400, "Formato não aceito")
    old = r.conn.execute("SELECT * FROM learn_files WHERE fid=?", (fid,)).fetchone()
    if old and old["owner"] != r.user["id"] and learn_role(r.user) != "admin":
        raise ApiError(403, "Esse arquivo pertence a outro usuário")
    dest = os.path.join(DATA, "uploads", "learn", fid + ext)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    sha = r.save_body(dest, int(CFG["max_upload_mb"]) * 1048576)
    if old and old["path"] != dest and os.path.exists(old["path"]):
        os.remove(old["path"])
    r.conn.execute("INSERT INTO learn_files(fid,owner,path,size,sha256,created) VALUES(?,?,?,?,?,?) ON CONFLICT(fid) DO UPDATE SET path=excluded.path,size=excluded.size,sha256=excluded.sha256", (fid, r.user["id"], dest, os.path.getsize(dest), sha, utcnow()))
    log_event(r.conn, r.user["id"], "galeria", fid, "vídeo enviado (%d MB)" % (os.path.getsize(dest) // 1048576))
    r.conn.commit()
    return {"id": fid, "sha256": sha, "size": os.path.getsize(dest), "src": "/api/learn/files/" + fid}


def r_learn_file_get(r, fid):
    need(r)
    f = r.conn.execute("SELECT * FROM learn_files WHERE fid=?", (fid,)).fetchone()
    if not f or not os.path.exists(f["path"]):
        raise ApiError(404, "Arquivo não encontrado")
    _, doc = get_doc(r.conn, "shared")
    vid = next((x for x in doc.get("custom", []) if x.get("fileId") == fid or x.get("id") == fid), None)
    if not (f["owner"] == r.user["id"] or learn_role(r.user) == "admin" or (vid and vid.get("vis") == "public")):
        raise ApiError(403, "Vídeo privado")
    return ("file", f["path"], os.path.basename(f["path"]), True)



# ----------------------------------------------------------------------------
# backup, verificação de prontidão (certificado), instalação automática
# ----------------------------------------------------------------------------
BG = []


def backup_dir():
    return os.path.join(DATA, "backups")


def make_backup(dest=None, keep=None):
    """Cópia consistente do banco (API de backup do SQLite) + config.json (guarda a chave dos selos); mantém as N mais recentes."""
    d = dest or backup_dir()
    os.makedirs(d, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    path = os.path.join(d, "vsi-%s.db" % stamp)
    n = 1
    while os.path.exists(path):
        n += 1
        path = os.path.join(d, "vsi-%s-%d.db" % (stamp, n))
    src, dst = sqlite3.connect(DB_PATH, timeout=30), sqlite3.connect(path)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    cfgp = path.replace(".db", ".config.json")
    shutil.copy2(CFG_PATH, cfgp)
    sp = os.path.join(DATA, "secrets.json")
    extra_files = []
    if os.path.exists(sp):                       # credenciais das integrações (IA, e-mail, vídeo)
        extra_files.append(path.replace(".db", ".secrets.json"))
        shutil.copy2(sp, extra_files[0])
    for p in [path, cfgp] + extra_files:
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass
    keep = int(keep or CFG.get("backup_keep", 14))
    olds = sorted(f for f in os.listdir(d) if f.startswith("vsi-") and f.endswith(".db"))
    for f in olds[:-keep]:
        for suffix in (".db", ".config.json", ".secrets.json"):
            try:
                os.remove(os.path.join(d, f.replace(".db", suffix)))
            except OSError:
                pass
    return path


def backup_loop():
    """Backup diário automático (a cada 10 min confere se a última cópia tem mais de 24 h)."""
    while True:
        time.sleep(600)
        try:
            if installed() and CFG.get("backup_daily", True):
                d = backup_dir()
                files = sorted(f for f in os.listdir(d) if f.endswith(".db")) if os.path.isdir(d) else []
                if not files or time.time() - os.path.getmtime(os.path.join(d, files[-1])) > 86400:
                    make_backup()
        except Exception:  # noqa: BLE001
            traceback.print_exc()


def selfcheck_ctx(live=True):
    tables = re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", SCHEMA)
    return {"data": DATA, "cfg": CFG, "installed": installed(), "version": VERSION, "port": PORT[0], "host": HOST[0], "live": live, "db": db, "engine": ENGINE, "env": ENV, "static_dir": STATIC,
            "workers": WORKERS, "bg": BG, "jobs_size": JOBS.qsize, "seal_text": seal_text, "parse_seal": parse_seal, "seal_key": seal_key, "pw_hash": pw_hash, "pw_check": pw_check,
            "client_ip": client_ip, "make_backup": make_backup, "sec_headers": SEC_HEADERS, "expected_tables": tables, "integrations": integrations_summary,
            "cookie_sample": "vsi_sid=x; HttpOnly; Path=/; SameSite=Lax; Max-Age=1%s" % ("; Secure" if CFG.get("secure_cookies") else "")}


def integrations_summary():
    c = db()
    try:
        q = lambda st: c.execute("SELECT COUNT(*) FROM mail_queue WHERE status=?", (st,)).fetchone()[0]
        mail = {"configured": MAILER.configured(), "failed": q("failed"), "pending": q("pending")}
    finally:
        c.close()
    return {"ai": AIR.status(), "mail": mail, "video": {"agora": VIDEO.agora_ready(), "providers": VIDEO.providers()}, "secrets_path": SECRETS.path}


def run_selfcheck(full=True, live=True, save_as="last_selfcheck.json"):
    rep = SC.run(selfcheck_ctx(live), full=full)
    try:
        with open(os.path.join(DATA, save_as), "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
    except OSError:
        pass
    return rep


def r_admin_selftest(r):
    need(r, "adm")
    probe_engine()
    rep = run_selfcheck(full=r.q.get("full", ["1"])[0] != "0")
    log_event(r.conn, r.user["id"], "verificação", "", "%s (%d ok, %d atenção, %d falha)" % ("certificado" if rep["certified"] else "não certificado", rep["summary"]["ok"], rep["summary"]["warn"], rep["summary"]["fail"]))
    r.conn.commit()
    return rep


def r_admin_install_report(r):
    need(r, "adm")
    p = os.path.join(DATA, "INSTALL_REPORT.json")
    return {"report": json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None}


def list_backups():
    d = backup_dir()
    out = []
    for f in sorted(os.listdir(d), reverse=True) if os.path.isdir(d) else []:
        if f.endswith(".db"):
            st = os.stat(os.path.join(d, f))
            out.append({"name": f, "size": st.st_size, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(st.st_mtime))})
    return out


def r_admin_backups(r):
    need(r, "adm")
    return {"backups": list_backups()[:30], "daily": bool(CFG.get("backup_daily", True)), "keep": CFG.get("backup_keep", 14), "dir": backup_dir()}


def r_admin_backup_now(r):
    need(r, "adm")
    p = make_backup()
    log_event(r.conn, r.user["id"], "backup", os.path.basename(p), "backup manual")
    r.conn.commit()
    return {"name": os.path.basename(p), "backups": list_backups()[:30]}


def install_defaults():
    p = os.path.join(DATA, "install_defaults.json")
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def unattended_install(spec, port):
    """Instalação sem navegador (contêiner/provisionamento): usa a mesma rota do instalador, com o código gerado no processo."""
    import urllib.request
    for _ in range(100):
        if ENV.net_check("127.0.0.1", port, 0.3):
            break
        time.sleep(0.1)
    try:
        if spec.get("auto_deps"):
            env = ENV.detect(DATA, port, net=True)
            choices = {c["id"]: c["recommended"] for c in ENV.plan(env) if c["state"] != "ok" and c["recommended"]}
            if choices:
                print("[instalação automática] instalando dependências: %s" % ", ".join("%s=%s" % kv for kv in choices.items()), flush=True)
                jid = ENV.start_job(DATA, env, choices)
                while True:
                    v = ENV.job_view(jid)
                    if v["status"] != "running":
                        break
                    time.sleep(1)
                print("[instalação automática] dependências: %s" % v["status"], flush=True)
        body = {"code": INSTALL_CODE, "site_name": spec.get("site_name", "QXMind"), "base_url": spec.get("base_url", "http://127.0.0.1:%d" % port), "admin_name": spec.get("admin_name", "Administrador"),
                "admin_email": spec.get("admin_email", ""), "admin_password": spec.get("admin_password", ""), "secure_cookies": bool(spec.get("secure_cookies", str(spec.get("base_url", "")).startswith("https://"))),
                "public_verify": spec.get("public_verify", True), "create_root": bool(spec.get("create_root", False))}
        for k in ("max_upload_mb", "workers", "verify_slots", "job_timeout_min", "metrics_retention_days", "session_hours"):
            if spec.get(k):
                body[k] = spec[k]
        req = urllib.request.Request("http://127.0.0.1:%d/api/install" % port, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        res = json.loads(urllib.request.urlopen(req, timeout=300).read())
        rep = res.get("report") or {}
        print("[instalação automática] concluída — %s" % ("CERTIFICADO" if rep.get("certified") else "NÃO CERTIFICADO (veja %s)" % os.path.join(DATA, "INSTALL_REPORT.json")), flush=True)
        if spec.get("_file"):
            try:
                os.remove(spec["_file"])
                print("[instalação automática] arquivo com a senha removido", flush=True)
            except OSError:
                pass
    except Exception as e:  # noqa: BLE001
        print("[instalação automática] FALHOU: %s" % e, flush=True)


def read_unattended(path):
    spec = {}
    if path:
        spec = json.load(open(path, encoding="utf-8"))
        spec["_file"] = path
    for k, env in (("admin_email", "VSI_ADMIN_EMAIL"), ("admin_password", "VSI_ADMIN_PASSWORD"), ("admin_name", "VSI_ADMIN_NAME"), ("site_name", "VSI_SITE_NAME"), ("base_url", "VSI_BASE_URL")):
        if os.environ.get(env):
            spec[k] = os.environ[env]
    if os.environ.get("VSI_AUTO_DEPS") == "1":
        spec["auto_deps"] = True
    if os.environ.get("VSI_SECURE_COOKIES") in ("0", "1"):
        spec["secure_cookies"] = os.environ["VSI_SECURE_COOKIES"] == "1"
    return spec if spec.get("admin_email") and spec.get("admin_password") else None



# ----------------------------------------------------------------------------
# integrações (IA com contingência, e-mail, videochamada) e módulo social
# ----------------------------------------------------------------------------
class _H:
    pass


def init_integrations():
    global SECRETS, AIR, MAILER, VIDEO

    def usage(feature, provider, ok, ms, uid):
        try:
            c = db()
            c.execute("INSERT INTO ai_usage(ts,feature,provider,ok,ms,user_id) VALUES(?,?,?,?,?,?)", (utcnow(), feature, provider, 1 if ok else 0, ms, uid))
            c.commit()
            c.close()
        except Exception:  # noqa: BLE001
            pass
    SECRETS = VS.Store(DATA)
    AIR = AI.Router(SECRETS, on_usage=usage)
    MAILER = VM.Mailer(SECRETS, DATA)
    VIDEO = VV.Video(SECRETS, lambda: CFG.get("secret", ""))


def kick_mail():
    def go():
        time.sleep(2)   # espera a transação que criou a notificação terminar
        try:
            c = db()
            MAILER.flush(c)
            c.close()
        except Exception:  # noqa: BLE001
            pass
    if MAILER.configured():
        threading.Thread(target=go, daemon=True).start()


def build_social():
    H = _H()
    H.ApiError, H.need, H.log_event, H.DATA, H.CFG, H.db = ApiError, need, log_event, DATA, (lambda: CFG), db
    H.ai, H.mailer, H.video, H.secrets, H.AIError = AIR, MAILER, VIDEO, SECRETS, AI.AIError
    H.ai_available = lambda: AIR.status()["any"]
    H.after_secrets_changed = refresh_csp
    H.base_url = lambda: CFG.get("base_url", "") or "http://127.0.0.1:%d" % PORT[0]
    H.learn_role, H.kick = learn_role, kick_mail
    H.VERSION = VERSION
    routes, loop = SO.build(H)
    routes = routes + vsi_update.build(H)
    ROUTES.extend((m, re.compile("^" + p + "$"), f, i) for m, p, f, i in routes)
    return loop


# ----------------------------------------------------------------------------
# roteador HTTP
# ----------------------------------------------------------------------------
def int_(x):
    return int(x)


ROUTES = [  # (método, regex, função, requer_instalado)
    ("GET", r"/api/install/status", r_install_status, False), ("POST", r"/api/install/auth", r_install_auth, False), ("GET", r"/api/install/check", r_install_check, False),
    ("POST", r"/api/install/deps", r_install_deps, False), ("GET", r"/api/install/job/(\w+)", r_install_job, False), ("POST", r"/api/install", r_install, False),
    ("GET", r"/api/admin/env", r_admin_env, True), ("GET", r"/api/admin/selftest", r_admin_selftest, True), ("GET", r"/api/admin/install-report", r_admin_install_report, True),
    ("GET", r"/api/admin/backups", r_admin_backups, True), ("POST", r"/api/admin/backups", r_admin_backup_now, True), ("POST", r"/api/admin/deps", r_admin_deps, True), ("GET", r"/api/admin/job/(\w+)", r_admin_job, True), ("POST", r"/api/admin/autoconfig", r_admin_autoconfig, True),
    ("GET", r"/api/public/info", r_public_info, True), ("POST", r"/api/public/verify", r_public_verify, True), ("GET", r"/api/public/stamp/([A-Za-z0-9]{10})", r_public_stamp, True),
    ("POST", r"/api/auth/login", r_login, True), ("POST", r"/api/auth/logout", r_logout, True), ("GET", r"/api/me", r_me, True),
    ("POST", r"/api/auth/token", r_token_check, True), ("POST", r"/api/auth/register", r_register, True), ("POST", r"/api/auth/request", r_request_access, True),
    ("POST", r"/api/auth/password", r_password, True),
    ("GET", r"/api/auth/oauth/providers", r_oauth_providers, True), ("POST", r"/api/auth/firebase", r_firebase_login, True),
    ("POST", r"/api/auth/magic", r_magic_send, True), ("POST", r"/api/auth/magic/confirm", r_magic_confirm, True), ("GET", r"/api/auth/oauth/(google|apple)/start", r_oauth_start, True),
    ("GET", r"/api/auth/oauth/(google|apple)/callback", r_oauth_cb, True), ("POST", r"/api/auth/oauth/(google|apple)/callback", r_oauth_cb, True),
    ("GET", r"/api/stamps", r_stamps, True), ("POST", r"/api/stamps/upload", r_stamp_upload, True),
    ("POST", r"/api/stamps/(\d+)/(approve|reject|revoke|restore|retry)", r_stamp_action, True), ("DELETE", r"/api/stamps/(\d+)", r_stamp_delete, True),
    ("GET", r"/api/stamps/(\d+)/download", r_stamp_download, True), ("GET", r"/api/stamps/(\d+)/manifest", r_stamp_manifest, True), ("GET", r"/api/stamps/(\d+)/key", r_stamp_key, True),
    ("POST", r"/api/admin/unlock", r_unlock, True),
    ("GET", r"/api/badges", r_badges, True), ("POST", r"/api/badges", r_badge_create, True), ("DELETE", r"/api/badges/(\d+)", r_badge_delete, True),
    ("GET", r"/api/stats", r_stats, True), ("GET", r"/api/admin/events", r_events, True),
    ("GET", r"/api/admin/users", r_users, True), ("POST", r"/api/admin/users", r_user_create, True), ("PUT", r"/api/admin/users/(\d+)", r_user_update, True), ("DELETE", r"/api/admin/users/(\d+)", r_user_delete, True),
    ("GET", r"/api/admin/invites", r_invites, True), ("POST", r"/api/admin/invites", r_invite_create, True), ("POST", r"/api/admin/invites/(\d+)/revoke", r_invite_revoke, True),
    ("GET", r"/api/admin/requests", r_requests, True), ("POST", r"/api/admin/requests/(\d+)/(approve|deny)", r_request_decide, True),
    ("GET", r"/api/health", r_health, False), ("POST", r"/api/activity/ping", r_ping, True), ("GET", r"/api/admin/report", r_report, True),
    ("GET", r"/api/learn/state", r_learn_state, True), ("POST", r"/api/learn/sync", r_learn_sync, True), ("PUT", r"/api/learn/user", r_learn_user, True),
    ("PUT", r"/api/learn/files/(c[a-z0-9]{3,20})", r_learn_file_put, True), ("GET", r"/api/learn/files/(c[a-z0-9]{3,20})", r_learn_file_get, True),
    ("GET", r"/api/admin/settings", r_settings_get, True), ("PUT", r"/api/admin/settings", r_settings_put, True), ("GET", r"/api/admin/backup", r_backup, True),
]
ROUTES = [(m, re.compile("^" + p + "$"), f, i) for m, p, f, i in ROUTES]
PUBLIC_POST = {"r_magic_send", "r_magic_confirm", "r_firebase_login", "r_oauth_cb", "r_login", "r_public_verify", "r_token_check", "r_register", "r_request_access", "r_install"}
SEC_HEADERS = {"Permissions-Policy": "camera=(), geolocation=(), microphone=(self)", "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin",
               "Content-Security-Policy": "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; script-src 'self' https://cdnjs.cloudflare.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; connect-src 'self'; frame-ancestors 'none'"}


ORIGIN_RE = re.compile(r"^https?://[A-Za-z0-9.-]+(:\d{1,5})?$")


def refresh_csp():
    """CSP padrão + origens extras de mídia (HLS/DASH em CDN) definidas pelo administrador."""
    extra = " ".join(o for o in str(CFG.get("media_origins", "")).replace(",", " ").split() if ORIGIN_RE.match(o))
    jd = (SECRETS.get("JITSI_DOMAIN") if SECRETS else "") or "meet.jit.si"
    if not re.match(r"^[A-Za-z0-9.-]+(:\d{1,5})?$", jd):
        jd = "meet.jit.si"
    # videochamada: Agora (principal) e Jitsi (reserva) — somente estes domínios podem carregar o SDK e conectar
    vscript = "https://download.agora.io https://%s" % jd
    vconnect = "https://*.agora.io wss://*.agora.io https://*.agoraio.com wss://*.agoraio.com https://*.sd-rtn.com wss://*.sd-rtn.com https://%s wss://%s" % (jd, jd)
    SEC_HEADERS["Permissions-Policy"] = 'camera=(self "https://%s"), microphone=(self "https://%s"), geolocation=(), display-capture=(self "https://%s")' % (jd, jd, jd)   # câmera/microfone para videochamada
    fbd = (SECRETS.get("FIREBASE_AUTH_DOMAIN") if SECRETS and OA.firebase_configured(SECRETS) else "") or ""
    if fbd and re.match(r"^[A-Za-z0-9.-]+$", fbd):   # login pelo Firebase: SDK local, APIs do Google e a janela do authDomain
        vscript += " https://apis.google.com"
        vconnect += " https://identitytoolkit.googleapis.com https://securetoken.googleapis.com https://www.googleapis.com"
        jd = jd + " https://" + fbd
    SEC_HEADERS["Content-Security-Policy"] = ("default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob: %s; script-src 'self' https://cdnjs.cloudflare.com %s; "
                                              "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; connect-src 'self' %s %s; worker-src 'self' blob:; manifest-src 'self'; "
                                              "frame-src blob: https://%s; frame-ancestors 'none'") % (extra, vscript, extra, vconnect, jd)


refresh_csp()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "VSI"
    set_cookie = None

    def log_message(self, fmt, *a):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % a))

    def _send(self, code, body, ctype="application/json", extra=None):
        self._status = code
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in dict(SEC_HEADERS, **(extra or {})).items():
            self.send_header(k, v)
        if self.set_cookie:
            self.send_header("Set-Cookie", self.set_cookie)
        if CFG.get("secure_cookies"):
            self.send_header("Strict-Transport-Security", "max-age=31536000")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code, obj):
        ex = {"Cache-Control": "no-store"}
        if self.close_connection:
            ex["Connection"] = "close"   # avisa o cliente (em vez de fechar sem aviso na próxima requisição)
        self._send(code, json.dumps(obj, ensure_ascii=False).encode(), extra=ex)

    def _file(self, path, name, ctype=None, inline=False):
        """Envia arquivo com suporte a HTTP Range (streaming/seek de vídeo) e Content-Disposition."""
        size = os.path.getsize(path)
        start, end, code = 0, size - 1, 200
        m = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range", "").strip())
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
            else:  # sufixo: últimos N bytes
                start, end = max(0, size - int(m.group(2))), size - 1
            if start >= size or start > end:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            end, code = min(end, size - 1), 206
        n = end - start + 1
        self._status = code
        self.send_response(code)
        self.send_header("Content-Type", ctype or mimetypes.guess_type(path)[0] or "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(n))
        if code == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.send_header("Content-Disposition", '%s; filename="%s"' % ("inline" if inline else "attachment", re.sub(r'[^\w.\- ]', "_", name)))
        for k, v in SEC_HEADERS.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(path, "rb") as f:
            f.seek(start)
            left = n
            while left > 0:
                b = f.read(min(1 << 20, left))
                if not b:
                    break
                self.wfile.write(b)
                left -= len(b)

    ROOT_FILES = {"sw.js": ("sw.js", "application/javascript; charset=utf-8"), "manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json")}

    def _static(self, rel):
        rel = rel.lstrip("/")
        if rel in self.ROOT_FILES and os.path.isfile(os.path.join(STATIC, self.ROOT_FILES[rel][0])):  # escopo "/" para o service worker
            with open(os.path.join(STATIC, self.ROOT_FILES[rel][0]), "rb") as f:
                return self._send(200, f.read(), self.ROOT_FILES[rel][1], {"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})
        root = os.path.realpath(STATIC)
        path = os.path.realpath(os.path.join(STATIC, rel)) if rel else ""
        if not rel or rel in ("index.html", "install.html") or not path.startswith(root + os.sep) or not os.path.isfile(path):
            path = os.path.join(STATIC, "index.html" if installed() else "install.html")
        with open(path, "rb") as f:
            body = f.read()
        ct = "application/manifest+json" if path.endswith(".webmanifest") else (mimetypes.guess_type(path)[0] or "text/html")
        self._send(200, body, ct, {"Cache-Control": "no-cache"})

    def handle_any(self):
        if not urlparse(self.path).path.startswith("/api/"):
            return self._handle()
        t0 = time.time()
        self._body_read = False
        self._status, self._uid, self._route = 200, None, "desconhecida"
        with LOCK:
            INFLIGHT[0] += 1
            INFLIGHT[1] = max(INFLIGHT[1], INFLIGHT[0])
        try:
            self._handle()
        finally:
            with LOCK:
                INFLIGHT[0] -= 1
            # conexão reutilizada (keep-alive): o que sobrar do corpo precisa ser descartado, senão a próxima requisição é lida errado (erro 501)
            n_ = int(self.headers.get("Content-Length") or 0)
            if n_ and not getattr(self, "_body_read", False):
                if n_ <= 1048576:
                    try:
                        self.rfile.read(n_)
                    except OSError:
                        self.close_connection = True
                else:
                    self.close_connection = True
            if self._route not in NO_METRIC and installed():
                MQ.put((utcnow(), GROUPS.get(self._route, "api"), self._route, self._status, int((time.time() - t0) * 1000), self._uid))

    def _handle(self):
        u = urlparse(self.path)
        path = u.path
        if not path.startswith("/api/"):
            return self._static(path[len("/static/"):] if path.startswith("/static/") else (path.lstrip("/") if path.lstrip("/") in self.ROOT_FILES else ""))
        self.set_cookie = None
        try:
            for m, rx, fn, need_inst in ROUTES:
                mt = rx.match(path)
                if mt and m == self.command:
                    break
            else:
                raise ApiError(404, "Rota não encontrada")
            self._route = fn.__name__[2:]
            if need_inst and not installed():
                raise ApiError(503, "Sistema não instalado")
            origin = self.headers.get("Origin")
            if m != "GET" and origin and fn.__name__ != "r_oauth_cb" and urlparse(origin).netloc != self.headers.get("Host"):
                raise ApiError(403, "Origem não permitida")
            r = Req(self, m, path, parse_qs(u.query))
            if installed():
                r.conn = db()
            try:
                if r.conn is not None:
                    self._auth(r)
                    self._uid = r.user["id"] if r.user else None
                    if m != "GET" and r.user and fn.__name__ not in PUBLIC_POST and not hmac.compare_digest(self.headers.get("X-CSRF-Token", ""), r.csrf or ""):
                        raise ApiError(403, "Token CSRF inválido. Recarregue a página.")
                if r.user and r.user["must_change"] and fn.__name__ not in ("r_me", "r_password", "r_logout", "r_oauth_cb", "r_oauth_start", "r_oauth_providers", "r_firebase_login"):
                    raise ApiError(403, "Troque a senha provisória antes de continuar")
                args = [int(g) if g.isdigit() else g for g in mt.groups()]
                res = fn(r, *args)
            finally:
                if r.conn is not None:
                    r.conn.close()
            if isinstance(res, tuple) and res[0] == "redirect":
                self._status = 303
                self.send_response(303)
                self.send_header("Location", res[1])
                self.send_header("Content-Length", "0")
                self.send_header("Cache-Control", "no-store")
                for k, v in SEC_HEADERS.items():
                    self.send_header(k, v)
                for c in ([self.set_cookie] if self.set_cookie else []) + list(res[2]):
                    self.send_header("Set-Cookie", c)
                return self.end_headers()
            if isinstance(res, tuple) and res[0] == "file":
                return self._file(res[1], res[2], None, len(res) > 3 and res[3])
            if isinstance(res, tuple) and res[0] == "bytes":
                self.send_response(200)
                self.send_header("Content-Type", res[3])
                self.send_header("Content-Length", str(len(res[1])))
                self.send_header("Content-Disposition", 'attachment; filename="%s"' % res[2])
                for k, v in SEC_HEADERS.items():
                    self.send_header(k, v)
                self.end_headers()
                return self.wfile.write(res[1])
            self._json(200, res)
        except ApiError as e:
            if int(self.headers.get("Content-Length") or 0) > 1048576 and not getattr(self, "_body_read", False):
                self.close_connection = True   # corpo grande não lido: fecha (avisando); corpo pequeno é descartado e a conexão segue
            self._json(e.code, {"error": e.msg})
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            self._json(500, {"error": "Erro interno do servidor"})

    def _auth(self, r):
        ck = self.headers.get("Cookie") or ""
        m = re.search(r"(?:^|;\s*)vsi_sid=([A-Za-z0-9_\-]+)", ck)
        if not m:
            return
        sid = hashlib.sha256(m.group(1).encode()).hexdigest()
        row = r.conn.execute("SELECT u.*,s.csrf AS _csrf,s.sid AS _sid FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.sid=? AND s.expires>? AND u.active=1", (sid, utcnow())).fetchone()
        if row:
            r.user, r.csrf = dict(row), row["_csrf"]

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = handle_any


def main():
    global DATA, DB_PATH, CFG_PATH, LOCK_PATH, CODE_PATH, CFG, INSTALL_CODE
    ap = argparse.ArgumentParser(description="VSI Platform")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--data", default=DATA)
    ap.add_argument("--workers", type=int, default=None, help="conversões em paralelo (padrão: config.json ou 1)")
    ap.add_argument("--reset-admin", metavar="E-MAIL_OU_USUARIO", help="redefine a senha de um administrador e sai")
    ap.add_argument("--import-env", metavar="ARQUIVO.env", help="importa credenciais (IA, e-mail, vídeo) de um arquivo .env para o cofre do servidor e sai")
    ap.add_argument("--test-integrations", action="store_true", help="testa de verdade as credenciais de IA, e-mail e vídeo e sai")
    ap.add_argument("--doctor", action="store_true", help="roda a verificação de prontidão (certificado) sem iniciar o servidor e sai")
    ap.add_argument("--full", action="store_true", help="com --doctor: inclui o teste de selo de verdade (mais lento)")
    ap.add_argument("--backup", nargs="?", const="", metavar="PASTA", help="faz um backup do banco e da configuração e sai")
    ap.add_argument("--install-deps", action="store_true", help="instala o que faltar (ffmpeg, NumPy, OpenCV) pelo melhor método disponível e sai")
    ap.add_argument("--unattended", metavar="ARQUIVO.json", help="instala sozinho na primeira execução (admin_email, admin_password, base_url, auto_deps…); o arquivo é apagado ao concluir")
    a = ap.parse_args()
    DATA = os.path.abspath(a.data)
    DB_PATH, CFG_PATH, LOCK_PATH, CODE_PATH = (os.path.join(DATA, n) for n in ("vsi.db", "config.json", "install.lock", "INSTALL_CODE.txt"))
    PORT[0] = a.port
    HOST[0] = a.host
    if os.name == "posix":
        os.umask(0o077)   # tudo que o sistema criar (banco, chaves, vídeos, backups) fica privado ao usuário do serviço
    os.makedirs(DATA, exist_ok=True)
    try:
        os.chmod(DATA, 0o750)
    except OSError:
        pass
    ENV.activate(DATA)
    init_integrations()
    if a.import_env:
        names = SECRETS.import_env(a.import_env)
        print("Importado para o cofre (%s): %s" % (SECRETS.path, ", ".join(names) or "nada"))
        print("Apague o arquivo .env original: as chaves agora estão em %s (permissão 0600)." % SECRETS.path)
        sys.exit(0)
    if a.test_integrations:
        if installed():
            CFG = json.load(open(CFG_PATH, encoding="utf-8"))
        sym = {True: "✓", False: "✗", None: "–"}
        print("IA (ordem: %s)" % ", ".join(AIR.order()))
        for r_ in AIR.test_all():
            print("  %s %-13s %s" % (sym[r_["ok"]], r_["label"], r_["detail"]))
        print("E-mail")
        for r_ in MAILER.test_smtp() or [{"ok": None, "server": "-", "detail": "SMTP não configurado", "host": ""}]:
            print("  %s %-10s %s %s" % (sym[r_["ok"]], r_["server"], r_.get("host", ""), r_["detail"]))
        im = MAILER.test_imap()
        print("  %s IMAP       %s" % (sym[im["ok"]], im["detail"]))
        print("Vídeo")
        for r_ in VIDEO.test():
            print("  %s %-8s %s" % (sym[r_["ok"]], r_["provider"], r_["detail"]))
        sys.exit(0)
    os.makedirs(os.path.join(DATA, "uploads", "orig"), exist_ok=True)
    os.makedirs(os.path.join(DATA, "uploads", "out"), exist_ok=True)
    if a.reset_admin:
        import getpass
        if not os.path.exists(DB_PATH):
            sys.exit("Banco de dados não encontrado em " + DB_PATH)
        pw = os.environ.get("VSI_NEW_PASSWORD") or getpass.getpass("Nova senha (10+ caracteres): ")
        if len(pw) < 10 or pw == DEFAULT_ROOT_PW:
            sys.exit("Senha curta demais ou igual à provisória.")
        c = db()
        migrate(c)
        who = a.reset_admin.strip().lower()
        cur = c.execute("UPDATE users SET pw=?,failed=0,lock_until=0,active=1,must_change=0 WHERE (email=? OR username=?) AND role='adm'", (pw_hash(pw), who, who))
        c.execute("DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE email=? OR username=?)", (who, who))
        c.commit()
        sys.exit("Senha redefinida." if cur.rowcount else "Administrador não encontrado.")
    if a.install_deps:
        env = ENV.detect(DATA, a.port, net=True)
        pl = ENV.plan(env)
        choices = {c["id"]: c["recommended"] for c in pl if c["state"] != "ok" and c["recommended"]}
        miss = [c["name"] for c in pl if c["state"] != "ok"]
        if not miss:
            print("Todas as dependências já estão instaladas.")
            sys.exit(0)
        if not choices:
            sys.exit("Faltam: %s — e nenhum método automático está disponível (sem root/rede). Veja a aba Sistema ou o README." % ", ".join(miss))
        jid, nxt = ENV.start_job(DATA, env, choices), 0
        while True:
            v = ENV.job_view(jid, nxt)
            for l in v["log"]:
                print(l, flush=True)
            nxt = v["next"]
            if v["status"] != "running":
                break
            time.sleep(0.5)
        sys.exit(0 if v["status"] == "done" else 1)
    if a.backup is not None:
        if not installed():
            sys.exit("Sistema ainda não instalado.")
        CFG = json.load(open(CFG_PATH, encoding="utf-8"))
        print(make_backup(a.backup or None))
        sys.exit(0)
    if a.doctor:
        ENV.activate(DATA)
        if installed():
            CFG = json.load(open(CFG_PATH, encoding="utf-8"))
            c0 = db()
            c0.executescript(SCHEMA)
            migrate(c0)
            c0.close()
        probe_engine()
        rep = run_selfcheck(full=a.full, live=False, save_as="last_selfcheck.json") if installed() else SC.run(selfcheck_ctx(False), full=a.full)
        print(SC.render_text(rep))
        sys.exit(0 if rep["certified"] else 1)
    if installed():
        CFG = json.load(open(CFG_PATH, encoding="utf-8"))
        refresh_csp()
        for p_ in (CFG_PATH, DB_PATH, DB_PATH + "-wal", DB_PATH + "-shm"):   # instalações antigas: fecha permissões
            try:
                os.chmod(p_, 0o600)
            except OSError:
                pass
        conn = db()
        conn.executescript(SCHEMA)
        migrate(conn)
        for (sid,) in conn.execute("SELECT id FROM stamps WHERE status='processing'").fetchall():
            JOBS.put(sid)  # retoma o que ficou pela metade
        conn.close()
        probe_engine()
        conn = db()
        conn.execute("INSERT INTO starts(ts,version) VALUES(?,?)", (utcnow(), VERSION))
        conn.commit()
        conn.close()
        print("VSI Platform %s em http://%s:%d  (motor de selos: %s)" % (VERSION, a.host, a.port, "ativo" if ENGINE["ok"] else "INATIVO — " + ENGINE["why"]))
    else:
        INSTALL_CODE = "%s-%s" % (secrets.token_hex(2).upper(), secrets.token_hex(2).upper())
        with open(CODE_PATH, "w") as f:
            f.write(INSTALL_CODE + "\n")
        try:
            os.chmod(CODE_PATH, 0o600)
        except OSError:
            pass
        print("=" * 62 + "\n  MODO INSTALAÇÃO — abra http://%s:%d no navegador\n  CÓDIGO DE INSTALAÇÃO: %s\n" % (a.host, a.port, INSTALL_CODE) + "=" * 62)
    global DECODE_SLOTS
    DECODE_SLOTS = threading.Semaphore(int(CFG.get("verify_slots", 2)))
    ensure_workers(int(a.workers or CFG.get("workers", 1)))
    social_loop = build_social()
    refresh_csp()
    for fn_ in (watchdog, metrics_flusher, sampler, backup_loop, social_loop):
        th_ = threading.Thread(target=fn_, daemon=True, name="social_loop" if fn_ is social_loop else fn_.__name__)
        th_.start()
        BG.append(th_)
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    srv.daemon_threads = True
    if not installed():
        spec = read_unattended(a.unattended)
        if spec:
            threading.Thread(target=unattended_install, args=(spec, a.port), daemon=True).start()
        elif a.unattended:
            print("Arquivo de instalação automática sem admin_email/admin_password: use o navegador.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando…")


if __name__ == "__main__":
    main()
