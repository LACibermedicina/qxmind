#!/usr/bin/env python3
"""Testes do analisador de recursos e do instalador de dependências (sem depender de internet)."""
import hashlib, http.server, io, json, os, shutil, sys, tarfile, tempfile, threading, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vsi_env as E

FAILS = 0
def ok(c, label, extra=""):
    global FAILS
    print(("  OK   " if c else "  FALHA ") + label + ("  " + str(extra) if extra != "" else ""))
    if not c:
        FAILS += 1

ORIG_PATH = os.environ["PATH"]
data = tempfile.mkdtemp(prefix="env_")
print("== Detecção")
env = E.detect(data, port=18999, net=False)
ok(env["cpu"] >= 1 and env["disk_free_gb"] > 0 and env["python"]["ok"], "CPU, disco e Python detectados", "%d núcleos, %.1f GB livres, Python %s" % (env["cpu"], env["disk_free_gb"], env["python"]["version"]))
ok(env["os"]["system"] in ("Linux", "Darwin", "Windows") and env["os"]["arch"], "SO e arquitetura", env["os"]["pretty"] + " / " + env["os"]["arch"])
ok(env["tools"]["ffmpeg"]["path"] and env["modules"]["numpy"] and env["modules"]["opencv"], "ffmpeg, numpy e OpenCV reconhecidos neste servidor", "ffmpeg %s" % env["tools"]["ffmpeg"]["version"])
ok(env["port_free"] in (True, False), "porta verificada")
cfg = E.recommend_config(env)
ok(1 <= cfg["workers"] <= 8 and 1 <= cfg["verify_slots"] <= 4 and cfg["max_upload_mb"] >= 100, "configuração recomendada pelos recursos", {k: cfg[k] for k in ("workers", "verify_slots", "max_upload_mb", "job_timeout_min")})
small = dict(env, cpu=1, ram_gb=1.0, disk_free_gb=5.0)
big = dict(env, cpu=32, ram_gb=128.0, disk_free_gb=2000.0)
cs, cb = E.recommend_config(small), E.recommend_config(big)
ok(cs["workers"] == 1 and cs["verify_slots"] == 1 and cs["metrics_retention_days"] == 30 and cs["job_timeout_min"] == 240, "servidor pequeno: 1 conversão, 1 vaga, retenção curta, timeout maior", cs["max_upload_mb"])
ok(cb["workers"] == 8 and cb["verify_slots"] == 4 and cb["max_upload_mb"] == 4000, "servidor grande: limites máximos respeitados")

print("== Plano de instalação")
pl = {c["id"]: c for c in E.plan(env)}
ok(all(pl[c]["state"] == "ok" for c in pl), "tudo presente → plano sem pendências")
miss = {c["id"]: c for c in E.plan(env, force_missing=("ffmpeg", "numpy", "opencv"))}
ok(all(miss[c]["state"] == "missing" for c in miss), "componentes ausentes simulados aparecem como 'missing'")
fake = dict(env, root=False, sudo=False, pkg="apt-get", net={"pypi.org": True, "johnvansickle.com": True}, os=dict(env["os"], system="Linux", arch="amd64"), python=dict(env["python"], pip=True, lzma=True))
m = {c["id"]: c for c in E.plan(fake, force_missing=("ffmpeg", "numpy", "opencv"))}
f = {x["id"]: x for x in m["ffmpeg"]["methods"]}
ok(not f["system-pkg"]["feasible"] and "root" in f["system-pkg"]["why"] and f["static-download"]["feasible"] and m["ffmpeg"]["recommended"] == "static-download", "sem root: recomenda o binário estático (sem root)")
ok(m["numpy"]["recommended"] == "pip-target" and m["opencv"]["recommended"] == "pip-target", "sem root: pip em pasta local")
root = dict(fake, root=True)
mr = {c["id"]: c for c in E.plan(root, force_missing=("ffmpeg",))}
ok(mr["ffmpeg"]["recommended"] == "system-pkg" and "apt-get install -y ffmpeg" in " ".join(mr["ffmpeg"]["methods"][0]["commands"]), "com root: pacote do sistema (apt-get install -y ffmpeg)")
off = dict(fake, net={"pypi.org": False, "johnvansickle.com": False})
mo = {c["id"]: c for c in E.plan(off, force_missing=("ffmpeg", "numpy"))}
ok(mo["ffmpeg"]["recommended"] is None and mo["numpy"]["recommended"] is None and "pypi" in mo["numpy"]["methods"][0]["why"], "sem internet nem root: sem método automático, com o motivo explicado")
nopip = dict(fake, python=dict(fake["python"], pip=False))
ok(not {x["id"]: x for x in E.plan(nopip, force_missing=("numpy",))[1]["methods"]}["pip-target"]["feasible"], "pip ausente é detectado")

