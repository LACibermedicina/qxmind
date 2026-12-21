#!/usr/bin/env bash
# QXMind — instalação em uma linha (Ubuntu/Debian, como root):
#   curl -fsSL https://raw.githubusercontent.com/LACibermedicina/qxmind/main/qx.sh | bash -s SEU_EMAIL
# Baixa/atualiza o código em /opt/qxmind-src, escolhe uma porta interna livre acima de 1000
# (só em 127.0.0.1), publica qxmind.m3d.pro pelo proxy reverso e emite o HTTPS. Não altera outros sites.
set -euo pipefail
EMAIL="${1:-}"; DOMAIN="${QX_DOMAIN:-qxmind.m3d.pro}"; REPO="${QX_REPO:-https://github.com/LACibermedicina/qxmind}"; SRC="${QX_SRC:-/opt/qxmind-src}"
[ "$(id -u)" = 0 ] || { echo "Rode como root (ou: sudo bash)"; exit 1; }
[ -n "$EMAIL" ] || { echo "Uso: ... | bash -s SEU_EMAIL"; exit 1; }
FREE=$(df -Pm / | awk 'NR==2{print $4}'); echo "==> Espaço livre no disco: ${FREE} MB"
[ "$FREE" -ge 1500 ] || { echo "ERRO: menos de 1,5 GB livre. Libere espaço (ex.: apt-get clean; journalctl --vacuum-size=200M) e rode de novo."; exit 1; }
command -v git >/dev/null || { echo "==> Instalando git"; apt-get update -qq; DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git >/dev/null; }
if [ -d "$SRC/.git" ]; then git -C "$SRC" fetch -q origin main && git -C "$SRC" reset -q --hard origin/main; else git clone -q --depth 1 "$REPO" "$SRC"; fi
P=""; for p in $(seq 8090 8990); do ss -ltnH | awk '{print $4}' | grep -qE ":$p\$" || { P=$p; break; }; done
[ -f /etc/systemd/system/qxmind.service ] && P="$(sed -n 's/.*--port \([0-9]*\).*/\1/p' /etc/systemd/system/qxmind.service | head -1)"
[ -n "$P" ] && [ "$P" -gt 1000 ] || { echo "ERRO: nenhuma porta livre entre 8090 e 8990"; exit 1; }
echo "==> Porta interna: 127.0.0.1:$P  ·  domínio: $DOMAIN"
cd "$SRC"; bash ./deploy-vps.sh --check --domain "$DOMAIN" --port "$P"
bash ./deploy-vps.sh --email "$EMAIL" --domain "$DOMAIN" --port "$P"
echo; echo "==> Pronto. Teste: curl -sI https://$DOMAIN | head -1   ·   senha: cat /root/qxmind-acesso.txt"
