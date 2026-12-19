#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VSI ENV — análise do servidor, configuração automática e instalação de dependências
===================================================================================
Somente biblioteca padrão. Usado pelo instalador do navegador e pela aba "Sistema" do administrador.

  * detect()           CPU, RAM, disco, SO/distribuição, arquitetura, gerenciador de pacotes, root/sudo,
                       Python/pip/venv, rede (PyPI e download do ffmpeg), porta, ffmpeg/ffprobe, numpy, OpenCV
  * plan()             por componente: estado e MÉTODOS de instalação viáveis (com o motivo quando inviável)
  * recommend_config() workers, vagas de verificação, limite de envio, timeout... conforme os recursos
  * start_job()        instala o que falta em segundo plano, com log em tempo real:
        - numpy/OpenCV: pip em pasta local (data/deps/site-packages), sem precisar de root
        - ffmpeg/ffprobe: pacote do sistema (root/sudo) OU binário estático oficial em data/deps/bin (sem root)
  * activate()         põe data/deps no sys.path e no PATH (sem reiniciar o servidor)
  * media_probe()      informações do vídeo com ffprobe OU, se ele faltar, lendo a saída do ffmpeg

Só executa comandos de uma lista fixa (nomes de pacotes embutidos); nada vem de entrada do usuário.
"""
import hashlib, importlib, importlib.util, json, os, platform, re, shlex, shutil, socket, subprocess, sys
import tarfile, tempfile, threading, time, urllib.request

FFMPEG_BASE = os.environ.get("VSI_FFMPEG_BASE", "https://johnvansickle.com/ffmpeg/releases")
PIP_EXTRA = shlex.split(os.environ.get("VSI_PIP_ARGS", ""))
PIP_PKGS = {"numpy": "numpy", "opencv": "opencv-python-headless"}
ARCH_MAP = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64", "armv7l": "armhf", "armv6l": "armhf", "i686": "i686", "i386": "i686"}
JOBS = {}
JOB_LOCK = threading.Lock()


# ----------------------------------------------------------------------------
# caminhos e ativação das dependências locais
# ----------------------------------------------------------------------------
def deps_dir(data):
    return os.path.join(data, "deps")


def activate(data):
    """Disponibiliza pacotes/binários instalados em data/deps sem reiniciar o servidor."""
    site, binp = os.path.join(deps_dir(data), "site-packages"), os.path.join(deps_dir(data), "bin")
    if os.path.isdir(site) and site not in sys.path:
        sys.path.insert(0, site)
    if os.path.isdir(binp) and binp not in os.environ.get("PATH", "").split(os.pathsep):
        os.environ["PATH"] = binp + os.pathsep + os.environ.get("PATH", "")
    importlib.invalidate_caches()


# ----------------------------------------------------------------------------
# detecção
# ----------------------------------------------------------------------------
def _run(argv, timeout=15):
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as e:  # noqa: BLE001
        return 127, str(e)


def os_info():
    d = {"system": platform.system(), "release": platform.release(), "machine": platform.machine(), "pretty": platform.platform()}
    try:
        kv = dict(l.strip().split("=", 1) for l in open("/etc/os-release", encoding="utf-8") if "=" in l)
        d.update(distro=kv.get("ID", "").strip('"'), distro_version=kv.get("VERSION_ID", "").strip('"'), pretty=kv.get("PRETTY_NAME", d["pretty"]).strip('"'))
    except OSError:
        d.update(distro="", distro_version="")
    d["arch"] = ARCH_MAP.get(platform.machine().lower(), platform.machine().lower())
    return d


def mem_gb():
    try:
        m = {}
        for line in open("/proc/meminfo"):
            k, v = line.split(":")
            m[k] = int(v.split()[0])
        return round(m["MemTotal"] / 1048576.0, 2), round(m.get("MemAvailable", m["MemTotal"]) / 1048576.0, 2)
    except Exception:  # noqa: BLE001
        pass
    if platform.system() == "Darwin":
        rc, out = _run(["sysctl", "-n", "hw.memsize"])
        if rc == 0 and out.strip().isdigit():
            g = int(out.strip()) / 1073741824.0
            return round(g, 2), round(g / 2, 2)
    return None, None


def pkg_manager():
    for n in ("apt-get", "dnf", "yum", "apk", "pacman", "zypper", "brew", "winget"):
        if shutil.which(n):
            return n
    return None


def is_root():
    return hasattr(os, "geteuid") and os.geteuid() == 0


def sudo_ok():
    if is_root() or not shutil.which("sudo"):
        return False
    rc, _ = _run(["sudo", "-n", "true"], 5)
    return rc == 0


def net_check(host, port=443, timeout=3.0):
    try:
        socket.create_connection((host, port), timeout=timeout).close()
        return True
    except OSError:
        return False


def port_free(port, host="127.0.0.1"):
    if not port:
        return None
    s = socket.socket()
    try:
        s.bind((host, int(port)))
        return True
    except OSError:
        return False
    finally:
        s.close()


def tool_version(name):
    p = shutil.which(name)
    if not p:
        return None, None
    rc, out = _run([p, "-version"], 10)
    m = re.search(r"version\s+(\S+)", out)
    return p, (m.group(1) if (rc == 0 and m) else "?")


def py_module(mod, pip_name=None):
    try:
        spec = importlib.util.find_spec(mod)
    except Exception:  # noqa: BLE001
        spec = None
    if not spec:
        return None
    try:
        import importlib.metadata as md
        return md.version(pip_name or mod)
    except Exception:  # noqa: BLE001
        return "?"


def detect(data, port=None, net=True):
    activate(data)
    ram_t, ram_a = mem_gb()
    free = shutil.disk_usage(data if os.path.isdir(data) else os.path.dirname(data) or ".").free / 1073741824.0
    pip_ok = _run([sys.executable, "-m", "pip", "--version"], 10)[0] == 0
    ff, ffv = tool_version("ffmpeg")
    fp, fpv = tool_version("ffprobe")
    o = os_info()
    host_net = {h: (net_check(h) if net else None) for h in ("pypi.org", "johnvansickle.com")}
    return {"os": o, "cpu": os.cpu_count() or 1, "ram_gb": ram_t, "ram_free_gb": ram_a, "disk_free_gb": round(free, 1), "data_dir": data,
            "python": {"version": platform.python_version(), "ok": sys.version_info >= (3, 8), "exe": sys.executable, "pip": pip_ok, "venv": importlib.util.find_spec("venv") is not None, "lzma": importlib.util.find_spec("lzma") is not None},
            "pkg": pkg_manager(), "root": is_root(), "sudo": sudo_ok(), "net": host_net, "port": port, "port_free": port_free(port),
            "tools": {"ffmpeg": {"path": ff, "version": ffv}, "ffprobe": {"path": fp, "version": fpv}},
            "modules": {"numpy": py_module("numpy"), "opencv": py_module("cv2", "opencv-python-headless") or py_module("cv2", "opencv-python")}}


# ----------------------------------------------------------------------------
# plano de instalação
# ----------------------------------------------------------------------------
def _sys_cmds(env, pkgs):
    pm = env["pkg"]
    pre = [] if env["root"] else (["sudo", "-n"] if env["sudo"] else [])
    table = {"apt-get": [["apt-get", "update"], ["apt-get", "install", "-y"] + pkgs], "dnf": [["dnf", "install", "-y"] + pkgs], "yum": [["yum", "install", "-y"] + pkgs],
             "apk": [["apk", "add", "--no-cache"] + pkgs], "pacman": [["pacman", "-S", "--noconfirm"] + pkgs], "zypper": [["zypper", "--non-interactive", "install"] + pkgs]}
    if pm == "brew":
        return [["brew", "install"] + pkgs]
    return [pre + c for c in table.get(pm, [])]


def plan(env, force_missing=()):
    ok_mod = lambda m: env["modules"].get(m) is not None and m not in force_missing
    comp = []

    def method(mid, label, feasible, why, cmds, root=False, network=False):
        return {"id": mid, "label": label, "feasible": bool(feasible), "why": None if feasible else why, "commands": cmds, "needs_root": root, "needs_network": network}

    # --- ffmpeg + ffprobe
    ff_ok = bool(env["tools"]["ffmpeg"]["path"]) and "ffmpeg" not in force_missing
    fp_ok = bool(env["tools"]["ffprobe"]["path"]) and "ffmpeg" not in force_missing
    ms = []
    pm = env["pkg"]
    sysok = pm and pm != "winget" and (env["root"] or env["sudo"] or pm == "brew")
    ms.append(method("system-pkg", "Pacote do sistema (%s)" % (pm or "nenhum"), sysok, "precisa de root/sudo sem senha e de um gerenciador de pacotes" if pm != "brew" else "gerenciador não encontrado",
                     [" ".join(c) for c in _sys_cmds(env, ["ffmpeg"])] if pm and pm != "winget" else [], root=pm != "brew", network=True))
    static_ok = env["os"]["system"] == "Linux" and env["os"]["arch"] in ("amd64", "arm64", "armhf", "i686") and env["net"].get("johnvansickle.com") and env["python"]["lzma"]
    why = "só para Linux x86_64/ARM" if env["os"]["system"] != "Linux" else ("sem acesso a johnvansickle.com" if not env["net"].get("johnvansickle.com") else "Python sem suporte a .xz (lzma)")
    ms.append(method("static-download", "Binário estático oficial em data/deps/bin (sem root)", static_ok, why, ["baixar %s/ffmpeg-release-%s-static.tar.xz e conferir o MD5" % (FFMPEG_BASE, env["os"]["arch"])], network=True))
    if env["os"]["system"] == "Windows":
        ms.append(method("winget", "winget install Gyan.FFmpeg", bool(shutil.which("winget")), "winget não encontrado", ["winget install --id Gyan.FFmpeg -e --accept-source-agreements"], network=True))
    rec = next((m["id"] for m in ms if m["feasible"]), None)
    comp.append({"id": "ffmpeg", "name": "ffmpeg + ffprobe", "state": "ok" if ff_ok and fp_ok else ("partial" if ff_ok else "missing"), "version": env["tools"]["ffmpeg"]["version"], "required_for": "processar vídeos e ler selos",
                 "methods": ms, "recommended": rec, "note": None if fp_ok or not ff_ok else "ffprobe ausente: o sistema usa o ffmpeg como alternativa (menos preciso)"})
    # --- pip (numpy / OpenCV)
    pip_feasible = env["python"]["pip"] and env["net"].get("pypi.org")
    why_pip = "pip ausente (instale python3-pip ou use o pacote do sistema)" if not env["python"]["pip"] else "sem acesso a pypi.org"
    for cid, label in (("numpy", "NumPy"), ("opencv", "OpenCV (opencv-python-headless)")):
        ms = [method("pip-target", "pip em data/deps/site-packages (sem root)", pip_feasible, why_pip, ["%s -m pip install --target %s %s" % (env["python"]["exe"], os.path.join(deps_dir(env["data_dir"]), "site-packages"), PIP_PKGS[cid])], network=True)]
        sp = {"apt-get": "python3-numpy" if cid == "numpy" else "python3-opencv", "dnf": "python3-numpy" if cid == "numpy" else "python3-opencv", "apk": "py3-numpy" if cid == "numpy" else "py3-opencv", "pacman": "python-numpy" if cid == "numpy" else "python-opencv"}.get(pm)
        if sp:
            ms.append(method("system-pkg", "Pacote do sistema (%s)" % sp, env["root"] or env["sudo"], "precisa de root/sudo sem senha", [" ".join(c) for c in _sys_cmds(env, [sp])], root=True, network=True))
        comp.append({"id": cid, "name": label, "state": "ok" if ok_mod(cid) else "missing", "version": env["modules"].get(cid), "required_for": "processar vídeos e ler selos", "methods": ms, "recommended": next((m["id"] for m in ms if m["feasible"]), None), "note": None})
    return comp


def recommend_config(env):
    cores, ram = env["cpu"], env["ram_gb"]
    workers = max(1, min(cores // 2 or 1, int(ram / 1.5) if ram else cores // 2 or 1, 8))
    slots = max(1, min(cores, int(ram / 1.0) if ram else cores, 4))
    free = env["disk_free_gb"]
    max_up = int(max(100, min(free * 1024 * 0.05, 4000)))
    return {"workers": workers, "verify_slots": slots, "max_upload_mb": max_up, "job_timeout_min": 240 if cores <= 2 else 120, "metrics_retention_days": 30 if free < 10 else 90, "session_hours": 8,
            "why": {"workers": "metade dos núcleos (%d), limitado a ~1,5 GB de RAM por conversão" % cores, "verify_slots": "até %d verificações simultâneas conforme núcleos/RAM" % slots,
                    "max_upload_mb": "5%% do disco livre (%.1f GB), entre 100 MB e 4 GB" % free, "job_timeout_min": "mais tempo em servidores com poucos núcleos"}}


# ----------------------------------------------------------------------------
# execução (em segundo plano, com log)
# ----------------------------------------------------------------------------
class Job:
    def __init__(self, jid):
        self.id, self.status, self.log, self.started, self.finished, self.results = jid, "running", [], time.time(), None, {}
        self.lock = threading.Lock()

    def say(self, line):
        with self.lock:
            self.log.append(line.rstrip()[:400])

    def view(self, frm=0):
        with self.lock:
            return {"id": self.id, "status": self.status, "log": self.log[frm:], "next": len(self.log), "results": self.results, "elapsed": round((self.finished or time.time()) - self.started, 1)}


def _exec(job, argv, timeout=1800, env=None):
    job.say("$ " + " ".join(shlex.quote(a) for a in argv))
    try:
        p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    except OSError as e:
        job.say("erro: %s" % e)
        return False
    t0 = time.time()
    for line in p.stdout:
        job.say(line)
        if time.time() - t0 > timeout:
            p.kill()
            job.say("tempo limite excedido")
            return False
    return p.wait() == 0


def static_ffmpeg(job, data, arch, base=None):
    """Baixa o binário estático oficial, confere o MD5 publicado e extrai ffmpeg/ffprobe em data/deps/bin."""
    base = (base or FFMPEG_BASE).rstrip("/")
    name = "ffmpeg-release-%s-static.tar.xz" % arch
    out_bin = os.path.join(deps_dir(data), "bin")
    os.makedirs(out_bin, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="ffdl_", dir=deps_dir(data))
    try:
        job.say("baixando %s/%s" % (base, name))
        md5_expected = None
        try:
            with urllib.request.urlopen(base + "/" + name + ".md5", timeout=30) as r:
                md5_expected = r.read().decode().split()[0].strip().lower()
            job.say("MD5 oficial: %s" % md5_expected)
        except Exception as e:  # noqa: BLE001
            job.say("aviso: não consegui o arquivo .md5 (%s)" % e)
        path, h, got, nxt = os.path.join(tmp, name), hashlib.md5(), 0, 5 << 20
        with urllib.request.urlopen(base + "/" + name, timeout=60) as r, open(path, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
                h.update(b)
                got += len(b)
                if got >= nxt:
                    job.say("  %.0f MB baixados" % (got / 1048576.0))
                    nxt += 5 << 20
        if md5_expected and h.hexdigest() != md5_expected:
            job.say("ERRO: MD5 diferente do publicado (arquivo corrompido ou adulterado)")
            return False
        job.say("MD5 conferido" if md5_expected else "baixado sem conferência de MD5")
        found = set()
        with tarfile.open(path, "r:xz") as tf:
            for m in tf.getmembers():
                bn = os.path.basename(m.name)
                if m.isfile() and bn in ("ffmpeg", "ffprobe"):
                    with tf.extractfile(m) as src, open(os.path.join(out_bin, bn), "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    os.chmod(os.path.join(out_bin, bn), 0o755)
                    found.add(bn)
                    job.say("extraído: %s" % bn)
        return found == {"ffmpeg", "ffprobe"}
    except Exception as e:  # noqa: BLE001
        job.say("erro: %s" % e)
        return False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def start_job(data, env, choices, upgrade=False, runner=None, force_missing=()):
    """choices: {componente: método}. Retorna o id do trabalho; acompanhe com job_view()."""
    jid = "j" + hashlib.sha1(str(time.time()).encode()).hexdigest()[:8]
    job = Job(jid)
    with JOB_LOCK:
        JOBS[jid] = job
    pl = {c["id"]: c for c in plan(env, force_missing)}
    for cid, mid in choices.items():
        c = pl.get(cid)
        if not c or mid not in [m["id"] for m in c["methods"]]:
            job.say("ERRO: opção inválida (%s/%s)" % (cid, mid))
            job.status = "failed"
            job.finished = time.time()
            return jid

    def work():
        run = runner or (lambda argv, **kw: _exec(job, argv, **kw))
        ok_all = True
        try:
            os.makedirs(os.path.join(deps_dir(data), "site-packages"), exist_ok=True)
            pip_pkgs = [PIP_PKGS[c] for c in ("numpy", "opencv") if c in choices and choices[c] == "pip-target" and (pl[c]["state"] != "ok" or upgrade)]
            if pip_pkgs:
                if not env["python"]["pip"]:
                    job.say("pip ausente: tentando ensurepip")
                    run([sys.executable, "-m", "ensurepip", "--upgrade"])
                argv = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--target", os.path.join(deps_dir(data), "site-packages")] + (["--upgrade"] if upgrade else []) + PIP_EXTRA + pip_pkgs
                ok = run(argv)
                ok_all &= bool(ok)
            for cid in ("numpy", "opencv"):
                if choices.get(cid) == "system-pkg" and (pl[cid]["state"] != "ok" or upgrade):
                    for argv in [shlex.split(x) for x in next(m for m in pl[cid]["methods"] if m["id"] == "system-pkg")["commands"]]:
                        if not run(argv):
                            ok_all = False
                            break
            m = choices.get("ffmpeg")
            if m and (pl["ffmpeg"]["state"] != "ok" or upgrade):
                if m == "system-pkg":
                    for argv in [shlex.split(x) for x in next(x for x in pl["ffmpeg"]["methods"] if x["id"] == "system-pkg")["commands"]]:
                        if not run(argv):
                            ok_all = False
                            break
                elif m == "static-download":
                    ok_all &= bool(static_ffmpeg(job, data, env["os"]["arch"]))
                elif m == "winget":
                    ok_all &= bool(run(["winget", "install", "--id", "Gyan.FFmpeg", "-e", "--accept-source-agreements", "--accept-package-agreements"]))
            activate(data)
            newenv = detect(data, env.get("port"), net=False)
            job.results = {c["id"]: c["state"] for c in plan(newenv)}
            job.say("resultado: " + ", ".join("%s=%s" % kv for kv in job.results.items()))
            job.status = "done" if ok_all and all(v == "ok" for k, v in job.results.items() if k in choices) else "failed"
        except Exception as e:  # noqa: BLE001
            job.say("erro inesperado: %s" % e)
            job.status = "failed"
        job.finished = time.time()

    threading.Thread(target=work, daemon=True).start()
    return jid


def job_view(jid, frm=0):
    j = JOBS.get(jid)
    return j.view(frm) if j else None


# ----------------------------------------------------------------------------
# informações de mídia: ffprobe, ou ffmpeg quando o ffprobe não existe
# ----------------------------------------------------------------------------
def media_probe(path, use_ffprobe=True):
    """Retorna {'duration','streams':[{'type','codec','width','height','fps'}],'tags':{}}; None se ilegível."""
    if use_ffprobe and shutil.which("ffprobe"):
        rc, out = _run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", path], 60)
        if rc == 0:
            try:
                j = json.loads(out)
                st = []
                for s in j.get("streams", []):
                    fr = (s.get("r_frame_rate") or "0/1").split("/")
                    st.append({"type": s.get("codec_type"), "codec": s.get("codec_name"), "width": s.get("width"), "height": s.get("height"), "fps": (float(fr[0]) / float(fr[1])) if len(fr) == 2 and float(fr[1]) else None, "fps_frac": s.get("r_frame_rate")})
                return {"duration": float((j.get("format") or {}).get("duration") or 0) or None, "streams": st, "tags": {k.lower(): v for k, v in ((j.get("format") or {}).get("tags") or {}).items()}, "via": "ffprobe"}
            except Exception:  # noqa: BLE001
                pass
    if not shutil.which("ffmpeg"):
        return None
    rc, out = _run(["ffmpeg", "-hide_banner", "-i", path], 60)  # sai com código 1 (sem saída) mas imprime tudo no stderr
    if "Stream #" not in out:
        return None
    d = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", out)
    st = []
    for m in re.finditer(r"Stream #\d+:\d+[^:]*:\s*(Video|Audio|Subtitle):\s*([^\s,]+)(.*)", out):
        s = {"type": m.group(1).lower(), "codec": m.group(2).rstrip(","), "width": None, "height": None, "fps": None, "fps_frac": None}
        wh = re.search(r"\b(\d{2,5})x(\d{2,5})\b", m.group(3))
        fp = re.search(r"([\d.]+)\s*fps", m.group(3))
        if s["type"] == "video":
            if wh:
                s["width"], s["height"] = int(wh.group(1)), int(wh.group(2))
            if fp:
                s["fps"] = float(fp.group(1))
                s["fps_frac"] = "%d/1" % round(s["fps"]) if abs(s["fps"] - round(s["fps"])) < 0.01 else "%d/1001" % round(s["fps"] * 1001 / 1000.0)
        st.append(s)
    tags = {}
    meta = re.search(r"\n  Metadata:\n((?:    .*\n)+)", out + "\n")
    if meta:
        for l in meta.group(1).splitlines():
            if ":" in l:
                k, v = l.split(":", 1)
                tags[k.strip().lower()] = v.strip()
    return {"duration": (int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3))) if d else None, "streams": st, "tags": tags, "via": "ffmpeg"}


if __name__ == "__main__":
    data = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    os.makedirs(data, exist_ok=True)
    e = detect(data)
    print(json.dumps({"env": e, "plan": plan(e), "recommended_config": recommend_config(e)}, indent=2, ensure_ascii=False))
