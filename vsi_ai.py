#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VSI AI — roteador de IA com contingência (failsafe)
====================================================
Ordem padrão:  Gemini → OpenAI → Pollinations → Claude   (mude com AI_ORDER=gemini,openai,pollinations,claude)

* Usa só as credenciais que existem; as que faltam são puladas.
* Cada provedor tem "disjuntor": depois de falhas seguidas ele descansa um tempo (e volta sozinho), para não atrasar cada pedido.
* Se TODOS estiverem em descanso, tenta todos mesmo assim (melhor tentar do que ficar sem resposta).
* test_all(): chama cada provedor de verdade com uma pergunta mínima e informa ok/falha/latência (botão "Testar" do painel).
* Erros e logs passam por Store.scrub(): nenhuma chave aparece em mensagens.
* Só biblioteca padrão (urllib). O conteúdo das conversas não é gravado; só provedor, sucesso e tempo.
"""
import json, re, threading, time, urllib.error, urllib.request

DEFAULT_ORDER = ["gemini", "openai", "pollinations", "claude"]
LOCK = threading.Lock()


class AIError(Exception):
    def __init__(self, kind, msg, status=None):
        super().__init__(msg)
        self.kind, self.status = kind, status   # kind: auth | rate | server | network | bad | config


def _post(url, headers, body, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=dict({"Content-Type": "application/json", "User-Agent": "qxmind/1.0"}, **headers), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        raw = ""
        try:
            raw = e.read().decode("utf-8", "replace")[:300]
        except Exception:  # noqa: BLE001
            pass
        kind = "auth" if e.code in (401, 403) else "rate" if e.code == 429 else "server" if e.code >= 500 else "bad"
        raise AIError(kind, "HTTP %d %s" % (e.code, raw.replace("\n", " ")), e.code)
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        raise AIError("network", "rede: %s" % getattr(e, "reason", e))
    except ValueError:
        raise AIError("bad", "resposta não é JSON")


def _msgs(system, messages):
    out = []
    if system:
        out.append({"role": "system", "content": system})
    return out + [{"role": m["role"], "content": m["content"]} for m in messages]


class Provider:
    name, label = "", ""

    def __init__(self, store):
        self.store = store

    def credentials(self):
        return []   # lista de dicts (cada um é uma tentativa possível)

    def configured(self):
        return bool(self.credentials())


class Gemini(Provider):
    name, label = "gemini", "Gemini"

    def credentials(self):
        keys = [k for k in (self.store.get("GEMINI_API_KEY"), self.store.get("GOOGLE_API_KEY"), self.store.get("GEMINI_CURL_API_KEY")) if k]
        seen, out = set(), []
        for k in keys:
            if k not in seen:
                seen.add(k)
                out.append({"key": k, "tag": "chave %d" % (len(out) + 1)})
        return out

    def call(self, cred, system, messages, max_tokens, temperature, want_json, timeout):
        base = (self.store.get("GEMINI_BASE_URL") or "https://generativelanguage.googleapis.com").rstrip("/")
        model = self.store.get("GEMINI_MODEL") or "gemini-flash-latest"
        body = {"contents": [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]} for m in messages],
                "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temperature}}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        if want_json:
            body["generationConfig"]["responseMimeType"] = "application/json"
        j = _post("%s/v1beta/models/%s:generateContent" % (base, model), {"X-goog-api-key": cred["key"]}, body, timeout)
        try:
            return "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"]), model
        except (KeyError, IndexError, TypeError):
            raise AIError("bad", "resposta do Gemini sem texto (%s)" % str(j)[:120])


class OpenAI(Provider):
    name, label = "openai", "OpenAI"

    def credentials(self):
        out = []
        pk, pb = self.store.get("AI_INTEGRATIONS_OPENAI_API_KEY"), self.store.get("AI_INTEGRATIONS_OPENAI_BASE_URL")
        if pk and pb:
            out.append({"key": pk, "base": pb.rstrip("/"), "tag": "proxy"})
        k = self.store.get("OPENAI_API_KEY") or (pk if not pb else "")
        if k:
            out.append({"key": k, "base": (self.store.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/"), "tag": "api.openai.com"})
        return out

    def call(self, cred, system, messages, max_tokens, temperature, want_json, timeout):
        model = self.store.get("OPENAI_MODEL") or "gpt-4o-mini"
        body = {"model": model, "messages": _msgs(system, messages), "max_tokens": max_tokens, "temperature": temperature}
        if want_json:
            body["response_format"] = {"type": "json_object"}
        h = {"Authorization": "Bearer " + cred["key"]}
        try:
            j = _post(cred["base"] + "/chat/completions", h, body, timeout)
        except AIError as e:
            if e.kind == "bad" and "max_tokens" in str(e):   # modelos novos exigem max_completion_tokens
                body["max_completion_tokens"] = body.pop("max_tokens")
                body.pop("temperature", None)
                j = _post(cred["base"] + "/chat/completions", h, body, timeout)
            else:
                raise
        try:
            return j["choices"][0]["message"]["content"] or "", model
        except (KeyError, IndexError, TypeError):
            raise AIError("bad", "resposta da OpenAI sem texto")


class Pollinations(Provider):
    name, label = "pollinations", "Pollinations"

    def credentials(self):
        k = self.store.get("POLLINATIONS_API_KEY")
        anon = self.store.get("POLLINATIONS_ANONYMOUS").lower() in ("1", "true", "yes", "sim")
        if not k and not anon:
            return []
        base = self.store.get("POLLINATIONS_BASE_URL") or ("https://gen.pollinations.ai/v1" if k.startswith("sk_") else "https://text.pollinations.ai/openai")
        return [{"key": k, "base": base.rstrip("/"), "tag": "com chave" if k else "anônimo"}]

    def call(self, cred, system, messages, max_tokens, temperature, want_json, timeout):
        model = self.store.get("POLLINATIONS_MODEL") or "openai"
        body = {"model": model, "messages": _msgs(system, messages), "max_tokens": max_tokens, "temperature": temperature}
        if want_json:
            body["response_format"] = {"type": "json_object"}
        url = cred["base"] + ("/chat/completions" if not cred["base"].endswith("/openai") else "")
        j = _post(url, {"Authorization": "Bearer " + cred["key"]} if cred["key"] else {}, body, timeout)
        try:
            return j["choices"][0]["message"]["content"] or "", model
        except (KeyError, IndexError, TypeError):
            raise AIError("bad", "resposta do Pollinations sem texto")


class Claude(Provider):
    name, label = "claude", "Claude"

    def credentials(self):
        k = self.store.get("ANTHROPIC_API_KEY")
        return [{"key": k, "tag": "anthropic"}] if k else []

    def call(self, cred, system, messages, max_tokens, temperature, want_json, timeout):
        model = self.store.get("ANTHROPIC_MODEL") or "claude-haiku-5-5"
        base = (self.store.get("ANTHROPIC_BASE_URL") or "https://api.anthropic.com").rstrip("/")
        body = {"model": model, "max_tokens": max_tokens, "temperature": temperature, "messages": [{"role": m["role"], "content": m["content"]} for m in messages]}
        if system:
            body["system"] = system
        j = _post(base + "/v1/messages", {"x-api-key": cred["key"], "anthropic-version": "2023-06-01"}, body, timeout)
        try:
            return "".join(b.get("text", "") for b in j["content"] if b.get("type") == "text"), model
        except (KeyError, TypeError):
            raise AIError("bad", "resposta do Claude sem texto")


class Router:
    def __init__(self, store, on_usage=None):
        self.store, self.on_usage = store, on_usage
        self.providers = {c.name: c(store) for c in (Gemini, OpenAI, Pollinations, Claude)}
        self.state = {n: {"fails": 0, "open_until": 0.0, "last_ok": None, "last_error": "", "ok": 0, "err": 0, "ms": 0.0, "tested": None} for n in self.providers}
        self.cred_open = {}   # (provedor, tag) -> reabre em

    def order(self):
        raw = [x.strip().lower() for x in (self.store.get("AI_ORDER") or ",".join(DEFAULT_ORDER)).split(",")]
        o = [x for x in raw if x in self.providers]
        return o + [n for n in DEFAULT_ORDER if n not in o]

    def _mark_ok(self, name, ms):
        with LOCK:
            s = self.state[name]
            s.update(fails=0, open_until=0.0, last_ok=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), last_error="")
            s["ok"] += 1
            s["ms"] = ms if not s["ms"] else s["ms"] * 0.7 + ms * 0.3

    def _mark_fail(self, name, err):
        with LOCK:
            s = self.state[name]
            s["fails"] += 1
            s["err"] += 1
            s["last_error"] = "%s: %s" % (err.kind, self.store.scrub(err))[:240]
            cool = 600 if err.kind == "auth" else min(300, 15 * 2 ** max(0, s["fails"] - 2)) if s["fails"] >= 2 else 0
            s["open_until"] = time.time() + cool if cool else 0.0

    def chat(self, messages, system="", max_tokens=700, temperature=0.4, want_json=False, feature="geral", timeout=25, user_id=None, only=None):
        """Retorna {text, provider, model, ms, attempts:[{provider,status,detail}]}; levanta AIError('config'|'server') se nada responder."""
        attempts, now = [], time.time()
        names = [only] if only else self.order()
        usable = [n for n in names if self.providers[n].configured()]
        if not usable:
            raise AIError("config", "Nenhuma IA configurada: cadastre ao menos uma credencial em Integrações.")
        pass_list = [n for n in usable if self.state[n]["open_until"] <= now] or usable   # tudo em descanso → tenta todos
        for n in usable:
            if n not in pass_list:
                attempts.append({"provider": n, "status": "descansando", "detail": "disjuntor aberto após falhas seguidas"})
        for n in pass_list:
            p = self.providers[n]
            for cred in p.credentials():
                t0 = time.time()
                try:
                    text, model = p.call(cred, system, messages, max_tokens, temperature, want_json, timeout)
                    if want_json:
                        parsed = extract_json(text)
                        if parsed is None:
                            raise AIError("bad", "resposta não veio em JSON válido")
                        text = json.dumps(parsed, ensure_ascii=False)
                    if not text.strip():
                        raise AIError("bad", "resposta vazia")
                    ms = int((time.time() - t0) * 1000)
                    self._mark_ok(n, ms)
                    attempts.append({"provider": n, "status": "ok", "detail": cred.get("tag", ""), "ms": ms})
                    if self.on_usage:
                        self.on_usage(feature, n, True, ms, user_id)
                    return {"text": text, "provider": n, "model": model, "ms": ms, "attempts": attempts}
                except AIError as e:
                    ms = int((time.time() - t0) * 1000)
                    self._mark_fail(n, e)
                    attempts.append({"provider": n, "status": "falhou", "detail": "%s (%s)" % (e.kind, cred.get("tag", "")), "ms": ms})
                    if self.on_usage:
                        self.on_usage(feature, n, False, ms, user_id)
                    if e.kind == "rate":
                        break          # outra chave do mesmo provedor teria o mesmo limite: vá para o próximo
        raise AIError("server", "Nenhuma IA respondeu agora. Tentativas: " + "; ".join("%s=%s" % (a["provider"], a["status"]) for a in attempts))

    def chat_json(self, *a, **k):
        r = self.chat(*a, want_json=True, **k)
        r["data"] = json.loads(r["text"])
        return r

    def test_all(self):
        out = []
        for n in self.order():
            p = self.providers[n]
            creds = p.credentials()
            row = {"provider": n, "label": p.label, "configured": bool(creds), "keys": len(creds)}
            if not creds:
                row.update(ok=None, detail="sem credencial cadastrada")
                out.append(row)
                continue
            t0 = time.time()
            try:
                r = self.chat([{"role": "user", "content": "Responda apenas com a palavra OK."}], max_tokens=16, temperature=0, feature="teste", only=n, timeout=20)
                row.update(ok=True, ms=r["ms"], model=r["model"], detail="respondeu em %d ms" % r["ms"])
            except AIError as e:
                row.update(ok=False, ms=int((time.time() - t0) * 1000), detail=self.store.scrub(e)[:240])
            self.state[n]["tested"] = {"ok": row["ok"], "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "detail": row["detail"]}
            out.append(row)
        return out

    def status(self):
        now, rows = time.time(), []
        for n in self.order():
            p, s = self.providers[n], self.state[n]
            creds = p.credentials()
            rows.append({"provider": n, "label": p.label, "configured": bool(creds), "keys": len(creds), "state": ("sem credencial" if not creds else "descansando" if s["open_until"] > now else "pronto"),
                         "fails": s["fails"], "ok": s["ok"], "err": s["err"], "avg_ms": int(s["ms"]), "last_ok": s["last_ok"], "last_error": s["last_error"], "tested": s["tested"],
                         "retry_in": max(0, int(s["open_until"] - now))})
        return {"order": self.order(), "providers": rows, "any": any(r["configured"] for r in rows)}


def extract_json(text):
    """Aceita JSON puro, dentro de cercas ``` ou com texto ao redor."""
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t, flags=re.I)
    for cand in (t, ):
        try:
            return json.loads(cand)
        except ValueError:
            pass
    for open_c, close_c in (("{", "}"), ("[", "]")):
        i, j = t.find(open_c), t.rfind(close_c)
        if 0 <= i < j:
            try:
                return json.loads(t[i:j + 1])
            except ValueError:
                continue
    return None
