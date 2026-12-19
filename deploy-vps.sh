#!/usr/bin/env bash
# =============================================================================
#  QXMind — implantação completa num VPS Ubuntu/Debian que pode já ter outros sites
#  git clone https://github.com/LACibermedicina/qxmind && cd qxmind
#  sudo ./deploy-vps.sh --email voce@exemplo.com [--domain qxmind.m3d.pro] [--env-file chaves.env]
#  Pode ser rodado de novo quantas vezes quiser (ex.: depois de acertar o DNS, para ativar o HTTPS).
#  Só cria arquivos próprios do QXMind; nunca altera a configuração dos outros sites.
# =============================================================================
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOMAIN="qxmind.m3d.pro" EMAIL="" ENVFILE="" PORT="" CHECK=0 BRANCH="main" REPO="https://github.com/LACibermedicina/qxmind"
PREFIX="/opt/qxmind" DATA="/var/lib/qxmind" USERN="qxmind" UNIT="qxmind" ACC="/root/qxmind-acesso.txt"
log() { printf '\033[1;32m==>\033[0m %s\n' "$*"; }; warn() { printf '\033[1;33m!!\033[0m  %s\n' "$*" >&2; }; die() { printf '\033[1;31mERRO:\033[0m %s\n' "$*" >&2; exit 1; }
while [ $# -gt 0 ]; do case "$1" in
  --domain) DOMAIN="$2"; shift 2;; --email) EMAIL="$2"; shift 2;; --env-file) ENVFILE="$(realpath "$2")"; shift 2;; --port) PORT="$2"; shift 2;; --branch) BRANCH="$2"; shift 2;; --repo) REPO="$2"; shift 2;;
  --check) CHECK=1; shift;; -h|--help) sed -n 2,9p "$0"; echo "  --check  só mostra o diagnóstico, sem alterar nada"; exit 0;; *) die "opção desconhecida: $1";; esac; done
[[ "$DOMAIN" =~ ^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$ ]] || die "domínio inválido"
[[ -z "$EMAIL" || "$EMAIL" =~ ^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+$ ]] || die "e-mail inválido"
[[ "$BRANCH" =~ ^[A-Za-z0-9._/-]+$ && "$REPO" =~ ^[A-Za-z0-9:/@._-]+$ ]] || die "repositório inválido"

# ---------------------------------------------------------------- diagnóstico
MYIPS="$(ip -4 -o addr show scope global 2>/dev/null | awk '{print $4}' | cut -d/ -f1 | tr '\n' ' ')"
DNSIP="$(getent ahostsv4 "$DOMAIN" 2>/dev/null | awk '{print $1}' | sort -u | tr '\n' ' ' || true)"
DNSOK=0; for i in $DNSIP; do case " $MYIPS " in *" $i "*) DNSOK=1;; esac; done
WEB="$(ss -ltnpH 2>/dev/null | awk '$4 ~ /:(80|443)$/' | grep -oE '"[^"]+"' | tr -d '"' | sort -u | head -1 || true)"
case "$WEB" in nginx) PROXY=nginx;; apache2|httpd) PROXY=apache;; caddy) PROXY=caddy;; "") PROXY=nginx;; *) PROXY=none;; esac
INST=0; [ -f "$DATA/install.lock" ] && INST=1
if [ -z "$PORT" ]; then
  PORT="$(sed -n 's/.*--port \([0-9]*\).*/\1/p' "/etc/systemd/system/$UNIT.service" 2>/dev/null | head -1 || true)"
  if [ -z "$PORT" ]; then for p in $(seq 8090 8190); do ss -ltnH 2>/dev/null | awk '{print $4}' | grep -qE ":$p\$" || { PORT=$p; break; }; done; fi
