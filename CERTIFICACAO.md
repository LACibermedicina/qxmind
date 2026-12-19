# Certificação da versão web — QXMind + QXMind

Data da verificação: 16/10/2026 · executada com `python3 run_tests.py` (versão 1.0; a 1.1 foi reexecutada em 18/12/2026, ver o fim deste arquivo).

## O que foi verificado (e como)

| Área | Como foi verificado | Resultado |
|---|---|---|
| **Instalador** (código, análise de recursos, plano de dependências, instalação sem root, configuração por recursos) | `test_env.py` (28) + trechos de `test_api.py` + simulação da tela do instalador | ✓ |
| **Instalação de dependências** | binário estático com MD5 (servidor local de teste), `pip --target` com pacote local, executor simulado, rejeição de comandos fora da lista | ✓ (rede pública **não** testada) |
| **API do servidor** (contas, convites, RBAC, CSRF, bloqueio, upload, aprovação, processamento com progresso, verificação pública por hash/DCT, revogação, QR, métricas, relatório, backup, Range, PWA, CSP) | `test_api.py` (142) com servidor real e vídeo real | ✓ |
| **Galeria no servidor** (login único, papéis, dados compartilhados e pessoais, publicação com arquivo, selo associado ao hash, comentários, fluxograma, moderação, exclusão) | `test_web_e2e.py`: o `learn.js` servido roda contra o servidor real em 4 sessões (admin, autora, estagiário, admin) | ✓ |
| **Painel de selos** (todas as telas, por perfil, com um selo realmente processado) | `tests/e2e_platform.js` contra o servidor real | ✓ |
| **Galeria — lógica e interface** (busca, QA, grafo 3D, simulador, protocolo, envio automático, etapas, selos, i18n PT/EN/ES, mobile/desktop, atalhos, contraste) | `qxmind_src/t_*.js` | ✓ |
| **Acessibilidade — contraste** | todos os pares de texto/fundo ≥ 4,5:1 (WCAG AA), incl. cores de selo arbitrárias | ✓ |
| **Segurança de transporte** | CSP sem script/handler inline nas páginas servidas; sessão HttpOnly + CSRF; permissões checadas no servidor | ✓ |
| **Pacote de instalação e primeira execução** (instalação automática sem navegador, certificado de prontidão com selo de verdade gravado e lido de volta, backup + restauração, `--doctor`, `install.sh` sem root, serviço/nginx/Caddy gerados, integridade SHA256SUMS, pacote adulterado recusado) | `test_install.py`, `test_package.py`, `tests/installer_ui.js` | ✓ |
| **Cofre de credenciais e IA com contingência** (ordem Gemini → OpenAI → Pollinations → Claude, várias chaves por provedor, disjuntor, JSON, teste de credenciais, nenhuma chave em respostas/erros) | `test_integrations.py` com provedores falsos locais | ✓ |
| **E-mail e vídeo** (SMTP principal → reserva → fila com novas tentativas → cópia em disco; IMAP; token Agora AccessToken2 gerado e conferido; reserva Jitsi) | `test_mail_video.py` com SMTP/IMAP falsos | ✓ |
| **Rede social** (perfis, conexões, bloqueio, comunidade, dúvidas com resposta aceita, denúncias, materiais com envio/Range/visibilidade, pedidos de material, anotações, cards com repetição espaçada, IA, eventos com aprovação/vaga/lista de espera/convite, sala de vídeo, cirurgia ao vivo com consentimento, chat, frequência, lembretes, notificações e e-mail) | `test_social.py` (129) + `test_social_ui.py` (36: a interface real da galeria contra o servidor real) | ✓ |
| **Apps desktop/mobile** | lógica e configuração (`apps/*/test`) | ✓ (binários **não** gerados) |

## O que NÃO foi (nem poderia ser) verificado neste ambiente

* **Outros navegadores**: a 1.1 foi exercitada e inspecionada no Chrome (computador e celular emulado). Safari, Firefox, aparelhos físicos e leitores de tela não foram testados.
* **Internet pública**: download real do ffmpeg e `pip install` de NumPy/OpenCV pela internet.
* **Serviços externos reais**: chamadas às APIs de IA (Gemini, OpenAI, Pollinations, Claude), ao SMTP/IMAP e à Agora.io/Jitsi — os testes usam servidores falsos locais; use *Integrações → Testar* ou `--test-integrations` no seu servidor. A aceitação do token pela Agora só se confirma entrando numa sala. **Câmera, microfone e a chamada de vídeo em si** não foram testados (sem navegador).
* **Outros sistemas**: execução em Python 3.8–3.10, Windows e macOS (a sintaxe é checada para 3.8, mas o programa só rodou no Python/Linux deste ambiente).
* **Carga e desempenho** com muitos usuários, vídeos longos ou 4K; **streaming HLS/DASH real** e dependência de CDN.
* **Instaladores** .exe/.dmg/.AppImage/.apk/.ipa (exigem as ferramentas de cada plataforma).
* **Implantação com root**: criação do usuário e do serviço systemd, nginx/certbot (HTTPS), ufw, `docker build` e `install.ps1` (Windows) — gerados e revisados, mas só dá para provar num servidor real.
* **Conteúdo clínico**: frequências de complicações e níveis são ilustrativos e **devem ser revisados por especialistas** antes de uso didático real.
* **Segmentação anatômica por IA**: não existe nesta versão. **Transcrição e ilustração por IA** (1.1) só foram testadas com provedores falsos locais.

## Limites conhecidos
* No servidor, o primeiro acesso à galeria deve ser de um administrador (inicializa os dados padrão).
* Arquivos > 32 MB: o navegador calcula um hash amostrado; o selo passa a usar o SHA-256 completo calculado pelo servidor.
* Alterações simultâneas no mesmo item seguem “última gravação vence” por item; itens diferentes não se sobrepõem.
* Em produção use HTTPS (cookies seguros), troque a senha provisória do root e faça backup da pasta `data/`.

## Versão 1.1 — verificação de 18/12/2026

`python3 run_tests.py`, rodado a partir do zip extraído: **26 suítes, 778 verificações, 0 falhas**. Novidades: `test_studio.py` (49: avatares, presença, prévias, imagem de eventos com proteção contra endereços internos, notificações, transcrição, migração) e `tests/browser_ui.py` (22, em Chrome real: aviso médico, contraste medido na tela, caixas, mapa com arrastar e soltar, 2D/3D, celular; é pulado se não houver Playwright/Chrome).
**Não verificado**: chamadas reais a Gemini, OpenAI, Pollinations, Claude, Agora/Jitsi e SMTP/IMAP; câmera e microfone; Safari/Firefox e aparelhos físicos; geração dos instaladores .exe/.dmg/.apk/.ipa; instalação com root, HTTPS e Docker. As figuras da guia são apoio visual e o conteúdo clínico é demonstrativo: precisa de revisão por especialistas.

## Versão 2.0 (QXMind) — verificação de 19/12/2026

Novas suítes: `test_game.py` (33) e `test_update.py` (9). A implantação (`deploy-vps.sh`) foi executada por inteiro, duas vezes seguidas, num Ubuntu 24.04 com **nginx real** e um site vizinho (que ficou intacto), com o systemd **simulado**.
**Não verificado**: o VPS 159.223.22.82 (sem acesso a partir do ambiente de desenvolvimento), emissão real do certificado HTTPS, systemd real, variantes Apache e Caddy.