print("== Instalação real do binário estático (servidor local de teste)")
srv_dir = tempfile.mkdtemp(prefix="mirror_")
inner = io.BytesIO()
with tarfile.open(os.path.join(srv_dir, "ffmpeg-release-amd64-static.tar.xz"), "w:xz") as tf:
    for n, body in (("ffmpeg-7.0-amd64-static/ffmpeg", b"#!/bin/sh\necho 'ffmpeg version 7.0-static'\n"), ("ffmpeg-7.0-amd64-static/ffprobe", b"#!/bin/sh\necho 'ffprobe version 7.0-static'\n"), ("ffmpeg-7.0-amd64-static/manpages/ffmpeg.1", b"x")):
        ti = tarfile.TarInfo(n); ti.size = len(body); ti.mode = 0o755; tf.addfile(ti, io.BytesIO(body))
md5 = hashlib.md5(open(os.path.join(srv_dir, "ffmpeg-release-amd64-static.tar.xz"), "rb").read()).hexdigest()
open(os.path.join(srv_dir, "ffmpeg-release-amd64-static.tar.xz.md5"), "w").write(md5 + "  ffmpeg-release-amd64-static.tar.xz\n")
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=srv_dir, **k)
    def log_message(s, *a): pass
httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=httpd.serve_forever, daemon=True).start()
base = "http://127.0.0.1:%d" % httpd.server_address[1]
job = E.Job("t")
d1 = tempfile.mkdtemp(prefix="dl_")
ok(E.static_ffmpeg(job, d1, "amd64", base) is True, "baixa, confere o MD5 e extrai ffmpeg/ffprobe")
b = os.path.join(d1, "deps", "bin")
ok(os.access(os.path.join(b, "ffmpeg"), os.X_OK) and os.access(os.path.join(b, "ffprobe"), os.X_OK) and not os.path.exists(os.path.join(b, "ffmpeg.1")), "só os binários são extraídos (sem caminhos arbitrários), com permissão de execução")
ok(any("MD5 conferido" in l for l in job.log), "MD5 conferido no log")
open(os.path.join(srv_dir, "ffmpeg-release-amd64-static.tar.xz.md5"), "w").write("0" * 32 + "  x\n")
job2 = E.Job("t2")
ok(E.static_ffmpeg(job2, tempfile.mkdtemp(prefix="dl_"), "amd64", base) is False and any("MD5 diferente" in l for l in job2.log), "MD5 divergente: instalação recusada")
os.environ_backup = dict(os.environ)
E.activate(d1)
import shutil as sh
ok(sh.which("ffmpeg") and os.path.dirname(sh.which("ffmpeg")) == b, "activate(): data/deps/bin passa a valer no PATH sem reiniciar")
httpd.shutdown()

