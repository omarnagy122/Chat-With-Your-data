/* Theme (light/dark/system) and language (English/Arabic RTL).

   Order of preference: the ?theme= and ?lang= URL parameters, then the last choice saved on
   this device, then the device setting. The Settings screen will own the saved choice later;
   until then the parameters are how you preview a mode. */
(function () {
  'use strict';

  var root = document.documentElement;
  var params = new URLSearchParams(window.location.search);

  function read(key) {
    try { return window.localStorage.getItem(key) || ''; } catch (e) { return ''; }
  }
  function write(key, value) {
    try { window.localStorage.setItem(key, value); } catch (e) { /* private mode */ }
  }
  function systemTheme() {
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
  function resolveTheme() {
    var fromUrl = params.get('theme');
    if (fromUrl === 'light' || fromUrl === 'dark') return fromUrl;
    var saved = read('cwyd.theme');
    if (saved === 'light' || saved === 'dark') return saved;
    if (saved === 'system') return systemTheme();
    return systemTheme();
  }
  function resolveLang() {
    var fromUrl = params.get('lang');
    if (fromUrl === 'ar' || fromUrl === 'en') return fromUrl;
    var saved = read('cwyd.lang');
    if (saved === 'ar' || saved === 'en') return saved;
    return (navigator.language || 'en').toLowerCase().indexOf('ar') === 0 ? 'ar' : 'en';
  }

  function apply() {
    var theme = resolveTheme();
    var lang = resolveLang();

    root.classList.toggle('dark', theme === 'dark');
    root.setAttribute('data-theme', theme);
    root.lang = lang;
    root.dir = lang === 'ar' ? 'rtl' : 'ltr';

    if (window.i18n) {
      window.i18n.setLang(lang);
      window.i18n.applyI18n();
    }

    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', theme === 'dark' ? '#0F1113' : '#F6F5F2');
  }

  window.theme = {
    apply: apply,
    get theme() { return root.getAttribute('data-theme'); },
    get lang() { return root.lang; },
    setTheme: function (value) { write('cwyd.theme', value); apply(); },
    setLang: function (value) { write('cwyd.lang', value); apply(); }
  };

  apply();

  /* Follow the device while the user has not picked a mode. */
  if (window.matchMedia) {
    var query = window.matchMedia('(prefers-color-scheme: dark)');
    var onChange = function () { if (!read('cwyd.theme') || read('cwyd.theme') === 'system') apply(); };
    if (query.addEventListener) query.addEventListener('change', onChange);
    else if (query.addListener) query.addListener(onChange);
  }
})();
