# Aplicativos desktop e mobile

A mesma plataforma (galeria **QXMind** + sistema de **selos QXMind**) em três formatos:

| Formato | O que é | Como obter |
|---|---|---|
| **Web / PWA** | Abre no navegador de qualquer aparelho e **pode ser instalado** (Chrome/Edge/Safari: “Instalar app” / “Adicionar à Tela de Início”), com ícone, tela cheia e casca offline. Já incluído no servidor. | Nada a instalar: abra o endereço do servidor. |
| **Desktop** (`desktop/`) | Programa para Windows, macOS e Linux (Electron). Abre a galeria e o painel do servidor; opcionalmente inicia o próprio servidor local. | `cd desktop && npm install && npm run dist` |
| **Mobile** (`mobile/`) | App Android e iOS (Capacitor), em modo **local/offline** (dados no aparelho) ou **conectado** ao servidor. | `cd mobile && npm install && npm run add:android` … |

A interface se adapta sozinha: **celular** (barra de navegação inferior, menu em gaveta, player fixo no topo, botões de 44 px, gesto de pinça no fluxograma 3D) e
**computador** (atalhos de teclado — tecle `?` —, modo cinema, imagem em imagem).

> Os instaladores (.exe, .dmg, .AppImage, .apk/.aab, .ipa) **precisam ser gerados na sua máquina**: dependem de Node.js, do SDK de cada plataforma e, no iOS, de um Mac com Xcode e conta Apple Developer.
> O que está aqui são os projetos prontos e testados na parte lógica; não foi possível compilar os pacotes finais neste ambiente.