print("== pip em pasta local (wheel local, sem internet)")
wd = tempfile.mkdtemp(prefix="wheels_")
with zipfile.ZipFile(os.path.join(wd, "numpy-9.9.9-py3-none-any.whl"), "w") as z:
    z.writestr("numpy/__init__.py", "__version__='9.9.9'\n")
    z.writestr("numpy-9.9.9.dist-info/METADATA", "Metadata-Version: 2.1\nName: numpy\nVersion: 9.9.9\n")
    z.writestr("numpy-9.9.9.dist-info/WHEEL", "Wheel-Version: 1.0\nGenerator: t\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
    z.writestr("numpy-9.9.9.dist-info/RECORD", "")
E.PIP_EXTRA = ["--no-index", "--find-links", wd]
d2 = tempfile.mkdtemp(prefix="pip_")
env2 = E.detect(d2, net=False)
jid = E.start_job(d2, env2, {"numpy": "pip-target"}, force_missing=("numpy",))
for _ in range(300):
    v = E.job_view(jid)
    if v["status"] != "running": break
    time.sleep(0.1)
ok(os.path.isfile(os.path.join(d2, "deps", "site-packages", "numpy", "__init__.py")), "pip install --target instalou o pacote em data/deps/site-packages", v["status"])
ok(any("pip" in l and "--target" in l for l in v["log"]), "comando executado aparece no log")
bad = E.start_job(d2, env2, {"ffmpeg": "rm -rf /"}, force_missing=())
ok(E.job_view(bad)["status"] == "failed" and any("inválida" in l for l in E.job_view(bad)["log"]), "opção fora da lista fixa é rejeitada (nada de comando arbitrário)")

print("== Trabalho completo com executor simulado")
d3 = tempfile.mkdtemp(prefix="job_")
env3 = dict(E.detect(d3, net=False), root=True, pkg="apt-get")
seen = []
def runner(argv, **kw):
    seen.append(argv)
    if argv[:2] == ["apt-get", "install"]:
        os.makedirs(os.path.join(d3, "deps", "bin"), exist_ok=True)
        for n in ("ffmpeg", "ffprobe"):
            p = os.path.join(d3, "deps", "bin", n); open(p, "w").write("#!/bin/sh\necho 'ffmpeg version 9'\n"); os.chmod(p, 0o755)
    return True
jid = E.start_job(d3, env3, {"ffmpeg": "system-pkg"}, runner=runner, force_missing=("ffmpeg",))
for _ in range(100):
    v = E.job_view(jid)
    if v["status"] != "running": break
    time.sleep(0.05)
ok(["apt-get", "update"] in seen and ["apt-get", "install", "-y", "ffmpeg"] in seen, "apt-get update + install -y ffmpeg executados em ordem")
ok(v["status"] == "done" and v["results"].get("ffmpeg") == "ok", "após instalar, o componente é reavaliado como ok", v["results"])

print("== Informações de mídia sem ffprobe")
os.environ["PATH"] = ORIG_PATH  # remove os falsos ffmpeg do teste
sys.path[:] = [p for p in sys.path if "/pip_" not in p and "/job_" not in p and "/dl_" not in p]  # remove o numpy falso do teste de pip
sys.path.insert(0, HERE)
import vsi_stego as vs
demo = os.path.join(tempfile.mkdtemp(prefix="m_"), "d.mp4")
vs.make_demo_video(demo, 2, 24, (320, 180))
a, b2 = E.media_probe(demo), E.media_probe(demo, use_ffprobe=False)
va, vb = [s for s in a["streams"] if s["type"] == "video"][0], [s for s in b2["streams"] if s["type"] == "video"][0]
ok(a["via"] == "ffprobe" and b2["via"] == "ffmpeg", "dois caminhos: ffprobe e alternativa só com ffmpeg")
ok((va["width"], va["height"]) == (vb["width"], vb["height"]) == (320, 180) and abs(va["fps"] - vb["fps"]) < 0.5 and abs(a["duration"] - b2["duration"]) < 0.2, "resolução, fps e duração coincidem", "%s x %s, %.1f fps, %.2fs" % (vb["width"], vb["height"], vb["fps"], b2["duration"]))
ok(any(s["type"] == "audio" for s in b2["streams"]), "presença de áudio detectada sem ffprobe")
ok(E.media_probe("/tmp/nao_existe.mp4", use_ffprobe=False) is None, "arquivo inexistente: None")
print("\n%s" % ("TODOS OS TESTES PASSARAM" if not FAILS else "%d FALHA(S)" % FAILS))
sys.exit(1 if FAILS else 0)
