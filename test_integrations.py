#!/usr/bin/env python3
"""Cofre de credenciais e roteador de IA com contingência — contra servidores FALSOS locais (nenhuma credencial real, sem internet)."""
import json, os, sys, tempfile, threading, http.server, stat
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import vsi_secrets as VS, vsi_ai as AI
FAILS = 0
def ok(c, label, extra=""):
    global FAILS
    print(("  OK   " if c else "  FALHA ") + label + ("  " + str(extra) if extra != "" else "")); FAILS += (not c)

# ---------------------------------------------------------------- servidor falso dos 4 provedores
MODE, CALLS = {}, []     # MODE[(provedor, chave)] = ok | 403 | 429 | 500 | badjson | fence | echo
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); body = json.loads(self.rfile.read(n) or b"{}")
        p = self.path
        if ":generateContent" in p: prov, key = "gemini", self.headers.get("X-goog-api-key", "")
        elif p.endswith("/v1/messages"): prov, key = "claude", self.headers.get("x-api-key", "")
        elif "/pollen/" in p: prov, key = "pollinations", self.headers.get("Authorization", "").replace("Bearer ", "")
        else: prov, key = "openai", self.headers.get("Authorization", "").replace("Bearer ", "")
        CALLS.append((prov, key, p)); mode = MODE.get((prov, key), "ok")
        if mode in ("403", "429", "500"):
            self.send_response(int(mode)); self.end_headers(); self.wfile.write(json.dumps({"error": {"message": "falha simulada usando a chave " + key}}).encode()); return
        wants_json = bool(body.get("generationConfig", {}).get("responseMimeType") or body.get("response_format"))
        text = "OK" if not wants_json else ('{"cards":[{"front":"A","back":"B"}]}' if mode != "badjson" else "isto não é json")
        if mode == "fence": text = '```json\n{"cards":[{"front":"A","back":"B"}]}\n```'
        if prov == "gemini": out = {"candidates": [{"content": {"parts": [{"text": text}]}}]}
        elif prov == "claude": out = {"content": [{"type": "text", "text": text}]}
        else: out = {"choices": [{"message": {"content": text}}]}
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(json.dumps(out).encode())
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:%d" % srv.server_address[1]
data = tempfile.mkdtemp(prefix="sec_")
for k in [k for k in os.environ if k in VS.KEYS]: del os.environ[k]
store = VS.Store(data)
def config(**kw):
    store.set_many({k: "" for k in VS.KEYS}); store.set_many(kw); MODE.clear(); CALLS.clear()
    return AI.Router(store)

print("== Cofre de credenciais")
config(GEMINI_API_KEY="AIzaFAKEKEYFORTESTS000000000001", SMTP_USER="info@exemplo.com", SMTP_PASS="senha-falsa-123")
ok(stat.S_IMODE(os.stat(store.path).st_mode) == 0o600, "arquivo do cofre com permissão 0600")
ok(store.mask("GEMINI_API_KEY") == "AIza…001" and store.mask("SMTP_USER") == "info@exemplo.com" and store.mask("SMTP_PASS") == "••••••••", "chaves aparecem só mascaradas; usuário aparece inteiro")
ok(not any("AIzaFAKE" in json.dumps(v) or "senha-falsa" in json.dumps(v) for v in store.view()), "a visão para o painel nunca contém o valor secreto")
ok("***" in store.scrub("erro com AIzaFAKEKEYFORTESTS000000000001 e senha-falsa-123") and "AIza" not in store.scrub("x AIzaSyAbcdefghijklmnopqrstuvwx y"), "scrub() remove chaves conhecidas e padrões de chave")
store.set_many({"NAO_EXISTE": "x"}); ok("NAO_EXISTE" not in store._load(), "nomes desconhecidos são ignorados")
try: store.set_many({"SMTP_USER": "a\nb"}); bad = False
except ValueError: bad = True
ok(bad, "valores com quebra de linha são recusados")
envf = os.path.join(data, "x.env"); open(envf, "w").write("# comentário\nGEMINI_API_KEY='AIzaFROMENVFILE0000000000000002'\nexport SMTP_HOST=smtp.exemplo.com\nSMTP_PORT=465\nDESCONHECIDA=1\nVAZIA=\n")
ok(store.import_env(envf) == ["GEMINI_API_KEY", "SMTP_HOST", "SMTP_PORT"] and store.get("GEMINI_API_KEY").endswith("0002"), "importa .env (aspas, export, comentários) só com nomes conhecidos")
os.environ["SMTP_HOST"] = "do-ambiente.exemplo.com"; ok(store.get("SMTP_HOST") == "do-ambiente.exemplo.com" and store.source("SMTP_HOST") == "ambiente", "variável de ambiente tem prioridade sobre o cofre"); del os.environ["SMTP_HOST"]

