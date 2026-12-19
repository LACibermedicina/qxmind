# QXMind — aplicativo de computador (Electron)

## Rodar
```bash
cd desktop
npm install
npm start
```
Na primeira execução abre `http://127.0.0.1:8080/static/learn.html`. Se o servidor estiver em outro lugar, a tela **Conectar ao servidor** pede o endereço (ou use *Aplicativo → Trocar servidor…*). A escolha fica salva na pasta de dados do usuário.

### Servidor local junto com o programa
Em `config.json` (ou no `config.json` da pasta de dados do usuário) use:
```json
{ "startLocalServer": true, "serverDir": "../..", "port": 8080, "python": "python3" }
```
O programa inicia `vsi_server.py` (com dados em uma pasta do usuário) e o encerra ao sair. Requer Python 3.8+ instalado; o instalador no navegador cuida do resto (ffmpeg, OpenCV, NumPy).

## Gerar instaladores
```bash
npm run dist:win     # Windows: instalador NSIS e versão portátil  (gere no Windows, ou use Wine)
npm run dist:mac     # macOS: .dmg e .zip                           (gere em um Mac; assinar/notarizar exige conta Apple)
npm run dist:linux   # Linux: AppImage e .deb
```
Saída em `dist/`. Ícone: `build/icon.png` (1024 px).

## Segurança
Janela com `contextIsolation`, `sandbox` e sem `nodeIntegration`; só https/mailto abrem no navegador externo; navegação para outros domínios é bloqueada; apenas as permissões de microfone (ditado), tela cheia, área de transferência e notificações são concedidas.
Testes da lógica: `npm test`.
