#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VSI OAUTH — entrar com Google e com Apple (OpenID Connect, fluxo "authorization code")
=====================================================================================
* Credenciais no cofre (Painel → Integrações → Login social): GOOGLE_CLIENT_ID/SECRET e
  APPLE_SERVICES_ID, APPLE_TEAM_ID, APPLE_KEY_ID, APPLE_PRIVATE_KEY (arquivo .p8).
* O id_token é recebido diretamente do provedor pelo servidor (HTTPS), por isso a assinatura dele não
  precisa ser conferida (OpenID Connect Core §3.1.3.7); conferimos emissor, público, validade e nonce.
* O "client_secret" da Apple é um JWT ES256 assinado com a chave .p8: usa a biblioteca cryptography
  quando existe e, sem ela, uma implementação própria de ECDSA P-256 (somente assinatura).
"""
import base64, hashlib, json, re, secrets, threading, time, urllib.parse, urllib.request

PROVIDERS = {
    "google": {"name": "Google", "auth": "https://accounts.google.com/o/oauth2/v2/auth", "token": "https://oauth2.googleapis.com/token",
               "iss": ("https://accounts.google.com", "accounts.google.com"), "scope": "openid email profile"},
    "apple": {"name": "Apple", "auth": "https://appleid.apple.com/auth/authorize", "token": "https://appleid.apple.com/auth/token",
              "iss": ("https://appleid.apple.com",), "scope": "name email"},
}
_STATE, _LOCK = {}, threading.Lock()
STATE_TTL = 600


class OAuthError(Exception):
    pass


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def b64u_dec(s):
    s = str(s)
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def configured(store, p):
    g = store.get
    if p == "google":
        return bool(g("GOOGLE_CLIENT_ID") and g("GOOGLE_CLIENT_SECRET"))
    if p == "apple":
        return bool(g("APPLE_SERVICES_ID") and g("APPLE_TEAM_ID") and g("APPLE_KEY_ID") and g("APPLE_PRIVATE_KEY"))
    return False


def client_id(store, p):
    return store.get("GOOGLE_CLIENT_ID") if p == "google" else store.get("APPLE_SERVICES_ID")


# ---------------------------------------------------------------- estado (anti-CSRF + nonce), em memória
def new_state(p, nxt):
    st, nonce, bind = secrets.token_urlsafe(24), secrets.token_urlsafe(16), secrets.token_urlsafe(24)
    now = time.time()
    with _LOCK:
        for k in [k for k, v in _STATE.items() if v["exp"] < now]:
            _STATE.pop(k, None)
        if len(_STATE) > 5000:
            raise OAuthError("Muitas entradas em andamento. Tente em instantes.")
        _STATE[st] = {"p": p, "nonce": nonce, "next": nxt, "bind": hashlib.sha256(bind.encode()).hexdigest(), "exp": now + STATE_TTL}
    return st, nonce, bind


def take_state(st, p, bind):
    with _LOCK:
        v = _STATE.pop(str(st or ""), None)
    if not v or v["exp"] < time.time() or v["p"] != p:
        raise OAuthError("A entrada expirou ou já foi usada. Tente de novo.")
    if not bind or hashlib.sha256(bind.encode()).hexdigest() != v["bind"]:
        raise OAuthError("A entrada começou em outro navegador. Tente de novo neste aparelho.")
    return v


def auth_url(store, p, redirect_uri, st, nonce):
    P = PROVIDERS[p]
    q = {"client_id": client_id(store, p), "redirect_uri": redirect_uri, "response_type": "code", "scope": P["scope"], "state": st, "nonce": nonce}
    if p == "google":
        q["prompt"] = "select_account"
    else:
        q["response_mode"] = "form_post"   # obrigatório pela Apple quando se pede nome/e-mail
    return P["auth"] + "?" + urllib.parse.urlencode(q)


# ---------------------------------------------------------------- ES256 (client_secret da Apple)
_P = 2 ** 256 - 2 ** 224 + 2 ** 192 + 2 ** 96 - 1
_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
_G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296, 0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)


def _add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    if a[0] == b[0] and (a[1] + b[1]) % _P == 0:
        return None
    if a == b:
        l = (3 * a[0] * a[0] - 3) * pow(2 * a[1], -1, _P) % _P
    else:
        l = (b[1] - a[1]) * pow(b[0] - a[0], -1, _P) % _P
    x = (l * l - a[0] - b[0]) % _P
    return x, (l * (a[0] - x) - a[1]) % _P


def _mul(k, pt):
    r = None
    while k:
        if k & 1:
            r = _add(r, pt)
        pt, k = _add(pt, pt), k >> 1
    return r


def _pem_der(pem):
    s = str(pem).replace("\\n", "\n")
    m = re.search(r"-----BEGIN [A-Z ]*PRIVATE KEY-----(.*?)-----END [A-Z ]*PRIVATE KEY-----", s, re.S)
    body = m.group(1) if m else s
    return base64.b64decode(re.sub(r"[^A-Za-z0-9+/=]", "", body))


def es256_sign(pem, msg):
    der = _pem_der(pem)
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
        key = serialization.load_der_private_key(der, None)
        r, s = decode_dss_signature(key.sign(msg, ec.ECDSA(hashes.SHA256())))
        return r.to_bytes(32, "big") + s.to_bytes(32, "big")
    except ImportError:
        pass
    i = der.find(b"\x02\x01\x01\x04\x20")   # ECPrivateKey: versão 1 + OCTET STRING de 32 bytes
    if i < 0:
        raise OAuthError("Chave da Apple (.p8) inválida")
    d = int.from_bytes(der[i + 5:i + 37], "big")
    z = int.from_bytes(hashlib.sha256(msg).digest(), "big")
    while True:
        k = secrets.randbelow(_N - 1) + 1
        r = _mul(k, _G)[0] % _N
        s = pow(k, -1, _N) * (z + r * d) % _N
        if r and s:
            return r.to_bytes(32, "big") + s.to_bytes(32, "big")


def apple_client_secret(store, now=None):
    now = int(now or time.time())
    h = {"alg": "ES256", "kid": store.get("APPLE_KEY_ID"), "typ": "JWT"}
    c = {"iss": store.get("APPLE_TEAM_ID"), "iat": now, "exp": now + 300, "aud": "https://appleid.apple.com", "sub": store.get("APPLE_SERVICES_ID")}
    si = (b64u(json.dumps(h, separators=(",", ":")).encode()) + "." + b64u(json.dumps(c, separators=(",", ":")).encode())).encode()
    return si.decode() + "." + b64u(es256_sign(store.get("APPLE_PRIVATE_KEY"), si))


# ---------------------------------------------------------------- troca do código e leitura do id_token
def _post(url, data, timeout=15):
    req = urllib.request.Request(url, urllib.parse.urlencode(data).encode(), {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json", "User-Agent": "QXMind"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            j = json.loads(e.read().decode())
        except ValueError:
            j = {}
        raise OAuthError("O provedor recusou a entrada (%s)" % (j.get("error") or e.code))
    except (OSError, ValueError) as e:
        raise OAuthError("Não foi possível falar com o provedor: %s" % e.__class__.__name__)


def read_claims(p, id_token, aud, nonce, now=None):
    try:
        claims = json.loads(b64u_dec(str(id_token).split(".")[1]))
    except (IndexError, ValueError):
        raise OAuthError("Resposta inválida do provedor")
    now = now or time.time()
    a = claims.get("aud")
    if claims.get("iss") not in PROVIDERS[p]["iss"] or (aud not in a if isinstance(a, list) else a != aud):
        raise OAuthError("Resposta destinada a outro aplicativo")
    if int(claims.get("exp", 0)) < now - 60:
        raise OAuthError("Resposta do provedor expirada")
    if claims.get("nonce") != nonce:
        raise OAuthError("Resposta do provedor não confere (nonce)")
    if not claims.get("sub"):
        raise OAuthError("Resposta do provedor sem identificador")
    ev = claims.get("email_verified")
    claims["email_verified"] = ev is True or str(ev).lower() == "true"
    claims["email"] = str(claims.get("email") or "").strip().lower()
    return claims


def exchange(store, p, code, redirect_uri, nonce, post=_post):
    sec = store.get("GOOGLE_CLIENT_SECRET") if p == "google" else apple_client_secret(store)
    tok = post(PROVIDERS[p]["token"], {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri, "client_id": client_id(store, p), "client_secret": sec})
    if not tok.get("id_token"):
        raise OAuthError("O provedor não devolveu a identificação")
    return read_claims(p, tok["id_token"], client_id(store, p), nonce)


# ---------------------------------------------------------------- Firebase Authentication (token emitido no navegador)
import hmac

FB_JWKS = "https://www.googleapis.com/service_accounts/v1/jwk/securetoken@system.gserviceaccount.com"
FB_PROVIDERS = {"google": "Google", "apple": "Apple", "microsoft": "Microsoft", "github": "GitHub"}
_FBK = {"keys": {}, "exp": 0.0}
_DI = bytes.fromhex("3031300d060960864801650304020105000420")   # DigestInfo SHA-256 (PKCS#1 v1.5)


def firebase_configured(store):
    return bool(store.get("FIREBASE_API_KEY") and store.get("FIREBASE_AUTH_DOMAIN") and store.get("FIREBASE_PROJECT_ID"))


def firebase_client_config(store):
    return {"apiKey": store.get("FIREBASE_API_KEY"), "authDomain": store.get("FIREBASE_AUTH_DOMAIN"), "projectId": store.get("FIREBASE_PROJECT_ID"), "appId": store.get("FIREBASE_APP_ID")}


def firebase_provider_ids(store):
    raw = store.get("FIREBASE_PROVIDERS") or "google,apple"
    return [p for p in dict.fromkeys(x.strip().lower() for x in raw.replace(";", ",").split(",")) if p in FB_PROVIDERS]


def firebase_keys(force=False):
    """Chaves públicas do Firebase (JWK), com cache pelo tempo que o Google indica."""
    if not force and _FBK["keys"] and time.time() < _FBK["exp"]:
        return _FBK["keys"]
    try:
        with urllib.request.urlopen(urllib.request.Request(FB_JWKS, headers={"User-Agent": "QXMind"}), timeout=10) as r:
            j, cc = json.loads(r.read().decode()), r.headers.get("Cache-Control", "")
    except (OSError, ValueError) as e:
        if _FBK["keys"]:
            return _FBK["keys"]
        raise OAuthError("Não foi possível obter as chaves do Firebase: %s" % e.__class__.__name__)
    m = re.search(r"max-age=(\d+)", cc)
    keys = {k["kid"]: (int.from_bytes(b64u_dec(k["n"]), "big"), int.from_bytes(b64u_dec(k["e"]), "big")) for k in j.get("keys", []) if k.get("kty") == "RSA" and k.get("kid")}
    _FBK.update(keys=keys, exp=time.time() + min(int(m.group(1)) if m else 3600, 86400))
    return keys


def rs256_ok(n, e, msg, sig):
    k = (n.bit_length() + 7) // 8
    if len(sig) != k or k < 256:
        return False
    em = pow(int.from_bytes(sig, "big"), e, n).to_bytes(k, "big")
    want = b"\x00\x01" + b"\xff" * (k - 3 - len(_DI) - 32) + b"\x00" + _DI + hashlib.sha256(msg).digest()
    return hmac.compare_digest(em, want)


def verify_firebase(token, project, now=None):
    try:
        h64, c64, s64 = str(token).split(".")
        hdr, claims, sig = json.loads(b64u_dec(h64)), json.loads(b64u_dec(c64)), b64u_dec(s64)
    except (ValueError, TypeError):
        raise OAuthError("Identificação do Firebase inválida")
    if hdr.get("alg") != "RS256":
        raise OAuthError("Identificação do Firebase inválida (algoritmo)")
    keys = firebase_keys()
    if hdr.get("kid") not in keys:
        keys = firebase_keys(force=True)   # o Google troca as chaves periodicamente
    if hdr.get("kid") not in keys or not rs256_ok(*keys[hdr["kid"]], (h64 + "." + c64).encode(), sig):
        raise OAuthError("Assinatura do Firebase não confere")
    now = now or time.time()
    if claims.get("aud") != project or claims.get("iss") != "https://securetoken.google.com/" + project:
        raise OAuthError("Identificação emitida para outro projeto do Firebase")
    if int(claims.get("exp", 0)) < now or int(claims.get("iat", 0)) > now + 300 or int(claims.get("auth_time", 0)) > now + 300:
        raise OAuthError("Identificação do Firebase expirada. Tente de novo.")
    if not claims.get("sub") or len(str(claims["sub"])) > 128:
        raise OAuthError("Identificação do Firebase sem usuário")
    claims["email_verified"] = claims.get("email_verified") is True
    claims["email"] = str(claims.get("email") or "").strip().lower()
    claims["provider"] = str((claims.get("firebase") or {}).get("sign_in_provider") or "")
    return claims
