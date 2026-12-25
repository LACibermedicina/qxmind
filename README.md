# QXMind

![QXMind](brand/qxmind-logo-claro.png)

Plataforma de educação cirúrgica em vídeo: galeria com selo de autenticidade, comunidade, eventos ao vivo, mapa de complicações, simulador e conquistas validadas.

## Implantação no VPS (Ubuntu/Debian)

1. No DNS de `m3d.pro`, crie um registro **A**: nome `qxmind`, valor `159.223.22.82`.
2. No servidor:

```bash
git clone https://github.com/LACibermedicina/qxmind && cd qxmind
./deploy-vps.sh --check                      # diagnóstico, não altera nada
sudo ./deploy-vps.sh --email voce@exemplo.com
sudo cat /root/qxmind-acesso.txt             # endereço, e-mail e senha do administrador
```

O script detecta quem usa as portas 80/443 (nginx, Apache ou Caddy), escolhe uma porta interna livre, cria **somente** arquivos do QXMind, emite o HTTPS e ativa a atualização pelo painel. Pode ser rodado de novo a qualquer momento. Credenciais de IA, e-mail e vídeo: cadastre em *Painel → Integrações* ou passe `--env-file chaves.env` (o arquivo é apagado depois). **Nunca** suba chaves para este repositório: ele é público.

## Atualizações

*Painel → Sistema → Atualizações* mostra o que há de novo na branch `main` e instala com um clique. O app só registra o pedido; um serviço do sistema confere o `SHA256SUMS`, faz backup do banco, troca a versão e **volta sozinho** para a anterior se a nova não responder. Para publicar uma versão: altere o código, aumente `VERSION` em `vsi_server.py`, rode `python3 run_tests.py` e `python3 make_package.py` (regenera o `SHA256SUMS`) e envie para a `main`. Quem pode enviar para a `main` controla o que roda no servidor: use verificação em duas etapas e proteja a branch.

## Entrar com Apple e Google

Em *Painel → Integrações → Login social*, cole as credenciais. Os endereços de retorno aparecem na própria tela:
`https://SEU_DOMINIO/api/auth/oauth/google/callback` e `https://SEU_DOMINIO/api/auth/oauth/apple/callback`.

- **Google** (console.cloud.google.com → APIs e serviços → Credenciais → *ID do cliente OAuth*, tipo *Aplicativo da Web*): copie *Client ID* e *Client secret* e cadastre o endereço de retorno em *URIs de redirecionamento autorizados*.
- **Apple** (developer.apple.com, conta paga): crie um *Services ID* com *Sign in with Apple* (domínio e *Return URL* acima) e uma *Key* com *Sign in with Apple*; informe Services ID, Team ID, Key ID e cole o arquivo `.p8` inteiro.
- **Firebase** (alternativa que reúne vários provedores): no console do Firebase ative os provedores em *Authentication → Sign-in method*, inclua o seu domínio em *Authentication → Settings → Authorized domains* e preencha `FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_PROJECT_ID`, `FIREBASE_APP_ID` (configuração do app da Web) e, se quiser, `FIREBASE_PROVIDERS` (`google,apple,microsoft,github`). Com o Firebase preenchido, os botões usam o Firebase; o servidor confere a assinatura do token (RS256, chaves públicas do Google) e o projeto. O SDK vem junto, em `static/vendor/firebase`.
- **Tela de entrada**: botões *Continuar com Google / Microsoft / Apple*, depois *ou* e o e-mail primeiro (a senha vem no passo seguinte). Com SMTP configurado aparece *Receber link de acesso por e-mail*: o link vale 15 minutos e uma vez, e só entra depois de um clique de confirmação (robôs que abrem links em e-mails não o gastam). Para mostrar os ícones das marcas, coloque os SVGs oficiais em `static/brand/sso/` (`google.svg`, `microsoft.svg`, `apple.svg`).
- Quem entra sem conta ganha uma conta comum (`OAUTH_SIGNUP=auto`); use `existing` para aceitar só contas já cadastradas. Uma conta existente é usada quando o provedor confirma o mesmo e-mail.

