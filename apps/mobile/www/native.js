/* Integração com o app nativo (Capacitor): barra de status, botão voltar do Android e tela de abertura. */
(function () {
  'use strict';
  var C = window.Capacitor;
  if (!C || !C.isNativePlatform || !C.isNativePlatform()) return;
  var P = C.Plugins || {};
  try { if (P.StatusBar) { P.StatusBar.setBackgroundColor && P.StatusBar.setBackgroundColor({ color: '#2f7a70' }); P.StatusBar.setStyle && P.StatusBar.setStyle({ style: 'DARK' }); } } catch (e) {}
  try { if (P.SplashScreen) setTimeout(function () { P.SplashScreen.hide(); }, 300); } catch (e) {}
  try {
    if (P.App && P.App.addListener) P.App.addListener('backButton', function (ev) {
      if (document.querySelector('.modal')) { var m = document.querySelector('.modal'); m.remove(); return; }
      if (location.hash && location.hash !== '#/' && location.hash !== '#') history.back(); else if (P.App.exitApp) P.App.exitApp();
    });
  } catch (e) {}
})();
