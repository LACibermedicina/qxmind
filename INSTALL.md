# Instalação do QXMind no servidor

O pacote prepara **tudo do lado do servidor antes do primeiro acesso** e termina com um **certificado de prontidão** que *executa* cada função necessária (banco, backup + restauração, senhas, cookies, cabeçalhos de segurança, IP atrás de proxy, motor de selos gravando e lendo um selo de verdade, serviço, galeria).

## 1. Servidor Linux com domínio (recomendado)
```bash
unzip qxmind-install-package.zip && cd qxmind
sudo ./install.sh --domain selos.suaempresa.com.br --email ti@suaempresa.com.br --nginx --tls --firewall
```
O script: confere a integridade do pacote (SHA256SUMS) · cria o usuário `m3d` sem privilégios · copia o programa para `/opt/qxmind` e cria `/var/lib/qxmind` (dados, 0750) · instala o que faltar (ffmpeg, NumPy, OpenCV) · cria o **serviço systemd endurecido** · configura o **nginx** (envios grandes e vídeos com Range) e o **HTTPS** (Let's Encrypt) · inicia · roda o certificado e mostra o **endereço e o código de instalação**.

**Primeiro acesso:** abra o endereço, digite o código, siga o assistente (análise de recursos → dependências → configuração sugerida → administrador). Ao final aparece o **Certificado**; ele fica em *Sistema* e em `data/INSTALL_REPORT.json`.

## 2. Instalação sem navegador (provisionamento)
```bash
cat > admin.json <<'J'
{"admin_name":"Administrador","admin_email":"ti@suaempresa.com.br","admin_password":"uma-senha-forte-de-10+","base_url":"https://selos.suaempresa.com.br","auto_deps":true}
J
sudo ./install.sh --domain selos.suaempresa.com.br --email ti@suaempresa.com.br --nginx --tls --unattended-file admin.json
```
O sistema instala sozinho no primeiro start e **apaga o arquivo com a senha**. Em contêiner, use as variáveis `VSI_ADMIN_EMAIL`, `VSI_ADMIN_PASSWORD`, `VSI_BASE_URL`, `VSI_SITE_NAME`, `VSI_AUTO_DEPS=1`.

## 3. Só para testar / sem root
```bash
./install.sh --no-systemd          # ~/qxmind, dados em ~/qxmind-data, porta 8080
```

## 4. Docker
```bash
docker compose up -d      # http://localhost:8080  (preencha VSI_ADMIN_* no docker-compose.yml para instalar sozinho)
```

## 5. Windows
`powershell -ExecutionPolicy Bypass -File install.ps1` (tarefa agendada na inicialização; **não foi testado** neste pacote).

## Integrações: IA, e-mail e videochamada (com contingência)

| Função | Principal → reserva | Se tudo falhar |
|---|---|---|
| **IA** (resumos, cards, assistente de estudo) | Gemini → OpenAI → Pollinations → Claude (várias chaves por provedor; `AI_ORDER` muda a ordem) | mensagem clara; o resto da plataforma continua |
| **E-mail** (avisos, convites, lembretes) | SMTP principal → SMTP de reserva → fila com novas tentativas (1 min, 5 min, 30 min, 2 h, 12 h) | cópia em `data/outbox/*.eml`; a notificação continua **dentro da plataforma** |
| **Videochamada** (eventos, cirurgias ao vivo) | Agora.io (token gerado no servidor) → Jitsi (se a Agora falhar no servidor **ou no navegador**) | link do evento e chat continuam |

**Como informar as credenciais (escolha uma):**
1. Painel: *Integrações* (administrador) — formulário (campos secretos mostram só máscara), botão **Testar**, e área para **colar um .env**.
2. Na instalação: `sudo ./install.sh … --env-file meu.env` (modelo: `integrations.env.example`) — importa para o cofre e **apaga** o .env.
3. Depois: `python3 vsi_server.py --import-env meu.env --data /var/lib/qxmind`.
4. Variáveis de ambiente do serviço (têm prioridade) — recomendado em contêineres.

**Testar de verdade:** `python3 vsi_server.py --test-integrations --data …` (ou o botão no painel) chama cada provedor com uma pergunta mínima e mostra ✓/✗/– (sem imprimir chaves). O teste de vídeo confere o token da Agora localmente; a aceitação final acontece ao entrar na sala.

**Segurança das credenciais:** ficam em `data/secrets.json` (0600), fora do navegador e dos logs (mensagens de erro são “limpas”); entram no backup (`*.secrets.json`, 0600) para a restauração ser completa. **Chaves coladas em chats, e-mails ou repositórios devem ser revogadas e trocadas.** Câmera e microfone exigem **HTTPS** (ou localhost); a política de permissões do servidor só os libera para a plataforma e para o domínio do Jitsi.

## Rede social (comunidade, materiais, eventos, painel de estudo)

Na galeria (`/static/learn.html`), com login do servidor: **Comunidade** (dúvidas, solicitações, compartilhamentos, avisos; resposta aceita; denúncias), **Pessoas** (perfis, conexões, bloqueio, visibilidade), **Materiais** (envio, download com Range, salvar, pedir a um colega), **Eventos** (treinamentos, webinars, conferências, discussões e **cirurgias ao vivo** com consentimento e aviso de privacidade; inscrição com aprovação, lista de espera, convites, palestrantes, chat/perguntas, frequência, lembretes de 24 h e 1 h) e **Meu painel** (anotações ligadas ao vídeo e ao instante, cards de estudo com repetição espaçada, materiais salvos, favoritos e histórico, solicitações, dúvidas, rede, eventos, notificações). O sino mostra notificações internas; o e-mail é opcional por tipo (preferências do perfil).
Permissões (no servidor): quem organiza eventos é professor/autor/administrador (papel definido em *Usuários → Papel na galeria*); materiais e publicações respeitam *plataforma / conexões / privado*; só o dono ou o administrador altera ou apaga; o administrador modera em *Moderação*.
Limites de ritmo por usuário, extensões de arquivo permitidas (sem .exe/.html/.svg/.js) e envio com limite configurável (`material_max_mb`, padrão 100 MB).

## Depois da instalação
| Tarefa | Como |
|---|---|
| Estado + certificado | `sudo ./install.sh --status` ou `python3 vsi_server.py --doctor --full --data /var/lib/qxmind` |
| Reverificar pelo painel | *Sistema → Verificação rápida / completa* |
| Backup | automático diário em `data/backups` (14 cópias: banco + chave dos selos) · manual: *Sistema → Fazer backup agora* ou `python3 vsi_server.py --backup PASTA` · externo: `--backup-timer` |
| **Restaurar** | `systemctl stop qxmind` → copiar `vsi-AAAAMMDD-HHMMSS.db` para `data/vsi.db` e `.config.json` para `data/config.json` → `systemctl start qxmind` → `--doctor` |
| Instalar/atualizar dependências | *Sistema → Instalar o que falta* ou `python3 vsi_server.py --install-deps` |
| Esqueci a senha do admin | `python3 vsi_server.py --reset-admin EMAIL --data …` |
| Desinstalar | `sudo ./install.sh --uninstall` (`--purge` apaga programa e **dados**) |

## O que o certificado verifica
**Sistema** Python, relógio, usuário sem privilégios, disco · **Dados** escrita no SQLite, integridade, esquema completo, administrador ativo, código de instalação descartado, permissões privadas, **backup + restauração de teste** · **Segurança** chave secreta, hash de senha (ida e volta), cookie HttpOnly/SameSite/Secure, cabeçalhos HTTP (CSP, nosniff, anti-frame), IP real atrás do proxy (cabeçalho forjado é ignorado), HTTPS, senha provisória do root · **Motor** ffmpeg, ffprobe, NumPy, OpenCV e **um selo de verdade gravado em H.264 e lido de volta** · **Serviço** pedidos reais ao próprio servidor, arquivos do app/PWA, trabalhadores e rotinas, fila, métricas, backup diário · **Galeria** banco, pasta de vídeos, login exigido.
Status: ✓ ok · ! atenção (funciona; veja a ação sugerida) · ✗ falha (corrigir antes de usar) · – não aplicável. **Certificado = nenhuma falha.**

## Limites desta versão do pacote
Testado aqui: `install.sh` sem root (cópia, dependências, primeira execução automática, certificado, status, desinstalação), geração dos arquivos de serviço/nginx/Caddy/timer, integridade do pacote.
**Não testado** (precisa de um servidor real, com internet e credenciais): chamadas reais às APIs de IA, ao SMTP/IMAP da Hostinger e à Agora.io/Jitsi (os testes usam servidores falsos locais); tudo que exige root: criação do usuário e do serviço systemd, nginx/certbot (HTTPS), ufw, Docker build, `install.ps1` no Windows.