Esqueceu a senha do administrador? No servidor: `cd /opt/qxmind && runuser -u qxmind -- python3 vsi_server.py --data /var/lib/qxmind --reset-admin SEU_EMAIL`.

## Conquistas

Cada ponto e medalha tem um descritivo e um validador, calculados no servidor (`vsi_game.py`):

| Validador | Exemplos | Pontos |
|---|---|---|
| Professor (rubrica de 3 critérios) | 5 competências: planejamento, anatomia, complicações, comunicação, registro | 150 |
| Sistema | vídeo com selo conferido, evento realizado, presença de 10 min, dia de estudo | 80 · 60 · 30 · 5 |
| Colegas | resposta aceita, pedido de material atendido | 40 · 25 |
| Estudo (com teto) | simulador ≥ 70%, mapa, vídeo, cards | 30 · 15 · 10 · 10 |

Os pontos saem se o fato deixar de existir, o administrador ajusta os valores na própria tela, e cada pessoa pode sair do ranking. Não são certificação profissional.

---


Sistema multiusuário para emitir, gerenciar e verificar **selos de autenticidade em vídeo**.
Servidor em Python (somente biblioteca padrão) + banco **SQLite** + interface web.
O processamento de vídeo (esteganografia DCT + selo visível + manifesto assinado) usa OpenCV/NumPy/ffmpeg.

## Novidades da versão 1.1

* **Aviso médico corrigido**: marcar a caixa libera o vídeo; *Voltar* e todos os botões sobre vídeo têm contraste alto; tela cheia mostra os controles.
* **Ícones, avatares e ilustrações 3D low-poly animados**, desenhados no próprio aparelho (`qxmind_src/poly.js`), sem internet nem IA. Cada pessoa tem um avatar estável, editável (cores, cabelo, acessórios, cores tiradas de uma foto que não sai do aparelho) ou ilustrado por IA.
* **Caderno em caixas**: anotações e cards abertos sobre qualquer tela, arrastáveis, minimizáveis para a barra do topo, com gravação automática. *Criar card* usa a IA e, sem ela, monta o card a partir do texto.
* **Mapa de complicações**: mapa mental radial com cartas numeradas; arrastar e soltar para ligar, reordenar, trazer do baralho ou devolver; relações extras; 2D e 3D. O fluxograma de vídeos também alterna 3D/2D (em 2D, soltar um vídeo sobre outro cria a relação).
* **Guia ilustrada** ao lado de cada passo de resgate (apoio visual, não é anatomia).
* **Notificações** com Novas/Histórico, etiquetas por tipo, busca e resposta a pedidos de material no próprio aviso.
* **Comunidade** por ícones, dúvidas em mosaico com respostas na mesma tela, **materiais com prévia ao lado** (PDF, imagem, texto, planilha, slides), **eventos ilustrados** (imagem enviada → logomarca da página indicada → IA, se pedida → ícone 3D) e **painel translúcido** da rede com quem está online (só conexões aceitas veem).
* **Favoritar e adicionar à playlist** direto na miniatura, sem reiniciar o vídeo.
* **Transcrição automática do áudio** no envio (Gemini → OpenAI), somente com autorização de quem envia; as falas preenchem etapas e metadados. Rascunhos não publicados são apagados em 48 h.

Atualizar da 1.0: rode o `install.sh` da nova versão (ou substitua os arquivos e reinicie); o banco é migrado sozinho.

## Instalação rápida (copiar para o servidor e abrir no navegador)

```bash
# 1) copie a pasta para o servidor
scp -r vsi_platform usuario@servidor:/opt/

# 2) (opcional, para processar vídeos) dependências
sudo apt install -y python3 python3-venv ffmpeg
cd /opt/vsi_platform && python3 -m venv venv && ./venv/bin/pip install -r requirements.txt

# 3) inicie
./venv/bin/python vsi_server.py --host 0.0.0.0 --port 8080
```

