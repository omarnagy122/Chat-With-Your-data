/* Settings: language, theme, the account line and sign-out. The backend has no profile endpoints,
   so the only account fact the app can show is the address kept from sign-in. */
(function () {
  'use strict';

  if (!window.app.requireSession()) return;

  var app = window.app;
  var t = window.i18n.t;

  var langSeg = document.getElementById('lang-seg');
  var themeSeg = document.getElementById('theme-seg');
  var emailNode = document.getElementById('account-email');
  var leftNode = document.getElementById('session-left');
  var signout = document.getElementById('signout');

  function savedTheme() {
    try { return window.localStorage.getItem('cwyd.theme') || 'system'; } catch (e) { return 'system'; }
  }

  function paint() {
    var lang = window.i18n.lang;
    Array.prototype.forEach.call(langSeg.children, function (button) {
      button.classList.toggle('on', button.getAttribute('data-value') === lang);
    });
    var theme = savedTheme();
    Array.prototype.forEach.call(themeSeg.children, function (button) {
      button.classList.toggle('on', button.getAttribute('data-value') === theme);
    });

    var email = window.api.getEmail();
    emailNode.textContent = email || t('emailUnknown');
    emailNode.title = email || '';

    var left = window.api.accessTokenSecondsLeft();
    leftNode.textContent = left === null ? '' : t('accessExpires', { m: Math.max(1, Math.round(left / 60)) });
  }

  langSeg.addEventListener('click', function (event) {
    var button = event.target.closest('button[data-value]');
    if (!button) return;
    window.theme.setLang(button.getAttribute('data-value'));
    app.shell({ active: 'settings' });
    paint();
  });

  themeSeg.addEventListener('click', function (event) {
    var button = event.target.closest('button[data-value]');
    if (!button) return;
    window.theme.setTheme(button.getAttribute('data-value'));
    paint();
  });

  signout.addEventListener('click', async function () {
    signout.disabled = true;
    var pair = window.api.tokens();
    try {
      if (pair && pair.refresh_token) await window.api.logout(pair.refresh_token);
    } catch (err) {
      /* The refresh token may already be dead; clearing this device is what matters. */
    }
    window.api.clearTokens();
    window.location.replace('signin.html');
  });

  app.shell({ active: 'settings' });
  paint();
  setInterval(paint, 30000);
})();