fi
echo "  Servidor:        $(hostname) · $(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-?}") · IP ${MYIPS:-?}"
echo "  Domínio:         $DOMAIN → ${DNSIP:-sem registro DNS} $([ $DNSOK = 1 ] && echo '(correto)' || echo '(AINDA NÃO aponta para este servidor)')"
echo "  Portas 80/443:   ${WEB:-livres} → proxy: $PROXY"
echo "  Porta interna:   127.0.0.1:$PORT"
echo "  QXMind:          $([ $INST = 1 ] && echo 'já instalado (será atualizado)' || echo 'instalação nova')"
echo "  Memória / disco: $(free -m 2>/dev/null | awk '/Mem:/{print $2" MB"}') / $(df -h /var 2>/dev/null | awk 'NR==2{print $4" livres"}')"
[ "$PROXY" = nginx ] && grep -RlsE "server_name[^;]*\b${DOMAIN//./\\.}\b" /etc/nginx/ 2>/dev/null | grep -v "/$UNIT.conf$" > /tmp/qx.$$ || true
if [ -s /tmp/qx.$$ ]; then F="$(tr '\n' ' ' < /tmp/qx.$$)"; rm -f /tmp/qx.$$; die "outro arquivo do nginx já atende $DOMAIN: $F — remova ou desative esse bloco e rode de novo"; fi; rm -f /tmp/qx.$$
[ "$CHECK" = 1 ] && exit 0
[ "$(id -u)" = 0 ] || die "rode com sudo"
command -v apt-get >/dev/null || die "este script é para Ubuntu/Debian; em outros sistemas use install.sh"
TLS=0; if [ "$DNSOK" = 1 ] && [ "$PROXY" != caddy ]; then [ -n "$EMAIL" ] || die "informe --email para emitir o certificado HTTPS (Let's Encrypt)"; TLS=1; fi
if [ "$DNSOK" = 0 ]; then warn "crie no DNS de m3d.pro:  tipo A · nome ${DOMAIN%%.*} · valor ${MYIPS%% *}   e rode este comando de novo para ativar o HTTPS"; fi

# ---------------------------------------------------------------- dependências do sistema
export DEBIAN_FRONTEND=noninteractive
PK="git python3 python3-venv python3-pip ffmpeg ca-certificates"; [ "$PROXY" = nginx ] && PK="$PK nginx"
[ "$TLS" = 1 ] && PK="$PK certbot python3-certbot-$PROXY"
log "Instalando pacotes do sistema"; apt-get update -qq; apt-get install -y -qq $PK >/dev/null

# ---------------------------------------------------------------- aplicação
ARGS=(--prefix "$PREFIX" --data "$DATA" --user "$USERN" --port "$PORT" --domain "$DOMAIN" --backup-timer --yes)
[ "$PROXY" = nginx ] && ARGS+=(--nginx); [ "$PROXY" = nginx ] && [ "$TLS" = 1 ] && ARGS+=(--tls --email "$EMAIL")
[ -n "$ENVFILE" ] && ARGS+=(--env-file "$ENVFILE")
if command -v ufw >/dev/null && ufw status 2>/dev/null | grep -q "Status: active"; then ufw allow 80,443/tcp >/dev/null && log "ufw: portas 80 e 443 liberadas"; fi
SCHEME=http; { [ "$TLS" = 1 ] || { [ "$PROXY" = caddy ] && [ "$DNSOK" = 1 ]; }; } && SCHEME=https
if [ "$INST" = 0 ]; then
  umask 077; SPEC="$(mktemp)"; PW="$(python3 -c 'import secrets;print(secrets.token_urlsafe(15))')"; AE="${EMAIL:-admin@$DOMAIN}"
  python3 - "$SPEC" "$AE" "$PW" "$SCHEME://$DOMAIN" "$SCHEME" <<'P'
import json,sys
json.dump({"admin_name":"Administrador","admin_email":sys.argv[2],"admin_password":sys.argv[3],"site_name":"QXMind","base_url":sys.argv[4],"secure_cookies":sys.argv[5]=="https","auto_deps":True},open(sys.argv[1],"w"))
P
  printf 'QXMind\nEndereço: %s\nE-mail:   %s\nSenha:    %s\nTroque a senha no primeiro acesso e apague este arquivo.\n' "$SCHEME://$DOMAIN" "$AE" "$PW" > "$ACC"; chmod 600 "$ACC"; umask 022
  ARGS+=(--unattended-file "$SPEC")
fi
bash "$HERE/install.sh" "${ARGS[@]}"

# ---------------------------------------------------------------- proxy quando já existe Apache ou Caddy
if [ "$PROXY" = apache ]; then
  log "Configurando o Apache para $DOMAIN"; a2enmod -q proxy proxy_http headers >/dev/null
  cat > "/etc/apache2/sites-available/$UNIT.conf" <<A
<VirtualHost *:80>
  ServerName $DOMAIN
  ProxyPreserveHost On
  ProxyPass / http://127.0.0.1:$PORT/ timeout=3600
  ProxyPassReverse / http://127.0.0.1:$PORT/
  RequestHeader set X-Forwarded-Proto expr=%{REQUEST_SCHEME}
</VirtualHost>
A
  a2ensite -q "$UNIT" >/dev/null; apache2ctl configtest || { a2dissite -q "$UNIT" >/dev/null; die "o Apache recusou a configuração; nada mudou nos outros sites"; }; systemctl reload apache2
  [ "$TLS" = 1 ] && { certbot --apache -d "$DOMAIN" -m "$EMAIL" --agree-tos --non-interactive --redirect || warn "certbot falhou"; }