O terminal mostra o **CÓDIGO DE INSTALAÇÃO** (também em `data/INSTALL_CODE.txt`).
Abra `http://SERVIDOR:8080` → o **autoinstalador**:
1. verifica o ambiente (Python, SQLite, permissões, espaço, ffmpeg/OpenCV/NumPy);
2. pede o código, o nome do sistema, a URL pública e cria a **conta administradora**;
3. cria o banco `data/vsi.db`, a chave secreta e desativa o instalador.

Sem `ffmpeg`/OpenCV/NumPy o sistema funciona (usuários, convites, registro, auditoria), mas **não** processa vídeos
nem lê selos em arquivos. Instale depois e reinicie.

## Superusuário root provisório (opcional)

No instalador, marque **“Criar também o superusuário padrão root”**. Ele nasce com o usuário `root` e a senha provisória `root123456`
(login por “E-mail ou usuário”). Travas de segurança:

* a **troca da senha é obrigatória** no primeiro login (nada mais funciona antes disso; mínimo de 10 caracteres);
* enquanto a senha for a provisória, o `root` **só entra pela rede local** (127.0.0.1, 10.x, 172.16–31.x, 192.168.x). Tentativas de fora são bloqueadas e registradas na auditoria;
* atrás do nginx o IP real vem de `X-Forwarded-For` (o exemplo `nginx.conf.example` já configura isso).

Não deixe uma instalação pública com a senha provisória sem trocar. Esqueceu a senha de um administrador?
`python3 vsi_server.py --data data --reset-admin EMAIL_OU_USUARIO` (pede a nova senha; útil também para o `root`).

## Galeria QXMind no servidor (equipe)

Quando aberta pelo servidor (`/static/learn.html`), a galeria **usa as contas e o banco do servidor** (SQLite) em vez do navegador:
* **Login único**: a mesma conta do painel de selos. O administrador define o **papel de cada pessoa na galeria** em *Usuários → Papel na galeria* (administrador, autor, professor, residente, interno, outro).
* **Dados compartilhados** (vídeos publicados, etapas, comentários, relações do fluxograma, selos, configurações, complicações e níveis) ficam no servidor; **dados pessoais** (favoritos, histórico, progresso, listas, consentimento, simulador) ficam isolados por usuário.
* **Permissões verificadas no servidor** a cada alteração: só autor/professor/administrador publicam e editam o fluxograma; só o dono ou o administrador altera/exclui um vídeo; qualquer pessoa comenta, curte e responde (identidade vem da sessão, nunca do navegador); só o administrador revoga selos e muda configurações.
* **Vídeos enviados** ficam em `data/uploads/learn/` com streaming por HTTP Range; o servidor calcula o SHA-256 do arquivo guardado e o selo é associado a esse hash.
* Fora do servidor (arquivo local ou pré-visualização) a galeria continua funcionando sozinha, com dados no navegador.
* Na primeira abertura, um **administrador** precisa entrar uma vez para inicializar os dados padrão (vídeos de demonstração, base de complicações, níveis).

## Certificação automática

`python3 run_tests.py` executa tudo (auditoria estática, instalador, API, web ponta a ponta, galeria, apps) e resume. Veja `CERTIFICACAO.md` para o que foi e o que **não** foi verificado.

## Rede social e integrações

Comunidade, pessoas, materiais, eventos com videochamada (Agora.io, reserva Jitsi), painel de estudo (anotações, cards, histórico) e notificações — dentro da galeria, com o login do servidor. IA com contingência **Gemini → OpenAI → Pollinations → Claude**, e-mail com servidor reserva e fila, tudo configurado em *Integrações* (painel do administrador), por `--env-file` na instalação ou `--import-env`. **Credenciais nunca vêm embutidas** e nunca voltam ao navegador (só máscaras). Veja `INSTALL.md` e `integrations.env.example`.

## Pacote de instalação e primeira execução

