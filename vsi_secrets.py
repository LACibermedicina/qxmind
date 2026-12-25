#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VSI SECRETS — cofre de credenciais das integrações (IA, e-mail, vídeo)
=======================================================================
* Nenhuma credencial vem embutida no programa. Ordem de leitura: variável de ambiente  →  data/secrets.json (0600).
* A API nunca devolve o valor completo: só uma máscara (ex.: AIza…W3A).
* Mensagens de erro passam por scrub(): qualquer valor secreto conhecido vira "***" (logs e telas não vazam chaves).
* import_env(): carrega um arquivo .env (CHAVE=valor) no servidor; só aceita nomes conhecidos.
"""
import json, os, re, threading

# nome -> (grupo, rótulo, secreto?)
KEYS = {
    "GEMINI_API_KEY": ("ia", "Gemini — chave principal", True), "GOOGLE_API_KEY": ("ia", "Google — chave alternativa (usada pelo Gemini)", True),
    "GEMINI_CURL_API_KEY": ("ia", "Gemini — chave de reserva", True), "GEMINI_MODEL": ("ia", "Gemini — modelo (padrão gemini-flash-latest)", False),
    "GEMINI_BASE_URL": ("ia", "Gemini — endereço base (avançado)", False),
    "OPENAI_API_KEY": ("ia", "OpenAI — chave", True), "AI_INTEGRATIONS_OPENAI_API_KEY": ("ia", "OpenAI via proxy (Modelfarm) — chave", True),
    "AI_INTEGRATIONS_OPENAI_BASE_URL": ("ia", "OpenAI via proxy (Modelfarm) — endereço", False), "OPENAI_BASE_URL": ("ia", "OpenAI — endereço base (avançado)", False),
    "OPENAI_MODEL": ("ia", "OpenAI — modelo (padrão gpt-4o-mini)", False),
    "POLLINATIONS_API_KEY": ("ia", "Pollinations — chave", True), "POLLINATIONS_BASE_URL": ("ia", "Pollinations — endereço base (avançado)", False),
    "POLLINATIONS_MODEL": ("ia", "Pollinations — modelo (padrão openai)", False), "POLLINATIONS_ANONYMOUS": ("ia", "Pollinations sem chave (true/false)", False),
    "ANTHROPIC_API_KEY": ("ia", "Claude (Anthropic) — chave", True), "ANTHROPIC_MODEL": ("ia", "Claude — modelo (padrão claude-haiku-5-5)", False),
    "ANTHROPIC_BASE_URL": ("ia", "Claude — endereço base (avançado)", False), "AI_ORDER": ("ia", "Ordem de contingência (padrão gemini,openai,pollinations,claude)", False),
    "GEMINI_IMAGE_MODEL": ("ia", "Gemini — modelo de imagem (padrão gemini-3.1-flash-image)", False), "OPENAI_IMAGE_MODEL": ("ia", "OpenAI — modelo de imagem (padrão gpt-image-1.5)", False),
    "OPENAI_STT_MODEL": ("ia", "OpenAI — modelo de transcrição (padrão gpt-transcribe)", False),
    "AGORA_APP_ID": ("video", "Agora — App ID", False), "AGORA_APP_CERTIFICATE": ("video", "Agora — App Certificate", True),
    "JITSI_DOMAIN": ("video", "Jitsi — domínio de reserva (padrão meet.jit.si)", False),
    "SMTP_HOST": ("email", "SMTP — servidor", False), "SMTP_PORT": ("email", "SMTP — porta", False), "SMTP_SECURE": ("email", "SMTP — SSL direto (true para porta 465)", False),
    "SMTP_USER": ("email", "SMTP — usuário", False), "SMTP_PASS": ("email", "SMTP — senha", True), "MAIL_FROM": ("email", "Remetente", False),
    "SMTP_VERIFY": ("email", "SMTP — validar certificado (padrão true)", False),
    "SMTP2_HOST": ("email", "SMTP de reserva — servidor", False), "SMTP2_PORT": ("email", "SMTP de reserva — porta", False), "SMTP2_SECURE": ("email", "SMTP de reserva — SSL direto", False),
    "SMTP2_USER": ("email", "SMTP de reserva — usuário", False), "SMTP2_PASS": ("email", "SMTP de reserva — senha", True),
    "IMAP_HOST": ("email", "IMAP — servidor", False), "IMAP_PORT": ("email", "IMAP — porta", False), "IMAP_SECURE": ("email", "IMAP — SSL (padrão true)", False),
    "IMAP_USER": ("email", "IMAP — usuário", False), "IMAP_PASS": ("email", "IMAP — senha", True),
    "GOOGLE_CLIENT_ID": ("login", "Google — Client ID (OAuth, aplicativo da Web)", False), "GOOGLE_CLIENT_SECRET": ("login", "Google — Client secret", True),
    "APPLE_SERVICES_ID": ("login", "Apple — Services ID (identificador do 'Sign in with Apple')", False), "APPLE_TEAM_ID": ("login", "Apple — Team ID", False),
    "APPLE_KEY_ID": ("login", "Apple — Key ID", False), "APPLE_PRIVATE_KEY": ("login", "Apple — chave privada (.p8): cole o arquivo inteiro", True),
    "FIREBASE_API_KEY": ("login", "Firebase — apiKey (configuração do app da Web)", False), "FIREBASE_AUTH_DOMAIN": ("login", "Firebase — authDomain (ex.: projeto.firebaseapp.com)", False),
    "FIREBASE_PROJECT_ID": ("login", "Firebase — projectId", False), "FIREBASE_APP_ID": ("login", "Firebase — appId", False),
    "FIREBASE_PROVIDERS": ("login", "Firebase — botões a mostrar (padrão google,apple; também microsoft, github)", False),
    "OAUTH_SIGNUP": ("login", "Quem entra com Google/Apple sem conta: auto = cria a conta · existing = só contas existentes", False),
}
LOCK = threading.Lock()


class Store:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "secrets.json")
        self._cache = None

    def _load(self):
        if self._cache is None:
            try:
                self._cache = json.load(open(self.path, encoding="utf-8"))
            except (OSError, ValueError):
                self._cache = {}
        return self._cache

    def get(self, name, default=""):
        v = os.environ.get(name)
        if v is not None and v != "":
            return v.strip()
        return str(self._load().get(name, default) or default).strip()

    def source(self, name):
        if os.environ.get(name):
            return "ambiente"
        return "cofre" if self._load().get(name) else ""

    def set_many(self, values):
        """Grava (ou apaga, se vazio) as chaves informadas. Retorna os nomes alterados."""
        changed = []
        with LOCK:
            cur = dict(self._load())
            for k, v in values.items():
                if k not in KEYS:
                    continue
                v = str(v or "").strip()
                if k == "APPLE_PRIVATE_KEY" and v:   # arquivo .p8 colado (com ou sem quebras de linha): guarda só o conteúdo base64
                    m = re.search(r"-----BEGIN [A-Z ]*PRIVATE KEY-----(.*?)-----END [A-Z ]*PRIVATE KEY-----", v, re.S)
                    v = re.sub(r"[^A-Za-z0-9+/=]", "", m.group(1) if m else v.replace("\\n", ""))
                if "\n" in v or "\r" in v or len(v) > 600:
                    raise ValueError("valor inválido para " + k)
                if v:
                    cur[k] = v
                else:
                    cur.pop(k, None)
                changed.append(k)
            tmp = self.path + ".tmp"
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(cur, f, indent=1, ensure_ascii=False)
            os.replace(tmp, self.path)
            try:
                os.chmod(self.path, 0o600)
            except OSError:
                pass
            self._cache = cur
        return changed

    def import_env(self, path):
        """Lê um arquivo .env (CHAVE=valor); ignora comentários, aspas e nomes desconhecidos. Retorna os nomes importados."""
        return self.import_text(open(path, encoding="utf-8", errors="replace").read())

    def import_text(self, text):
        vals = {}
        for line in str(text).splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip().replace("export ", "").strip(), v.strip().strip('"').strip("'")
            if k in KEYS and v:
                vals[k] = v
        self.set_many(vals)
        return sorted(vals)

    def secret_values(self):
        vals = [self.get(k) for k, (_, _, sec) in KEYS.items() if sec]
        return [v for v in vals if len(v) >= 6]

    def scrub(self, text):
        s = str(text)
        for v in sorted(self.secret_values(), key=len, reverse=True):
            s = s.replace(v, "***")
        return re.sub(r"(sk-[A-Za-z0-9_\-]{12,}|AIza[0-9A-Za-z_\-]{20,}|AQ\.[A-Za-z0-9_\-]{20,}|sk_[A-Za-z0-9]{12,})", "***", s)

    def mask(self, name):
        v = self.get(name)
        if not v:
            return ""
        if not KEYS[name][2]:
            return v
        if "PASS" in name or "CERTIFICATE" in name:      # senhas e certificados: nenhum caractere é revelado
            return "••••••••"
        return (v[:4] + "…" + v[-3:]) if len(v) >= 14 else "••••••"

    def view(self):
        """Tudo que o painel precisa mostrar, sem nenhum valor secreto completo."""
        return [{"name": k, "group": g, "label": lab, "secret": sec, "set": bool(self.get(k)), "source": self.source(k), "masked": self.mask(k)} for k, (g, lab, sec) in KEYS.items()]
