"""Servidores FALSOS locais (IA, SMTP, IMAP) para testar integrações sem internet e sem credenciais reais."""
import base64, email, email.policy, json, http.server, socketserver, threading

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="

class AIFake:
    """Responde no formato do Gemini, da OpenAI/Pollinations e do Claude. MODE[(provedor, chave)] = ok|500|403."""
    def __init__(self):
        self.mode, self.calls = {}, []
        outer = self
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(s, *a): pass
            def do_POST(s):
                n = int(s.headers.get("Content-Length", 0)); raw = s.rfile.read(n); p = s.path
                body = {} if p.endswith("/audio/transcriptions") else json.loads(raw or b"{}")
                if ":generateContent" in p: prov, key = "gemini", s.headers.get("X-goog-api-key", "")
                elif p.endswith("/v1/messages"): prov, key = "claude", s.headers.get("x-api-key", "")
                elif "/pollen/" in p: prov, key = "pollinations", s.headers.get("Authorization", "").replace("Bearer ", "")
                else: prov, key = "openai", s.headers.get("Authorization", "").replace("Bearer ", "")
                outer.calls.append((prov, key)); mode = outer.mode.get((prov, key), "ok")
                if mode in ("403", "500"):
                    s.send_response(int(mode)); s.end_headers(); s.wfile.write(b'{"error":"falha simulada"}'); return
                special = None   # imagem e áudio
                if body.get("generationConfig", {}).get("responseModalities"): special = {"candidates": [{"content": {"parts": [{"text": "ok"}, {"inlineData": {"mimeType": "image/png", "data": PNG}}]}}]}
                elif p.endswith("/images/generations"): special = {"data": [{"b64_json": PNG}]}
                elif p.endswith("/audio/transcriptions"): special = {"text": "Fala simulada do trecho."}
                elif '"inlineData"' in json.dumps(body): special = {"candidates": [{"content": {"parts": [{"text": json.dumps({"lines": [{"t": 1, "text": "Incisão e dissecção do músculo temporal."}, {"t": 2, "text": "Craniotomia e abertura da dura."}]})}]}}]}
                if special is not None:
                    s.send_response(200); s.send_header("Content-Type", "application/json"); s.end_headers(); s.wfile.write(json.dumps(special).encode()); return
                wants_json = bool(body.get("generationConfig", {}).get("responseMimeType") or body.get("response_format")) or "SOMENTE com JSON" in json.dumps(body, ensure_ascii=False)
                msgs = json.dumps(body)
                if wants_json and "flashcards" in msgs.lower():
                    text = json.dumps({"cards": [{"front": "O que é a fissura silviana?", "back": "Sulco que separa o lobo temporal do frontal."}, {"front": "Qual artéria percorre a fissura?", "back": "A artéria cerebral média."}]})
                elif wants_json:
                    text = json.dumps({"summary": "Resumo simulado do texto.", "key_points": ["ponto 1", "ponto 2"], "questions": ["pergunta 1?"]})
                else:
                    text = "Resposta simulada da IA."
                if prov == "gemini": out = {"candidates": [{"content": {"parts": [{"text": text}]}}]}
                elif prov == "claude": out = {"content": [{"type": "text", "text": text}]}
                else: out = {"choices": [{"message": {"content": text}}]}
                s.send_response(200); s.send_header("Content-Type", "application/json"); s.end_headers(); s.wfile.write(json.dumps(out).encode())
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.base = "http://127.0.0.1:%d" % self.srv.server_address[1]

class _TS(socketserver.ThreadingTCPServer):
    allow_reuse_address = True; daemon_threads = True

class SMTPFake:
    def __init__(self, user="u@exemplo.com", pw="senha-do-teste"):
        self.inbox, outer = [], self
        class H(socketserver.StreamRequestHandler):
            def w(s, t): s.wfile.write((t + "\r\n").encode()); s.wfile.flush()
            def handle(s):
                s.w("220 fake ESMTP")
                try:
                    while True:
                        line = s.rfile.readline().decode("utf-8", "replace").strip()
                        if not line: return
                        c = line.upper()
                        if c.startswith("EHLO"): s.wfile.write(b"250-fake\r\n250 AUTH PLAIN LOGIN\r\n"); s.wfile.flush()
                        elif c.startswith("AUTH PLAIN"):
                            parts = base64.b64decode(line.split()[2]).split(b"\0")
                            s.w("235 ok" if (parts[1].decode(), parts[2].decode()) == (user, pw) else "535 recusado")
                        elif c.startswith("AUTH"): s.w("535 recusado")
                        elif c == "DATA":
                            s.w("354 go"); buf = b""
                            while not buf.endswith(b"\r\n.\r\n"): buf += s.rfile.readline()
                            outer.inbox.append(email.message_from_bytes(buf[:-5], policy=email.policy.default)); s.w("250 queued")
                        elif c == "QUIT": s.w("221 bye"); return
                        else: s.w("250 ok")
                except ConnectionError: pass
        self.srv = _TS(("127.0.0.1", 0), H); threading.Thread(target=self.srv.serve_forever, daemon=True).start(); self.port = self.srv.server_address[1]