`python3 make_package.py` gera `qxmind-install-package.zip` (com `SHA256SUMS`). No servidor: `sudo ./install.sh --domain SEU.DOMINIO --email VOCE@EMAIL --nginx --tls` — cria o usuário do serviço, instala as dependências, configura systemd endurecido, nginx e HTTPS, inicia e **roda o certificado de prontidão**; no primeiro acesso pelo navegador o assistente conclui a instalação. Também há instalação sem navegador (`--unattended-file`, variáveis `VSI_ADMIN_*`), Docker e Windows. Tudo em **`INSTALL.md`**.
O certificado (`--doctor`, aba *Sistema* e `data/INSTALL_REPORT.json`) **executa** cada função do servidor: banco, backup + restauração, senhas, cookies, cabeçalhos, IP atrás de proxy, um selo de verdade gravado e lido de volta, serviço, galeria.

## Instalador inteligente (análise de recursos e dependências)

Ao abrir o servidor pela primeira vez, o instalador do navegador:
1. pede o **código de instalação** (terminal / `data/INSTALL_CODE.txt`) — sem ele nada é analisado nem instalado;
2. **analisa o servidor**: sistema e arquitetura, CPU, RAM, disco, Python/pip, root ou sudo, gerenciador de pacotes, internet (PyPI e download do ffmpeg) e porta;
3. mostra o estado de **ffmpeg/ffprobe, NumPy e OpenCV** e, para o que faltar, os **métodos viáveis** (com o motivo quando um não é possível) — pacote do sistema se houver root/sudo, ou instalação **sem root** dentro de `data/deps` (pip em pasta local; binário estático oficial do ffmpeg com conferência de MD5);
4. **instala o que falta** em segundo plano, com log em tempo real, e reavalia tudo (sem reiniciar o servidor);
5. sugere a **configuração conforme os recursos** (conversões em paralelo, verificações simultâneas, limite de envio, tempo limite, retenção de métricas), que você pode editar;
6. cria o banco, a chave secreta e a conta administradora.

Se algo não puder ser instalado (sem internet nem root), o sistema funciona em **modo reduzido** — usuários, convites, registro e auditoria — e informa claramente o que falta. O `ffprobe` é opcional: sem ele o sistema lê as informações do vídeo pelo ffmpeg.
Depois da instalação, a aba **Sistema** (administrador) repete a análise, instala/atualiza dependências (`pip --upgrade`) e reaplica a configuração recomendada. Só são executados comandos de uma lista fixa; nada digitado pelo usuário vira comando.
Para ambientes sem acesso à internet pública: `VSI_FFMPEG_BASE` (espelho do ffmpeg) e `VSI_PIP_ARGS` (ex.: `--index-url https://espelho/simple` ou `--no-index --find-links /pasta/wheels`).

## App instalável, desktop e mobile

O servidor já entrega um **PWA** (manifest, ícones, service worker com a casca offline; a API nunca vai para cache): em Chrome/Edge/Safari use “Instalar app”/“Adicionar à Tela de Início”.
Projetos prontos para **Windows/macOS/Linux** (Electron) e **Android/iOS** (Capacitor) estão em `apps/` — veja `apps/README.md`.
Streaming de CDN (HLS/DASH): o administrador autoriza as origens em *Configurações* (`media_origins`), e a CSP passa a incluí-las.

## Produção (recomendado)

* Rode atrás de **HTTPS** (nginx: `nginx.conf.example`) e marque "cookies seguros" no instalador/Configurações.
* Serviço systemd: `vsi-platform.service` (ajuste caminhos/usuário). `--data /var/lib/vsi` guarda tudo fora do código.
* **Backup**: copie a pasta `data/` (ou use *Configurações → Baixar backup do banco*). Contém o banco, `config.json` (chave secreta) e os vídeos.
* Atualizar: substitua os arquivos do programa e reinicie; o banco e `data/` permanecem.

## Acompanhamento do processamento

Cada selo mostra **barra de progresso em %** e a **etapa atual** (na fila, verificando o vídeo, aplicando o selo quadro a quadro, gravando o áudio,
assinando o manifesto). O envio mostra MB enviados e %. Se algo falhar, o selo vira **FALHOU** com o motivo e o botão *Reprocessar*; um tempo limite
(`job_timeout_min`, padrão 120 min em `data/config.json`) impede que algo fique preso em "processando". Vídeos que o OpenCV não abre direto
(HEVC de celular, VP9 etc.) são convertidos automaticamente para H.264 antes de receber o selo. Arquivos que não são vídeo são recusados no envio.

