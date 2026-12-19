# QXMind — app Android e iOS (Capacitor)

Dois modos:

* **Local (padrão)**: a galeria roda dentro do app, funciona **offline** e guarda os dados no aparelho (`www/index.html`).
* **Conectado**: o app abre o seu servidor QXMind (usuários, selos de verdade, verificação pública, processamento de vídeo):
  ```bash
  npm run use-server -- https://selos.suaempresa.com.br     # ou --bundled para voltar ao modo local
  ```

## Passo a passo
```bash
cd mobile
npm install
npm run assets            # gera ícones e telas de abertura a partir de resources/
npm run add:android       # e/ou: npm run add:ios   (iOS: somente em Mac com Xcode)
npm run sync
npm run android           # abre o Android Studio → Run / Build > Generate Signed Bundle (.aab)
npm run ios               # abre o Xcode → Product > Archive
```
Depois de mudar o modo ou os arquivos de `www/`, rode `npm run sync` de novo.

## Ajustes por plataforma
* **Android** — `android/app/src/main/AndroidManifest.xml`: o ditado e a gravação usam microfone; adicione  
  `<uses-permission android:name="android.permission.RECORD_AUDIO" />` e `<uses-permission android:name="android.permission.MODIFY_AUDIO_SETTINGS" />`.  
  Para servidor em HTTP na rede local, `use-server` já habilita `cleartext`; em produção use HTTPS.
* **iOS** — `Info.plist`: inclua `NSMicrophoneUsageDescription` (“Usado para ditar legendas e descrições”). HLS (.m3u8) funciona nativamente.
* O botão **Voltar** do Android, a barra de status e a tela de abertura são tratados por `www/native.js`.
* Envio de vídeos usa o seletor de arquivos do sistema; vídeos grandes são lidos em partes e nunca saem do aparelho no modo local.

Testes: `npm test`.
