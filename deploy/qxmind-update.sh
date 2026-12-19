#!/usr/bin/env bash
# QXMind — verifica e aplica atualizações do repositório oficial. Uso (root): qxmind-update check | apply | request
set -uo pipefail
umask 022
CONF="${QXMIND_UPDATE_CONF:-/etc/qxmind/update.conf}"
# shellcheck disable=SC1090
. "$CONF"     # REPO BRANCH PREFIX DATA SVC_USER PORT UNIT SRC
export GIT_TERMINAL_PROMPT=0 PYTHONDONTWRITEBYTECODE=1
RESTART="${RESTART_CMD:-systemctl restart $UNIT}"
LOCK="${LOCK_FILE:-/run/lock/qxmind-update.lock}"; exec 9>"$LOCK"; flock -n 9 || exit 0
as_user() { if [ "$(id -u)" = 0 ] && [ "$SVC_USER" != root ]; then runuser -u "$SVC_USER" -- "$@"; else "$@"; fi; }
CUR="$(cat "$PREFIX/.commit" 2>/dev/null || echo desconhecido)"; NEW=""; NEWV=""; LOGS=""
# gravado como o usuário do serviço: root nunca escreve dentro da pasta de dados
status() { as_user python3 - "$DATA/update" "$1" "$2" "$CUR" "$NEW" "$NEWV" "$LOGS" "$BRANCH" <<'P'
import json,os,sys,time
d,state,msg,cur,new,newv,logs,branch=sys.argv[1:9]
p=os.path.join(d,"status.json"); t=p+".tmp"
json.dump({"state":state,"message":msg,"installed":cur[:12],"available":new[:12],"available_version":newv,"has_update":bool(new and new!=cur),"changes":[l for l in logs.split("\n") if l][:15],"branch":branch,"ts":time.time()},open(t,"w",encoding="utf-8"),ensure_ascii=False)
os.replace(t,p)
P
}
fail() { echo "ERRO: $1" >&2; status "${2:-error}" "$1"; exit 1; }
health() { local i; for i in $(seq 1 "${HEALTH_TRIES:-60}"); do python3 - "$PORT" "${1:-}" <<'P' && return 0
import sys,json,urllib.request
g=lambda p: json.load(urllib.request.urlopen("http://127.0.0.1:%s%s"%(sys.argv[1],p),timeout=3))
try: sys.exit(0 if g("/api/health").get("ok") and (not sys.argv[2] or g("/api/install/status").get("version")==sys.argv[2]) else 1)   # a versão que responde tem de ser a nova
except Exception: sys.exit(1)
P
sleep 1; done; return 1; }
fetch() {
  if [ ! -d "$SRC/.git" ]; then git clone -q --single-branch --branch "$BRANCH" "$REPO" "$SRC" || fail "não consegui baixar $REPO"
  else git -C "$SRC" remote set-url origin "$REPO" && git -C "$SRC" fetch -q --prune origin "+refs/heads/$BRANCH:refs/remotes/origin/$BRANCH" || fail "não consegui consultar $REPO"; fi
  NEW="$(git -C "$SRC" rev-parse "origin/$BRANCH")" || fail "branch $BRANCH não encontrada"
  NEWV="$(git -C "$SRC" show "$NEW:vsi_server.py" 2>/dev/null | sed -n 's/^VERSION = "\(.*\)"/\1/p' | head -1)"
  if git -C "$SRC" cat-file -e "$CUR" 2>/dev/null; then LOGS="$(git -C "$SRC" log --no-merges -n 15 --format='%h %s' "$CUR..$NEW")"; else LOGS="$(git -C "$SRC" log --no-merges -n 5 --format='%h %s' "$NEW")"; fi
}
check() { fetch; if [ "$NEW" = "$CUR" ]; then status ok "O sistema está atualizado."; else status available "Há uma nova versão disponível."; fi; }
apply() {
  fetch; [ "$NEW" = "$CUR" ] && { status ok "O sistema já está atualizado."; return 0; }
  status running "Conferindo a integridade da nova versão…"
  git -C "$SRC" checkout -q --force --detach "$NEW" && git -C "$SRC" clean -fdxq || fail "não consegui preparar a nova versão"
  (cd "$SRC" && sha256sum -c --quiet --strict SHA256SUMS) >/dev/null 2>&1 || fail "a nova versão não passou na conferência de integridade; nada foi alterado"
  python3 - "$SRC" <<'P' || fail "a nova versão tem erro de sintaxe; nada foi alterado"
import ast,glob,sys
for f in glob.glob(sys.argv[1]+"/vsi_*.py"): ast.parse(open(f,encoding="utf-8").read(),f)
P
  status running "Fazendo backup do banco…"
  as_user python3 "$PREFIX/vsi_server.py" --backup --data "$DATA" >/dev/null || fail "o backup falhou; nada foi alterado"
  rm -rf "$PREFIX.new"; mkdir -p "$PREFIX.new"; tar -C "$SRC" --exclude=./.git -cf - . | tar -C "$PREFIX.new" -xf - || fail "não consegui copiar a nova versão"
  echo "$NEW" > "$PREFIX.new/.commit"
  status running "Instalando e reiniciando…"
  rm -rf "$PREFIX.prev"; mv "$PREFIX" "$PREFIX.prev" && mv "$PREFIX.new" "$PREFIX"; $RESTART
  if health "$NEWV"; then CUR="$NEW"; LOGS=""; status ok "Atualizado com sucesso para a versão $NEWV."
  else rm -rf "$PREFIX.failed"; mv "$PREFIX" "$PREFIX.failed"; mv "$PREFIX.prev" "$PREFIX"; $RESTART; health; fail "a nova versão não respondeu; a versão anterior foi restaurada" rolledback; fi
}
case "${1:-}" in
  check) check;; apply) apply;;
  request) R="$(as_user head -c 16 "$DATA/update/request" 2>/dev/null | tr -dc a-z)"; as_user rm -f "$DATA/update/request"
    case "$R" in check) check;; apply) apply;; *) exit 0;; esac;;
  *) echo "uso: $0 check|apply|request"; exit 2;;
esac