## Relatório gerencial (aba “Relatório”, só Autorizador/Admin)

Dashboard em formato de relatório (imprime/salva em PDF, exporta CSV e JSON) com período de 24 h a 90 dias:

1. **Resumo executivo** — selos criados, verificações/dia, downloads, tempo médio e p95 de conversão, fila, falhas, usuários ativos, horas de uso, disponibilidade, tempos de resposta e erros.
2. **Demanda** — verificações e criações por dia e **mapas de calor dia da semana × hora** com os horários de pico.
3. **Conversão** — tempo médio/mediana/p95, espera na fila, velocidade (× tempo real), minutos de vídeo selados e tempo por modo de proteção.
4. **Downloads** e 5. **Selos mais verificados** (frequência, % do total, por semana, alterados, resposta média).
6. **Usuários** — tempo de uso (tempo com a aba aberta e ativa), dias ativos, acessos, selos e downloads por usuário.
7. **Desempenho** — p50/p95 por hora do dia e por rota, requisições por hora, picos por minuto, erros 4xx/5xx.
8. **Disponibilidade e recursos** — % de disponibilidade, quedas e reinícios, CPU, memória, fila, disco e projeção de dias até encher.
9. **Recomendações de infraestrutura** — avaliação automática (adequado / atenção / ampliar) e capacidade atual.

Como é medido: cada requisição da API grava tempo de resposta e rota; o servidor registra um **batimento de saúde por minuto**
(carga, memória, disco, fila) — lacunas viram “quedas”; o navegador envia um batimento a cada 30 s enquanto a aba está ativa (tempo de uso).
`GET /api/health` é público, para monitoramento externo (UptimeRobot etc.). Dados de métricas são mantidos por 90 dias
(`metrics_retention_days`). Para escalar: `workers` (conversões em paralelo, também `--workers N`) e `verify_slots`
(verificações simultâneas) em `data/config.json`/Configurações, com reinício do serviço.

## Galeria educacional QXMind (`/static/learn.html`)

Plataforma de educação cirúrgica (demonstração com **neurocirurgia**) integrada ao sistema de selos: galeria por **áreas e tipos de vídeo**,
filtros (técnica, autor, tag, complexidade, selo presente/ausente/revogado, público/privado), **verificação de selo** de cada vídeo e de arquivos,
opção de **adicionar selo no envio**, visibilidade público/privado, playlists, favoritos, histórico e progresso, seguir autores,
comentários ancorados no tempo, **etapas** com dicas e alertas, **overlays in situ** (demonstração), **fluxograma 3D** interativo de vídeos relacionados
(editável, com trilha adaptativa e exportação para Neo4j/Cypher), **modo interativo** com pontos de decisão e desfechos ramificados,
**simulador de complicações**, **protocolos** gerados de texto descritivo com badges de complexidade, cortes não destrutivos, vídeos descritivos
(texto/ditado → legendas), busca semântica, “pergunte ao vídeo” e resumos (IA local, sem enviar dados), perfis (Administrador, Autor médico, Professor,
Residente, Interno, Outros), sessão JWT de 7 dias guardada criptografada, aviso médico com desfoque, PT/EN/ES e tema claro/escuro.

Nesta versão a biblioteca roda no navegador (localStorage/IndexedDB); a conversão automática de áudio em texto, a segmentação SAM-Med e o Neo4j/Gemini
são pontos de integração do servidor. O servidor já entrega vídeos com **HTTP Range** (`/api/stamps/<id>/download?inline=1`).

### Envio de vídeos com detalhamento automático (QXMind)

