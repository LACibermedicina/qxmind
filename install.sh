#!/usr/bin/env bash
# =============================================================================
#  QXMind — instalador do servidor (Linux/macOS)
#  Prepara tudo no lado do servidor para o primeiro acesso: usuário do serviço,
#  arquivos, dependências, serviço systemd endurecido, proxy nginx (HTTPS opcional),
#  backup, e termina rodando o CERTIFICADO DE PRONTIDÃO.
#
#  Exemplos
#    sudo ./install.sh --domain selos.exemplo.com.br --email ti@exemplo.com.br --nginx --tls
#    ./install.sh --no-systemd --prefix ~/qxmind --data ~/qxmind-data         (sem root, só para o seu usuário)
#    sudo ./install.sh --unattended-file admin.json --domain selos.exemplo.com.br --nginx --tls
# =============================================================================
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PREFIX="" DATA="" SVC_USER="qxmind" PORT=8080 HOST="127.0.0.1" DOMAIN="" EMAIL=""
NGINX=0 TLS=0 SYSTEMD=1 START=1 DEPS=auto DRY=0 RENDER="" UNATT="" UNINSTALL=0 PURGE=0 YES=0
BACKUP_TIMER=0 FIREWALL=0 STATUS=0 PYBIN="${PYTHON:-python3}" ENVFILE="" KEEPENV=0

c_ok=$'\033[1;32m'; c_wn=$'\033[1;33m'; c_er=$'\033[1;31m'; c_off=$'\033[0m'
log()  { printf '%s==>%s %s\n' "$c_ok" "$c_off" "$*"; }
warn() { printf '%s!!%s  %s\n' "$c_wn" "$c_off" "$*" >&2; }
die()  { printf '%sERRO:%s %s\n' "$c_er" "$c_off" "$*" >&2; exit 1; }
run()  { if [ "$DRY" = 1 ]; then echo "[simulação] $*"; else "$@"; fi; }

usage() { cat <<'U'
Uso: install.sh [opções]

  --prefix DIR           onde instalar o programa      (padrão: /opt/qxmind; sem root: ~/qxmind)
  --data DIR             pasta de dados (banco, vídeos, chaves, backups)  (padrão: /var/lib/qxmind; sem root: ~/qxmind-data)
  --user NOME            usuário do serviço            (padrão: qxmind — criado se não existir)
  --host ENDEREÇO        onde o app escuta             (padrão: 127.0.0.1; use 0.0.0.0 só sem proxy)
  --port N               porta do app                  (padrão: 8080)
  --domain NOME          domínio público (para nginx, HTTPS e endereço padrão do sistema)
  --email E-MAIL         e-mail do certificado HTTPS (Let's Encrypt)
  --nginx                instala a configuração do proxy nginx
  --tls                  obtém o certificado HTTPS com certbot (exige --nginx, --domain e --email)
  --no-systemd           não cria serviço; inicia em segundo plano para o usuário atual
  --no-start             instala sem iniciar
  --deps auto|skip       instala ffmpeg/NumPy/OpenCV que faltarem (padrão: auto)
  --unattended-file F    instala o sistema sozinho no primeiro start (JSON com admin_email, admin_password, base_url…)
  --env-file F           importa credenciais (IA, e-mail, vídeo) de um arquivo .env para o cofre do servidor (e apaga o arquivo; use --keep-env para manter)
  --keep-env             não apaga o arquivo .env depois de importar
  --backup-timer         agenda também um backup externo diário (systemd timer)
  --firewall             libera as portas no ufw, se houver
  --render-only DIR      só gera os arquivos de configuração em DIR e sai (não altera o sistema)
  --dry-run              mostra o que faria, sem fazer
  --status               mostra o estado do serviço e roda o certificado
  --uninstall [--purge]  remove serviço e proxy (--purge apaga também programa e DADOS)
  --yes                  não pergunta nada
U
}

while [ $# -gt 0 ]; do
  case "$1" in
    --prefix) PREFIX="$2"; shift 2;; --data) DATA="$2"; shift 2;; --user) SVC_USER="$2"; shift 2;;
    --host) HOST="$2"; shift 2;; --port) PORT="$2"; shift 2;; --domain) DOMAIN="$2"; shift 2;; --email) EMAIL="$2"; shift 2;;
    --nginx) NGINX=1; shift;; --tls) TLS=1; shift;; --no-systemd) SYSTEMD=0; shift;; --no-start) START=0; shift;;
    --env-file) ENVFILE="$2"; shift 2;; --keep-env) KEEPENV=1; shift;;
    --deps) DEPS="$2"; shift 2;; --unattended-file) UNATT="$2"; shift 2;; --backup-timer) BACKUP_TIMER=1; shift;;
    --firewall) FIREWALL=1; shift;; --render-only) RENDER="$2"; shift 2;; --dry-run) DRY=1; shift;;
    --status) STATUS=1; shift;; --uninstall) UNINSTALL=1; shift;; --purge) PURGE=1; shift;; --yes|-y) YES=1; shift;;
    -h|--help) usage; exit 0;; *) usage; die "opção desconhecida: $1";;
  esac