elif [ "$PROXY" = caddy ]; then
  if grep -qsE "^\s*import\s+(/etc/caddy/)?(Caddyfile\.d|conf\.d)/" /etc/caddy/Caddyfile; then D="$(grep -oE '(Caddyfile\.d|conf\.d)/' /etc/caddy/Caddyfile | head -1)"; mkdir -p "/etc/caddy/$D"
    bash "$HERE/install.sh" --render-only "/tmp/qxr" --domain "$DOMAIN" --port "$PORT" >/dev/null; cp /tmp/qxr/Caddyfile "/etc/caddy/${D}$UNIT.caddy"; rm -rf /tmp/qxr; systemctl reload caddy
  else warn "acrescente ao /etc/caddy/Caddyfile:   $DOMAIN { reverse_proxy 127.0.0.1:$PORT }   e rode: systemctl reload caddy"; fi
elif [ "$PROXY" = none ]; then warn "as portas 80/443 são de '$WEB' (contêiner ou outro proxy). Aponte $DOMAIN para http://127.0.0.1:$PORT nesse proxy."; fi

# endereço público e cookies seguros (também quando o HTTPS chega numa segunda execução)
HTTPS_ON=0; { [ -f "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" ] || { [ "$PROXY" = caddy ] && [ "$DNSOK" = 1 ]; }; } && HTTPS_ON=1
runuser -u "$USERN" -- python3 - "$DATA/config.json" "$DOMAIN" "$HTTPS_ON" <<'P'
import json,os,sys
p,d,s=sys.argv[1:4]
if os.path.exists(p):
    c=json.load(open(p)); c["base_url"]=("https://" if s=="1" else "http://")+d; c["secure_cookies"]=s=="1"
    json.dump(c,open(p+".tmp","w"),ensure_ascii=False,indent=1); os.replace(p+".tmp",p)
P
[ "$HTTPS_ON" = 1 ] && SCHEME=https || SCHEME=http
[ -f "$ACC" ] && sed -i "s|^Endereço: .*|Endereço: $SCHEME://$DOMAIN|" "$ACC"

# ---------------------------------------------------------------- atualização pelo painel
log "Ativando a atualização pelo painel (repositório $REPO)"
mkdir -p /etc/qxmind; printf 'REPO=%q\nBRANCH=%q\nPREFIX=%q\nDATA=%q\nSVC_USER=%q\nPORT=%q\nUNIT=%q\nSRC=/opt/qxmind-src\n' "$REPO" "$BRANCH" "$PREFIX" "$DATA" "$USERN" "$PORT" "$UNIT" > /etc/qxmind/update.conf
install -m 755 "$HERE/deploy/qxmind-update.sh" /usr/local/sbin/qxmind-update
for u in qxmind-update.path qxmind-update.service qxmind-update-check.service qxmind-update-check.timer; do sed "s|@@DATA@@|$DATA|g" "$HERE/deploy/$u.in" > "/etc/systemd/system/$u"; done
runuser -u "$USERN" -- mkdir -p "$DATA/update"; runuser -u "$USERN" -- touch "$DATA/update/enabled"
git -c safe.directory="$HERE" -C "$HERE" rev-parse HEAD > "$PREFIX/.commit" 2>/dev/null || rm -f "$PREFIX/.commit"
systemctl daemon-reload; systemctl enable --now qxmind-update.path qxmind-update-check.timer >/dev/null 2>&1; systemctl restart "$UNIT"
/usr/local/sbin/qxmind-update check || warn "não consegui consultar o repositório agora"

# ---------------------------------------------------------------- conferência final
for i in $(seq 1 40); do curl -fs "http://127.0.0.1:$PORT/api/health" >/dev/null && break; sleep 1; done
curl -fs "http://127.0.0.1:$PORT/api/health" >/dev/null && log "aplicação no ar em 127.0.0.1:$PORT" || die "a aplicação não respondeu: journalctl -u $UNIT -n 50"
[ "$PROXY" = none ] || { curl -fsk --max-time 10 --resolve "$DOMAIN:80:127.0.0.1" --resolve "$DOMAIN:443:127.0.0.1" "$SCHEME://$DOMAIN/api/health" >/dev/null && log "proxy reverso de $DOMAIN respondendo ($SCHEME)" || warn "o proxy não respondeu por $DOMAIN: confira o registro do $PROXY"; }
echo; echo "  QXMind:  $SCHEME://$DOMAIN"; [ -f "$ACC" ] && echo "  Acesso:  sudo cat $ACC"; [ "$DNSOK" = 1 ] || echo "  Falta:   apontar o DNS e rodar este comando de novo (HTTPS)"
