/* Sign-up and sign-in: validate, call the API, show what the backend said, keep the tokens. */
(function () {
  'use strict';

  var page = document.body.getAttribute('data-page');
  if (page !== 'signup' && page !== 'signin') return;

  var form = document.getElementById('form');
  var emailInput = document.getElementById('email');
  var passwordInput = document.getElementById('password');
  var emailError = document.getElementById('email-error');
  var passwordError = document.getElementById('password-error');
  var banner = document.getElementById('banner');
  var bannerText = document.getElementById('banner-text');
  var submit = document.getElementById('submit');
  var submitLabel = submit.querySelector('span');
  var toggle = document.getElementById('toggle');

  var EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

  /* Where to go once the tokens are in hand: ?next= when a page sent us here, else the chat. */
  function destination() {
    var params = new URLSearchParams(window.location.search);
    var next = params.get('next') || '';
    /* Only same-folder pages, so a hand-made link cannot bounce the browser somewhere else. */
    if (/^[a-z0-9-]+\.html(\?[^#]*)?$/i.test(next)) return next;
    return 'chat.html';
  }

  /* Already signed in on this device: skip straight to where the user was going. */
  if (window.api.hasSession()) {
    window.location.replace(destination());
    return;
  }

  /* A page that lost its session sends the reason, so the user knows why they are here. The reset
     page sends `reset` once the new password is set. */
  var reason = new URLSearchParams(window.location.search).get('reason');
  if (reason === 'expired' && banner) {
    bannerText.textContent = window.i18n.t('sessionEnded');
    banner.hidden = false;
  } else if (reason === 'reset' && banner) {
    bannerText.textContent = window.i18n.t('resetDone');
    banner.hidden = false;
  }

  toggle.addEventListener('click', function () {
    var showing = passwordInput.type === 'text';
    passwordInput.type = showing ? 'password' : 'text';
    toggle.setAttribute('aria-pressed', showing ? 'false' : 'true');
    toggle.setAttribute('aria-label', window.i18n.t(showing ? 'showPass' : 'hidePass'));
    passwordInput.focus();
  });

  function clearErrors() {
    [emailError, passwordError].forEach(function (node) {
      node.textContent = '';
      node.classList.remove('show');
    });
    emailInput.removeAttribute('aria-invalid');
    passwordInput.removeAttribute('aria-invalid');
    if (banner) { banner.hidden = true; bannerText.textContent = ''; }
  }

  function fieldError(node, input, message) {
    node.textContent = message;
    node.classList.add('show');
    input.setAttribute('aria-invalid', 'true');
  }

  function showBanner(message) {
    if (!banner) return;
    bannerText.textContent = message;
    banner.hidden = false;
  }

  function setBusy(busy) {
    submit.setAttribute('aria-busy', busy ? 'true' : 'false');
    submit.disabled = busy;
    emailInput.disabled = busy;
    passwordInput.disabled = busy;
    var spinner = submit.querySelector('.spinner');
    if (busy && !spinner) {
      spinner = document.createElement('span');
      spinner.className = 'spinner';
      submit.appendChild(spinner);
    } else if (!busy && spinner) {
      spinner.remove();
    }
  }

  function showDone() {
    form.innerHTML = '';
    var line = document.createElement('p');
    line.className = 'done';
    var spinner = document.createElement('span');
    spinner.className = 'spinner';
    var text = document.createElement('span');
    text.textContent = window.i18n.t('creating');
    line.appendChild(spinner);
    line.appendChild(text);
    form.appendChild(line);
  }

  /* A 422 from pydantic lists which fields failed; put the message under the right one. */
  function handleValidation(err) {
    var detail = err.data && err.data.detail;
    var fields = [];
    if (Array.isArray(detail)) {
      detail.forEach(function (item) {
        var loc = item && item.loc ? item.loc : [];
        var name = loc[loc.length - 1];
        if (name) fields.push(name);
      });
    }
    var emailBad = fields.indexOf('email') !== -1;
    var passwordBad = fields.indexOf('password') !== -1;

    if (page === 'signup') {
      if (emailBad) fieldError(emailError, emailInput, window.i18n.t('invalidEmail'));
      if (passwordBad) fieldError(passwordError, passwordInput, window.i18n.t('shortPass'));
      if (!emailBad && !passwordBad) showBanner(window.i18n.t('badInput'));
      return;
    }
    showBanner(window.i18n.t('badInput'));
  }

  function messageFor(err) {
    if (err.code === 'offline') return window.i18n.t('offline');
    if (err.status === 500 || err.status === 502 || err.status === 503) return window.i18n.t('server');
    if (err.status === 429) return window.i18n.t('server');
    return window.i18n.t('server');
  }

  async function onSubmit(event) {
    event.preventDefault();
    clearErrors();

    var email = emailInput.value.trim();
    var password = passwordInput.value;
    var ok = true;

    if (!email) { fieldError(emailError, emailInput, window.i18n.t('required')); ok = false; }
    else if (!EMAIL_RE.test(email)) { fieldError(emailError, emailInput, window.i18n.t('invalidEmail')); ok = false; }

    if (page === 'signup') {
      if (!password) { fieldError(passwordError, passwordInput, window.i18n.t('required')); ok = false; }
      else if (password.length < 8) { fieldError(passwordError, passwordInput, window.i18n.t('shortPass')); ok = false; }
    } else if (!password) {
      fieldError(passwordError, passwordInput, window.i18n.t('required')); ok = false;
    }

    if (!ok) {
      var firstBad = form.querySelector('[aria-invalid="true"]');
      if (firstBad) firstBad.focus();
      return;
    }

    setBusy(true);
    try {
      if (page === 'signup') {
        await window.api.register(email, password);
        showDone();
      }
      var pair = await window.api.login(email, password);
      window.api.saveTokens(pair);
      window.api.setEmail(email);
      window.location.replace(destination());
    } catch (err) {
      setBusy(false);
      if (err.code === 'offline') { showBanner(window.i18n.t('offline')); return; }
      if (err.status === 409) { fieldError(emailError, emailInput, window.i18n.t('emailTaken')); emailInput.focus(); return; }
      if (err.status === 422) { handleValidation(err); return; }
      if (err.status === 401) { showBanner(window.i18n.t('wrongCreds')); passwordInput.value = ''; passwordInput.focus(); return; }
      if (err.status === 403) { showBanner(window.i18n.t('closed')); return; }
      showBanner(messageFor(err));
    }
  }

  form.addEventListener('submit', onSubmit);

  /* A field stops shouting as soon as the user edits it. */
  [emailInput, passwordInput].forEach(function (input) {
    input.addEventListener('input', function () {
      var node = input === emailInput ? emailError : passwordError;
      node.textContent = '';
      node.classList.remove('show');
      input.removeAttribute('aria-invalid');
    });
  });
})();
