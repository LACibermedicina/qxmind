#!/usr/bin/env python3
"""Gera o PACOTE DE INSTALAÇÃO (zip) com SHA256SUMS para o instalador conferir a integridade.  Uso: python3 make_package.py [saida.zip]"""
import hashlib, os, re, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "qxmind-install-package.zip")
SKIP_DIRS = {"__pycache__", "node_modules", "data", ".git"}
SKIP_FILES = {"LEIA-ME-PRIMEIRO.txt", "bundle.js", "qx_learn.html", "qx_preview.html"}
version = re.search(r'VERSION = "([^"]+)"', open(os.path.join(HERE, "vsi_server.py"), encoding="utf-8").read()).group(1)
files = []
for root, dirs, fs in os.walk(HERE):
    dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
    for f in sorted(fs):
        rel = os.path.relpath(os.path.join(root, f), HERE)
        if f in SKIP_FILES or f.endswith((".pyc", ".zip")) or rel == "SHA256SUMS":
            continue
        files.append(rel)
sums = "".join("%s  %s\n" % (hashlib.sha256(open(os.path.join(HERE, r), "rb").read()).hexdigest(), r) for r in files)
open(os.path.join(HERE, "SHA256SUMS"), "w").write(sums)
readme_first = """QXMIND %s — PACOTE DE INSTALAÇÃO

1) Descompacte e entre na pasta:        unzip qxmind-install-package.zip && cd qxmind
2) VPS Ubuntu/Debian (recomendado):     sudo ./deploy-vps.sh --email voce@seudominio.com.br
   Outro Linux com domínio:              sudo ./install.sh --domain qxmind.seudominio.com.br --email voce@seudominio.com.br --nginx --tls
   Sem domínio / só para testar:         ./install.sh --no-systemd
3) Abra o endereço mostrado no final, digite o CÓDIGO DE INSTALAÇÃO e siga o assistente.
   Ele analisa o servidor, instala o que faltar, cria o administrador e termina com o CERTIFICADO de prontidão.

Detalhes, contêiner (Docker), Windows, backup e restauração: INSTALL.md
""" % version
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for r in files + ["SHA256SUMS"]:
        info = zipfile.ZipInfo("qxmind/" + r.replace(os.sep, "/"))
        info.external_attr = ((0o755 if r.endswith(".sh") else 0o644) << 16)
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, open(os.path.join(HERE, r), "rb").read())
    z.writestr("qxmind/LEIA-ME-PRIMEIRO.txt", readme_first)
print("pacote %s: %d arquivos, %.2f MB -> %s" % (version, len(files) + 2, os.path.getsize(OUT) / 1048576.0, os.path.abspath(OUT)))
