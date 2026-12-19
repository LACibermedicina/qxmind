#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VSI VIDEO — salas de videochamada: Agora.io (principal) com Jitsi como reserva
===============================================================================
* build_token(): token de acesso "AccessToken2" (007) da Agora gerado NO SERVIDOR com App ID + App Certificate
  (o certificado nunca vai ao navegador). Papel "publisher" (transmite) ou "subscriber" (só assiste).
* parse_token(): decodifica e confere a assinatura (usado nos testes e no diagnóstico).
* join_info(): devolve ao navegador o que ele precisa: Agora (appId, canal, uid, token) ou, se a Agora não estiver
  configurada, Jitsi (domínio + sala). O nome do canal é imprevisível (HMAC do segredo do sistema).
Observação: a aceitação do token pelos servidores da Agora só se confirma entrando numa sala (botão "Sala de teste").
"""
import base64, hashlib, hmac, os, random, struct, time, zlib

VERSION = "007"
K_RTC = 1
PRIV_JOIN, PRIV_AUDIO, PRIV_VIDEO, PRIV_DATA = 1, 2, 3, 4


def _u16(x): return struct.pack("<H", int(x))
def _u32(x): return struct.pack("<I", int(x))
def _s(b): return _u16(len(b)) + b


def build_token(app_id, app_cert, channel, uid, role="subscriber", ttl=3600, now=None, salt=None):
    """Retorna o token (str). uid: inteiro (0 = qualquer). ttl em segundos (token e privilégios)."""
    if len(app_id) != 32 or len(app_cert) != 32:
        raise ValueError("App ID e App Certificate da Agora têm 32 caracteres")
    issue = int(now or time.time())
    salt = salt or random.SystemRandom().randint(1, 99999999)
    privs = [(PRIV_JOIN, ttl)] + ([(PRIV_AUDIO, ttl), (PRIV_VIDEO, ttl), (PRIV_DATA, ttl)] if role == "publisher" else [])
    service = _u16(K_RTC) + _u16(len(privs)) + b"".join(_u16(k) + _u32(v) for k, v in sorted(privs)) + _s(channel.encode()) + _s(b"" if not uid else str(int(uid)).encode())
    info = _s(app_id.encode()) + _u32(issue) + _u32(ttl) + _u32(salt) + _u16(1) + service
    sign = hmac.new(_u32(issue), app_cert.encode(), hashlib.sha256).digest()
    sign = hmac.new(_u32(salt), sign, hashlib.sha256).digest()
    sig = hmac.new(sign, info, hashlib.sha256).digest()
    return VERSION + base64.b64encode(zlib.compress(_s(sig) + info)).decode()


def parse_token(token, app_cert):
    """Decodifica e confere a assinatura. Retorna dict (appId, channel, uid, privileges, issued, expire) ou levanta ValueError."""
    if not token.startswith(VERSION):
        raise ValueError("versão desconhecida")
    raw = zlib.decompress(base64.b64decode(token[3:]))
    p = 0
    def rd(n):
        nonlocal p
        b = raw[p:p + n]; p += n; return b
    sl = struct.unpack("<H", rd(2))[0]; sig = rd(sl); start = p
    al = struct.unpack("<H", rd(2))[0]; app = rd(al).decode()
    issue, expire, salt = struct.unpack("<III", rd(12)); nsvc = struct.unpack("<H", rd(2))[0]
    stype = struct.unpack("<H", rd(2))[0]; npriv = struct.unpack("<H", rd(2))[0]
    privs = {}
    for _ in range(npriv):
        k, v = struct.unpack("<HI", rd(6)); privs[k] = v
    cl = struct.unpack("<H", rd(2))[0]; ch = rd(cl).decode(); ul = struct.unpack("<H", rd(2))[0]; uid = rd(ul).decode()
    key = hmac.new(_u32(issue), app_cert.encode(), hashlib.sha256).digest()
    key = hmac.new(_u32(salt), key, hashlib.sha256).digest()
    if not hmac.compare_digest(hmac.new(key, raw[start:], hashlib.sha256).digest(), sig):
        raise ValueError("assinatura inválida")
    return {"appId": app, "service": stype, "channel": ch, "uid": uid, "privileges": privs, "issued": issue, "expire": expire, "services": nsvc}


def channel_name(secret, event_id):
    secret = secret() if callable(secret) else secret
    h = hmac.new(str(secret).encode(), ("room:%d" % event_id).encode(), hashlib.sha256).hexdigest()[:14]
    return "m3d-%d-%s" % (event_id, h)


class Video:
    def __init__(self, store, secret):
        self.store, self.secret = store, secret

    def agora_ready(self):
        return bool(self.store.get("AGORA_APP_ID") and self.store.get("AGORA_APP_CERTIFICATE"))

    def providers(self):
        return (["agora"] if self.agora_ready() else []) + ["jitsi"]

    def join_info(self, event_id, user_id, display_name, publisher, ttl=3 * 3600, force=None):
        ch = channel_name(self.secret, event_id)
        prov = force or self.providers()[0]
        if prov == "agora" and self.agora_ready():
            app, cert = self.store.get("AGORA_APP_ID"), self.store.get("AGORA_APP_CERTIFICATE")
            uid = int(user_id) + 1000   # evita uid 0
            return {"provider": "agora", "appId": app, "channel": ch, "uid": uid, "role": "publisher" if publisher else "subscriber", "ttl": ttl,
                    "token": build_token(app, cert, ch, uid, "publisher" if publisher else "subscriber", ttl), "sdk": "https://download.agora.io/sdk/release/AgoraRTC_N-4.22.0.js", "fallback": "jitsi"}
        dom = self.store.get("JITSI_DOMAIN") or "meet.jit.si"
        return {"provider": "jitsi", "domain": dom, "room": ch, "displayName": display_name, "role": "moderator" if publisher else "participant", "sdk": "https://%s/external_api.js" % dom}

    def test(self):
        """Verificação local (sem rede): gera e confere um token; informa o que falta."""
        rows = []
        if self.agora_ready():
            try:
                t = build_token(self.store.get("AGORA_APP_ID"), self.store.get("AGORA_APP_CERTIFICATE"), "m3d-teste", 1001, "publisher", 600)
                info = parse_token(t, self.store.get("AGORA_APP_CERTIFICATE"))
                rows.append({"provider": "agora", "configured": True, "ok": info["channel"] == "m3d-teste" and info["privileges"].get(PRIV_VIDEO) == 600, "detail": "token gerado e assinatura conferida localmente; a aceitação final é confirmada ao entrar na sala de teste"})
            except ValueError as e:
                rows.append({"provider": "agora", "configured": True, "ok": False, "detail": "credenciais inválidas: %s" % e})
        else:
            rows.append({"provider": "agora", "configured": False, "ok": None, "detail": "informe AGORA_APP_ID e AGORA_APP_CERTIFICATE"})
        rows.append({"provider": "jitsi", "configured": True, "ok": True, "detail": "reserva: %s (sem credenciais; salas públicas — para moderação rigorosa use um Jitsi próprio)" % (self.store.get("JITSI_DOMAIN") or "meet.jit.si")})
        return rows