print("== Contingência de IA: Gemini → OpenAI → Pollinations → Claude")
ALL = dict(GEMINI_API_KEY="G1", GOOGLE_API_KEY="G2", GEMINI_CURL_API_KEY="G3", GEMINI_BASE_URL=B,
           OPENAI_API_KEY="O1", OPENAI_BASE_URL=B + "/openai/v1", POLLINATIONS_API_KEY="sk_P1", POLLINATIONS_BASE_URL=B + "/pollen/v1", ANTHROPIC_API_KEY="C1", ANTHROPIC_BASE_URL=B)
MSG = [{"role": "user", "content": "oi"}]
r = config(**ALL); out = r.chat(MSG); ok(out["provider"] == "gemini" and len(CALLS) == 1, "tudo no ar: usa o Gemini primeiro (uma única chamada)")
r = config(**ALL); MODE[("gemini", "G1")] = "403"; out = r.chat(MSG); ok(out["provider"] == "gemini" and [c[1] for c in CALLS] == ["G1", "G2"], "chave do Gemini recusada → tenta a próxima chave do Gemini")
r = config(**ALL); [MODE.__setitem__(("gemini", k), "500") for k in ("G1", "G2", "G3")]; out = r.chat(MSG); ok(out["provider"] == "openai" and out["attempts"][0]["provider"] == "gemini", "Gemini fora do ar → OpenAI")
r = config(**ALL); [MODE.__setitem__(("gemini", k), "500") for k in ("G1", "G2", "G3")]; MODE[("openai", "O1")] = "500"; out = r.chat(MSG); ok(out["provider"] == "pollinations", "Gemini e OpenAI fora → Pollinations")
r = config(**ALL); [MODE.__setitem__(("gemini", k), "500") for k in ("G1", "G2", "G3")]; MODE[("openai", "O1")] = "500"; MODE[("pollinations", "sk_P1")] = "500"; out = r.chat(MSG); ok(out["provider"] == "claude" and [a["provider"] for a in out["attempts"]][-1] == "claude", "os três primeiros fora → Claude (última contingência)")
r = config(**ALL); [MODE.__setitem__(k, "500") for k in (("gemini", "G1"), ("gemini", "G2"), ("gemini", "G3"), ("openai", "O1"), ("pollinations", "sk_P1"), ("claude", "C1"))]
try: r.chat(MSG); raised = None
except AI.AIError as e: raised = e
ok(raised and raised.kind == "server" and "claude=falhou" in str(raised), "todos falham → erro claro com o resumo das tentativas")
ok("G1" not in str(raised) and "sk_P1" not in str(raised), "o erro final não vaza chaves")
r = config(ANTHROPIC_API_KEY="C1", ANTHROPIC_BASE_URL=B); ok(r.chat(MSG)["provider"] == "claude", "só o Claude configurado → usa o Claude")
r = config()
try: r.chat(MSG); raised = None
except AI.AIError as e: raised = e
ok(raised and raised.kind == "config", "nenhuma credencial → mensagem de configuração (sem tentar rede)")
r = config(**ALL); r.chat(MSG, only="openai"); ok(CALLS[-1][0] == "openai", "uso de um provedor específico")
r = config(**ALL, AI_ORDER="claude,gemini"); ok(r.order() == ["claude", "gemini", "openai", "pollinations"] and r.chat(MSG)["provider"] == "claude", "AI_ORDER muda a ordem de contingência")
r = config(**ALL); MODE[("gemini", "G1")] = "429"; out = r.chat(MSG); ok(out["provider"] == "openai" and [c[1] for c in CALLS] == ["G1", "O1"], "limite de uso (429) → vai direto ao próximo provedor, sem insistir em outras chaves")
r = config(**ALL); [MODE.__setitem__(("gemini", k), "500") for k in ("G1", "G2", "G3")]
r.chat(MSG); r.chat(MSG); CALLS.clear(); r.chat(MSG); ok(all(c[0] != "gemini" for c in CALLS), "disjuntor: Gemini em descanso após falhas seguidas é pulado (sem esperar timeout)")
st = r.status(); g = next(p for p in st["providers"] if p["provider"] == "gemini"); ok(g["state"] == "descansando" and g["fails"] >= 2 and g["retry_in"] > 0, "status mostra descanso e quando volta", "volta em %ds" % g["retry_in"])
for n in r.state: r.state[n]["open_until"] = __import__("time").time() + 999
CALLS.clear(); out = r.chat(MSG); ok(out["provider"] in ("openai", "pollinations", "claude") and CALLS, "todos em descanso → tenta todos mesmo assim")
r = config(**ALL); MODE[("gemini", "G1")] = "fence"; out = r.chat_json(MSG, system="x"); ok(out["data"]["cards"][0]["front"] == "A" and out["provider"] == "gemini", "JSON em cerca de código é aceito")
r = config(**ALL); MODE[("gemini", "G1")] = "badjson"; MODE[("gemini", "G2")] = "badjson"; MODE[("gemini", "G3")] = "badjson"; out = r.chat_json(MSG); ok(out["provider"] == "openai", "resposta que não é JSON válido → tenta o próximo provedor")
r = config(**ALL); MODE[("gemini", "G1")] = "403"; r.chat(MSG); ok("G1" not in (r.state["gemini"]["last_error"]), "último erro registrado não contém a chave (servidor falso devolveu a chave no corpo)", r.state["gemini"]["last_error"][:80])
r = config(OPENAI_API_KEY="O1", OPENAI_BASE_URL=B + "/openai/v1", AI_INTEGRATIONS_OPENAI_API_KEY="O1", AI_INTEGRATIONS_OPENAI_BASE_URL="http://127.0.0.1:9/modelfarm/openai")
out = r.chat(MSG); ok(out["provider"] == "openai" and [a["status"] for a in out["attempts"]] == ["falhou", "ok"] and "proxy" in out["attempts"][0]["detail"], "proxy local indisponível (Modelfarm) → usa a API pública da OpenAI")
r = config(**ALL); [MODE.__setitem__(("gemini", k), "403") for k in ("G1", "G2", "G3")]; MODE[("claude", "C1")] = "500"
rows = r.test_all(); by = {x["provider"]: x for x in rows}
ok(by["gemini"]["ok"] is False and by["openai"]["ok"] is True and by["pollinations"]["ok"] is True and by["claude"]["ok"] is False, "teste de credenciais: cada provedor é chamado de verdade e o resultado individual é informado")
ok(all("G1" not in x["detail"] for x in rows), "resultado do teste não expõe chaves")
r = config(GEMINI_API_KEY="G1", GEMINI_BASE_URL=B); rows = r.test_all(); ok(next(x for x in rows if x["provider"] == "openai")["ok"] is None and next(x for x in rows if x["provider"] == "gemini")["ok"] is True, "provedor sem credencial aparece como 'não configurado' (não é falha)")
r = config(**ALL); used = []; r.on_usage = lambda f, p, okk, ms, uid: used.append((f, p, okk)); r.chat(MSG, feature="resumo", user_id=3); ok(used == [("resumo", "gemini", True)], "uso registrado só com recurso/provedor/resultado (sem conteúdo)")
print("\n" + ("TODOS OS TESTES PASSARAM" if not FAILS else "%d FALHA(S)" % FAILS)); sys.exit(1 if FAILS else 0)