Ao escolher o vídeo (e, se existir, o arquivo de legendas **.srt / .vtt / .json do Whisper / .txt**), a análise roda sozinha e leva direto à revisão:
duração, resolução, miniatura e SHA-256; **verificação de selo já existente** (registro por hash, chave QR `VSI1:` nos metadados e verificador do servidor);
etapas cirúrgicas detectadas pelas falas (posicionamento, incisão, craniotomia, dura, dissecção, tratamento/ressecção, verificação, fechamento),
com dicas, alertas e overlays sugeridos; e metadados inferidos (subárea, tipo de vídeo, procedimento, técnica, tags, complicações da base e complexidade),
cada um com indicação de confiança. O usuário só revisa, confirma os três itens de conformidade e publica. Com selo já existente o sistema **vincula**
(não emite outro); selo revogado não pode ser vinculado; depois de publicar, o hash do arquivo armazenado é **conferido** contra o registro do selo.
O sistema lê legendas já processadas (SRT, VTT, Whisper) e, com uma chave do Gemini ou da OpenAI, também pode transcrever o áudio (só com autorização de quem envia).

### Acessibilidade

Texto de botões, etiquetas e selos com contraste mínimo de 4,5:1 (WCAG AA): cores de selos e níveis recebem texto preto/branco calculado automaticamente
(garantia de ≥ 4,58:1 para qualquer cor), tema escuro com cores próprias e foco visível por teclado.

## Perfis

| Perfil | Pode |
|---|---|
| Visitante (sem login) | Verificar um vídeo: selo **presente/ausente**, **íntegro/alterado**, **válido/revogado**. Dados do autor ficam trancados. |
| Solicitante / Autor | Enviar vídeos, escolher o modelo e as transformações suportadas, acompanhar e **baixar o vídeo com selo**. Vê só os próprios selos. |
| Autorizador / Admin | Tudo acima + aprovar/rejeitar, **revogar/restaurar**, ver manifesto assinado, **destrancar a chave QR**, estatísticas, usuários, convites e pedidos de acesso, modelos de selo, auditoria, configurações e backup. |

Cadastro: só com **token de convite** (gerado por um administrador) ou após **pedido de acesso** aprovado.

## Como o selo funciona

* O original **nunca é alterado**: o selo vai numa cópia nova (`*_selo.mp4`) com o áudio original.
* Camadas: SHA-256 + data, **esteganografia DCT** invisível (chave secreta do servidor), selo visível no canto
  inferior esquerdo e **manifesto assinado** (HMAC-SHA256). Opcional: chave QR nos metadados do MP4 (só Admin).
* O solicitante escolhe **na hora de emitir** o que o selo deve suportar: *conversão/recompressão*, *+ redimensionamento*
  ou *+ corte* (deslocamento múltiplo de 8 px). Transformações não previstas **não mantêm** o selo invisível.
* A verificação pública reconhece o selo mesmo em cópia convertida/recompactada (marcando "ALTERADO"), sem expor dados.

## Segurança

Senhas com scrypt · sessão em cookie HttpOnly + token CSRF · bloqueio após 5 tentativas · limite de taxa
(login, token, verificação) · CSP e cabeçalhos de segurança · verificação de Origin · uploads com nome aleatório e limite
de tamanho · convites guardados só como hash · auditoria de eventos. O instalador exige o código do terminal e se desativa após o uso.

## API (resumo)

`GET /api/public/info` · `POST /api/public/verify` (corpo = vídeo, ou JSON `{"sha256":…}`) · `GET /api/public/stamp/<id>` ·
`POST /api/auth/login|logout|token|register|request|password` · `GET/POST /api/stamps…` · `/api/badges` · `/api/stats` ·
`/api/admin/{users,invites,requests,events,settings,backup,unlock}`.

## Testes

`python3 test_api.py` sobe um servidor temporário e roda ~100 verificações (e `python3 test_env.py` testa o analisador/instalador de dependências) de ponta a ponta (instalação, permissões,
upload, processamento, verificação pública, revogação, backup).

## Arquivos

`vsi_server.py` servidor + instalador + API · `vsi_env.py` análise de recursos e instalação de dependências · `apps/` desktop e mobile · `static/` interface (inclui PWA) · `vsi_stego.py` motor de selos · `vsi_convert.py` conversor WebM→MP4
com proveniência (uso em linha de comando) · `test_api.py` testes.