done

IS_ROOT=0; [ "$(id -u)" = "0" ] && IS_ROOT=1
if [ "$IS_ROOT" = 0 ]; then
  [ -z "$PREFIX" ] && PREFIX="$HOME/qxmind"; [ -z "$DATA" ] && DATA="$HOME/qxmind-data"; SVC_USER="$(id -un)"
else
  [ -z "$PREFIX" ] && PREFIX="/opt/qxmind"; [ -z "$DATA" ] && DATA="/var/lib/qxmind"
fi
[ "$SYSTEMD" = 0 ] && SVC_USER="$(id -un)"   # sem systemd o servidor roda como quem executou o script
case "$PORT" in ''|*[!0-9]*) die "porta inválida: $PORT";; esac
case "$DOMAIN$EMAIL" in *[[:space:]\|\&\;\$\`\"\'\\]*) die "domínio/e-mail com caracteres inválidos";; esac
UNIT_NAME="qxmind"; BACKUPDIR="${DATA}-backups"

# ----------------------------------------------------------------------------- modelos
render() {  # render ENTRADA SAÍDA
  local protect="true"; case "$PREFIX" in /home/*|/root/*) protect="read-only";; esac
  local unatt=""; [ -n "$UNATT" ] && unatt=" --unattended $DATA/install.json"
  sed -e "s|@@PREFIX@@|$PREFIX|g" -e "s|@@DATA@@|$DATA|g" -e "s|@@USER@@|$SVC_USER|g" -e "s|@@PY@@|$PYPATH|g" \
      -e "s|@@HOST@@|$HOST|g" -e "s|@@PORT@@|$PORT|g" -e "s|@@DOMAIN@@|${DOMAIN:-_}|g" -e "s|@@PROTECTHOME@@|$protect|g" \
      -e "s|@@UNATT_ARG@@|$unatt|g" -e "s|@@BACKUPDIR@@|$BACKUPDIR|g" "$1" > "$2"
}
PYPATH="$(command -v "$PYBIN" 2>/dev/null || echo /usr/bin/python3)"

if [ -n "$RENDER" ]; then
  mkdir -p "$RENDER"
  render "$HERE/deploy/qxmind.service.in" "$RENDER/qxmind.service"
  render "$HERE/deploy/nginx.conf.in" "$RENDER/nginx-qxmind.conf"
  render "$HERE/deploy/Caddyfile.in" "$RENDER/Caddyfile"
  render "$HERE/deploy/qxmind-backup.service.in" "$RENDER/qxmind-backup.service"
  render "$HERE/deploy/qxmind-backup.timer.in" "$RENDER/qxmind-backup.timer"
  log "arquivos de configuração gerados em $RENDER"; ls "$RENDER"; exit 0
fi

as_user() {  # executa como o usuário do serviço
  if [ "$IS_ROOT" = 1 ] && [ "$SVC_USER" != "root" ]; then
    if command -v runuser >/dev/null 2>&1; then runuser -u "$SVC_USER" -- "$@"; else su -s /bin/sh "$SVC_USER" -c "$(printf '%q ' "$@")"; fi
  else "$@"; fi
}
health() { "$PYPATH" - "$PORT" <<'P'
import sys,urllib.request
try:
    sys.exit(0 if b'"ok": true' in urllib.request.urlopen("http://127.0.0.1:%s/api/health"%sys.argv[1],timeout=3).read() else 1)
except Exception: sys.exit(1)
P
}
wait_health() { local i; for i in $(seq 1 "${1:-40}"); do health && return 0; sleep 1; done; return 1; }
installed_flag() { [ -f "$DATA/install.lock" ]; }

# ----------------------------------------------------------------------------- status / desinstalação
if [ "$STATUS" = 1 ]; then
  [ "$SYSTEMD" = 1 ] && command -v systemctl >/dev/null 2>&1 && systemctl --no-pager status "$UNIT_NAME" 2>/dev/null | sed -n 1,8p || true
  if health; then log "servidor respondendo em http://127.0.0.1:$PORT"; else warn "servidor não responde na porta $PORT"; fi
  if installed_flag; then as_user "$PYPATH" "$PREFIX/vsi_server.py" --doctor --data "$DATA" || true; else warn "sistema ainda não instalado: abra o endereço no navegador"; [ -f "$DATA/INSTALL_CODE.txt" ] && echo "Código de instalação: $(cat "$DATA/INSTALL_CODE.txt")"; fi
  exit 0
fi
if [ "$UNINSTALL" = 1 ]; then
  if [ "$PURGE" = 1 ] && [ "$YES" = 0 ]; then read -r -p "Apagar $PREFIX e TODOS os dados em $DATA? Digite APAGAR: " a; [ "$a" = "APAGAR" ] || die "cancelado"; fi
  # só mexe no serviço e no proxy quando eles pertencem a ESTA instalação (nunca com --no-systemd)
  UF="/etc/systemd/system/$UNIT_NAME.service"
  if [ "$SYSTEMD" = 1 ] && [ -f "$UF" ] && ! grep -qF -- "$DATA" "$UF"; then SYSTEMD=0; warn "o serviço $UNIT_NAME é de outra instalação; não mexi nele"; fi
  if [ "$SYSTEMD" = 1 ] && [ "$IS_ROOT" = 1 ] && command -v systemctl >/dev/null 2>&1; then
    run systemctl disable --now "$UNIT_NAME-update.path" "$UNIT_NAME-update-check.timer" 2>/dev/null || true
    run rm -f "/etc/systemd/system/$UNIT_NAME-update.path" "/etc/systemd/system/$UNIT_NAME-update.service" "/etc/systemd/system/$UNIT_NAME-update-check.service" "/etc/systemd/system/$UNIT_NAME-update-check.timer" "/usr/local/sbin/$UNIT_NAME-update"
    run systemctl disable --now "$UNIT_NAME" 2>/dev/null || true; run systemctl disable --now "$UNIT_NAME-backup.timer" 2>/dev/null || true
    run rm -f "/etc/systemd/system/$UNIT_NAME.service" "/etc/systemd/system/$UNIT_NAME-backup.service" "/etc/systemd/system/$UNIT_NAME-backup.timer"; run systemctl daemon-reload || true
    run rm -f "/etc/nginx/conf.d/$UNIT_NAME.conf" "/etc/nginx/sites-enabled/$UNIT_NAME.conf" "/etc/nginx/sites-available/$UNIT_NAME.conf"
    command -v nginx >/dev/null 2>&1 && run systemctl reload nginx 2>/dev/null || true
  fi
  if [ -f "$DATA/server.pid" ]; then kill "$(cat "$DATA/server.pid")" 2>/dev/null || true; rm -f "$DATA/server.pid"; fi
  if [ "$PURGE" = 1 ]; then run rm -rf "$PREFIX" "$DATA" "$BACKUPDIR"; log "programa e dados removidos"; else log "serviço removido; programa e dados mantidos em $PREFIX e $DATA"; fi
  exit 0
fi

# ----------------------------------------------------------------------------- pré-requisitos
log "Verificando o servidor"
command -v "$PYBIN" >/dev/null 2>&1 || die "Python 3 não encontrado. Instale (ex.: apt install python3) e rode de novo."
"$PYPATH" -c 'import sys; sys.exit(0 if sys.version_info >= (3,8) else 1)' || die "Python 3.8 ou superior é necessário ($("$PYPATH" -V 2>&1))."
"$PYPATH" -c 'import sqlite3, hashlib, ssl' 2>/dev/null || die "O Python não tem sqlite3/ssl (instale python3 completo)."
OWN=0   # reinstalação por cima: a porta é do próprio serviço
[ "$SYSTEMD" = 1 ] && [ "$IS_ROOT" = 1 ] && command -v systemctl >/dev/null 2>&1 && systemctl is-active --quiet "$UNIT_NAME" 2>/dev/null && grep -qs -- "--port $PORT " "/etc/systemd/system/$UNIT_NAME.service" && OWN=1
[ "$OWN" = 1 ] || "$PYPATH" - "$PORT" <<'P' || die "A porta $PORT já está em uso: escolha outra com --port."
import socket,sys
s=socket.socket()
try: s.bind(("127.0.0.1",int(sys.argv[1])))
except OSError: sys.exit(1)
P
FREE_KB="$(df -Pk "$(dirname "$DATA")" 2>/dev/null | awk 'NR==2{print $4}')"; [ -n "${FREE_KB:-}" ] && [ "$FREE_KB" -lt 2097152 ] && warn "menos de 2 GB livres em $(dirname "$DATA")"
if [ "$IS_ROOT" = 0 ]; then
  [ "$NGINX" = 1 ] || [ "$TLS" = 1 ] || [ "$BACKUP_TIMER" = 1 ] || [ "$FIREWALL" = 1 ] && warn "sem root: proxy, HTTPS, timer e firewall foram ignorados"
  NGINX=0; TLS=0; BACKUP_TIMER=0; FIREWALL=0; SYSTEMD=0
fi
[ "$SYSTEMD" = 1 ] && ! command -v systemctl >/dev/null 2>&1 && { warn "systemd não encontrado: iniciando em segundo plano"; SYSTEMD=0; }
[ "$TLS" = 1 ] && { [ "$NGINX" = 1 ] && [ -n "$DOMAIN" ] && [ -n "$EMAIL" ] || die "--tls exige --nginx, --domain e --email"; }
if [ -f "$HERE/SHA256SUMS" ] && command -v sha256sum >/dev/null 2>&1; then
  (cd "$HERE" && sha256sum -c --quiet SHA256SUMS) && log "integridade do pacote conferida (SHA256SUMS)" || die "O pacote está corrompido ou foi alterado (SHA256SUMS não confere)."
else warn "SHA256SUMS ausente: integridade do pacote não conferida"; fi
[ -n "$ENVFILE" ] && [ ! -f "$ENVFILE" ] && die "arquivo não encontrado: $ENVFILE"
[ -n "$UNATT" ] && { [ -f "$UNATT" ] || die "arquivo não encontrado: $UNATT"; "$PYPATH" -c "import json,sys;d=json.load(open(sys.argv[1]));assert d.get('admin_email') and len(d.get('admin_password',''))>=10" "$UNATT" || die "$UNATT precisa de admin_email e admin_password (10+ caracteres)"; }

# ----------------------------------------------------------------------------- usuário, arquivos, dados
if [ "$IS_ROOT" = 1 ] && [ "$SVC_USER" != "root" ] && ! id "$SVC_USER" >/dev/null 2>&1; then
  log "Criando o usuário do serviço: $SVC_USER"
  run useradd --system --home-dir "$DATA" --no-create-home --shell /usr/sbin/nologin "$SVC_USER" 2>/dev/null || run adduser --system --home "$DATA" --no-create-home --shell /usr/sbin/nologin "$SVC_USER"
fi
if [ "$PREFIX" != "$HERE" ]; then
  log "Copiando o programa para $PREFIX"
  run mkdir -p "$PREFIX"
  if [ "$DRY" = 0 ]; then tar -C "$HERE" --exclude=./data --exclude=./.git --exclude=__pycache__ --exclude=./node_modules --exclude='./apps/*/node_modules' -cf - . | tar -C "$PREFIX" -xf -; fi
fi
run mkdir -p "$DATA"; run chmod 750 "$DATA"
if [ "$IS_ROOT" = 1 ] && [ "$SVC_USER" != "root" ]; then run chown -R "root:root" "$PREFIX"; run chown -R "$SVC_USER:$SVC_USER" "$DATA"; fi
if [ "$DRY" = 0 ]; then
  scheme="http"; [ "$TLS" = 1 ] && scheme="https"
  base=""; [ -n "$DOMAIN" ] && base="$scheme://$DOMAIN"
  "$PYPATH" - "$DATA/install_defaults.json" "$base" "$TLS" <<'P'
import json,sys
d={}
if sys.argv[2]: d["base_url"]=sys.argv[2]; d["secure_cookies"]=sys.argv[3]=="1"
json.dump(d,open(sys.argv[1],"w"))
P
  if [ -n "$UNATT" ]; then install -m 600 "$UNATT" "$DATA/install.json"; rm -f "$UNATT"; log "arquivo de instalação automática guardado em $DATA/install.json (será apagado após o uso)"; fi
  [ "$IS_ROOT" = 1 ] && [ "$SVC_USER" != "root" ] && chown -R "$SVC_USER:$SVC_USER" "$DATA"
fi

# ----------------------------------------------------------------------------- credenciais das integrações
if [ -n "$ENVFILE" ] && [ "$DRY" = 0 ]; then
  log "Importando credenciais para o cofre do servidor ($DATA/secrets.json, permissão 0600)"
  "$PYPATH" "$PREFIX/vsi_server.py" --import-env "$ENVFILE" --data "$DATA" || die "não consegui importar $ENVFILE"
  [ "$IS_ROOT" = 1 ] && [ "$SVC_USER" != "root" ] && chown "$SVC_USER:$SVC_USER" "$DATA/secrets.json" 2>/dev/null || true
  if [ "$KEEPENV" = 0 ]; then rm -f "$ENVFILE"; log "arquivo .env apagado (as chaves agora estão só no cofre)"; else warn "o arquivo $ENVFILE foi mantido: proteja-o (chmod 600) ou apague"; fi
fi

# ----------------------------------------------------------------------------- dependências
if [ "$DEPS" = "auto" ]; then
  log "Instalando o que faltar (ffmpeg, NumPy, OpenCV)"
  if [ "$DRY" = 1 ]; then echo "[simulação] $PYPATH $PREFIX/vsi_server.py --install-deps --data $DATA"
  else
    "$PYPATH" "$PREFIX/vsi_server.py" --install-deps --data "$DATA" || warn "algumas dependências não foram instaladas: o sistema inicia em modo reduzido; use a aba Sistema depois."
    [ "$IS_ROOT" = 1 ] && [ "$SVC_USER" != "root" ] && chown -R "$SVC_USER:$SVC_USER" "$DATA"
  fi
fi

# ----------------------------------------------------------------------------- serviço, proxy, backup
if [ "$SYSTEMD" = 1 ]; then
  log "Criando o serviço systemd ($UNIT_NAME)"
  if [ "$DRY" = 0 ]; then render "$HERE/deploy/qxmind.service.in" "/etc/systemd/system/$UNIT_NAME.service"; fi
  run systemctl daemon-reload; run systemctl enable "$UNIT_NAME" >/dev/null
fi
if [ "$BACKUP_TIMER" = 1 ]; then
  log "Agendando backup externo diário"
  run mkdir -p "$BACKUPDIR"; [ "$DRY" = 0 ] && chown "$SVC_USER" "$BACKUPDIR" && chmod 700 "$BACKUPDIR"
  if [ "$DRY" = 0 ]; then render "$HERE/deploy/qxmind-backup.service.in" "/etc/systemd/system/$UNIT_NAME-backup.service"; render "$HERE/deploy/qxmind-backup.timer.in" "/etc/systemd/system/$UNIT_NAME-backup.timer"; fi
  run systemctl daemon-reload; run systemctl enable --now "$UNIT_NAME-backup.timer" >/dev/null
fi
if [ "$NGINX" = 1 ]; then
  if ! command -v nginx >/dev/null 2>&1; then
    log "Instalando o nginx"
    if command -v apt-get >/dev/null 2>&1; then run apt-get update -qq; run apt-get install -y nginx; elif command -v dnf >/dev/null 2>&1; then run dnf install -y nginx; else die "instale o nginx e rode de novo"; fi
  fi
  conf="/etc/nginx/conf.d/$UNIT_NAME.conf"
  log "Configurando o proxy nginx ($conf)"
  if [ "$DRY" = 0 ]; then [ -f "$conf" ] && cp -p "$conf" "$conf.anterior"; render "$HERE/deploy/nginx.conf.in" "$conf"; [ -e /proc/net/if_inet6 ] || sed -i '/listen \[::\]/d' "$conf"   # servidor sem IPv6
    nginx -t || { if [ -f "$conf.anterior" ]; then mv "$conf.anterior" "$conf"; else rm -f "$conf"; fi; die "o nginx recusou a configuração (veja acima); nada foi alterado nos outros sites"; }; rm -f "$conf.anterior"; systemctl enable --now nginx >/dev/null 2>&1 || true; systemctl reload nginx; fi
  if [ "$TLS" = 1 ]; then
    command -v certbot >/dev/null 2>&1 || { command -v apt-get >/dev/null 2>&1 && run apt-get install -y certbot python3-certbot-nginx; }
    log "Obtendo o certificado HTTPS para $DOMAIN"
    run certbot --nginx -d "$DOMAIN" -m "$EMAIL" --agree-tos --non-interactive --redirect || warn "certbot falhou: confira se o DNS de $DOMAIN aponta para este servidor e rode de novo"
  fi
fi
if [ "$FIREWALL" = 1 ] && command -v ufw >/dev/null 2>&1; then
  if [ "$NGINX" = 1 ]; then run ufw allow 'Nginx Full' >/dev/null || run ufw allow 80,443/tcp >/dev/null; else run ufw allow "$PORT"/tcp >/dev/null; fi
  run ufw allow OpenSSH >/dev/null || true
fi

# ----------------------------------------------------------------------------- iniciar e certificar
if [ "$START" = 0 ] || [ "$DRY" = 1 ]; then
  log "Instalado (sem iniciar). Para iniciar: $( [ "$SYSTEMD" = 1 ] && echo "systemctl start $UNIT_NAME" || echo "$PYPATH $PREFIX/vsi_server.py --host $HOST --port $PORT --data $DATA")"; exit 0
fi
log "Iniciando o servidor"
if [ "$SYSTEMD" = 1 ]; then systemctl restart "$UNIT_NAME"
else
  UARG=""; [ -f "$DATA/install.json" ] && UARG="--unattended $DATA/install.json"
  # exec + redirecionamento do grupo inteiro: o servidor não herda a saída do instalador (senão quem chamou o script ficaria esperando)
  ( cd "$PREFIX" && exec nohup "$PYPATH" "$PREFIX/vsi_server.py" --host "$HOST" --port "$PORT" --data "$DATA" $UARG >> "$DATA/server.log" 2>&1 < /dev/null ) &
  echo $! > "$DATA/server.pid"
fi
wait_health 40 || { warn "o servidor não respondeu a tempo. Últimas linhas do registro:"; if [ "$SYSTEMD" = 1 ]; then journalctl -u "$UNIT_NAME" -n 15 --no-pager 2>/dev/null || true; else tail -n 15 "$DATA/server.log" 2>/dev/null || true; fi; die "falha ao iniciar"; }
log "Servidor no ar"
URL="http://127.0.0.1:$PORT"; [ -n "$DOMAIN" ] && { [ "$TLS" = 1 ] && URL="https://$DOMAIN" || URL="http://$DOMAIN"; }

if [ -f "$DATA/install.json" ] || installed_flag; then
  log "Instalação automática em andamento…"
  for i in $(seq 1 240); do [ -f "$DATA/INSTALL_REPORT.json" ] && break; sleep 1; done
  [ -f "$DATA/INSTALL_REPORT.json" ] || warn "o certificado ainda não foi gerado: consulte $DATA/server.log ou 'journalctl -u $UNIT_NAME'"
fi
if installed_flag; then
  log "Certificado de prontidão do servidor"
  as_user "$PYPATH" "$PREFIX/vsi_server.py" --doctor --data "$DATA" && CERT=1 || CERT=0
  echo; echo "Acesse: $URL"; [ "$CERT" = 1 ] || warn "Há falhas no certificado: corrija os itens marcados (✗) e rode:  $0 --status"
else
  CODE="$(cat "$DATA/INSTALL_CODE.txt" 2>/dev/null || echo '(veja o registro do servidor)')"
  cat <<R

  ============================================================
   QXMind pronto para o PRIMEIRO ACESSO
     1. Abra:  $URL
     2. Código de instalação:  $CODE
     3. O instalador analisa o servidor, instala o que faltar, cria o administrador
        e termina mostrando o CERTIFICADO de prontidão (também em Sistema, no painel).
  ============================================================
R
fi
[ "$SYSTEMD" = 0 ] && echo "Para parar: kill \$(cat $DATA/server.pid)   ·   registro: $DATA/server.log"
echo "Estado a qualquer momento: $0 --status --prefix $PREFIX --data $DATA --port $PORT$( [ "$SYSTEMD" = 0 ] && echo ' --no-systemd')"
echo "Backups: automáticos diários em $DATA/backups (banco + chave dos selos). Restaurar: README → Backup."
