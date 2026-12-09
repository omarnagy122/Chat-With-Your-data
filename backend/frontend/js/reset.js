/* The two password-reset pages, wired to POST /auth/forgot-password and POST /auth/reset-password.

   forgot-password: the answer is the same whether the address has an account or not, so the page
   shows one sentence either way. When the server runs with DEBUG on and the console sender, it also
   returns `reset_url`; that link is shown here, marked as a development link, so the flow can be
   walked through without a mailbox.

   reset-password: reads ?token= from the link the mail carries. A missing or refused token is said
   plainly, and the way back is the sign-in screen, where a new link can be asked for. */
(function () {
  'use strict';

  var page = document.body.getAttribute('data-page');
  if (page !== 'forgot' && page !== 'reset') return;

  var t = window.i18n.t;
  var form = document.getElementById('form');
  var emailInput = document.getElementById('email');
  var passwordInput = document.getElementById('password');
  var repeatInput = document.getElementById('repeat');
  var emailError = document.getElementById('email-error');
  var passwordError = document.getElementById('password-error');
  var repeatError = document.getElementById('repeat-error');
  var banner = document.getElementById('banner');
  var bannerText = document.getElementById('banner-text');
  var submit = document.getElementById('submit');
  var done = document.getElementById('done');
  var devlink = document.getElementById('devlink');
  var devlinkUrl = document.getElementById('devlink-url');

  var EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

  function showBanner(message) {
    bannerText.textContent = message;
    banner.hidden = false;
  }
  function fieldError(node, input, message) {
    node.textContent = message;
    node.classList.add('show');
    input.setAttribute('aria-invalid', 'true');
  }
  function clearErrors() {
    [emailError, passwordError, repeatError].forEach(function (node) {
      if (!node) return;
      node.textContent = '';
      node.classList.remove('show');
    });
    [emailInput, passwordInput, repeatInput].forEach(function (input) {
      if (input) input.removeAttribute('aria-invalid');
    });
    if (banner) { banner.hidden = true; bannerText.textContent = ''; }
  }
  function setBusy(busy) {
    submit.setAttribute('aria-busy', busy ? 'true' : 'false');
    submit.disabled = busy;
    Array.prototype.slice.call(form.querySelectorAll('input')).forEach(function (input) {
      input.disabled = busy;
    });
    var spinner = submit.querySelector('.spinner');
    if (busy && !spinner) {
      spinner = document.createElement('span');
      spinner.className = 'spinner';
      submit.appendChild(spinner);
    } else if (!busy && spinner) {
      spinner.remove();
    }
  }

  /* ---- forgot: ask for a link ---- */
  async function submitForgot(event) {
    event.preventDefault();
    clearErrors();
    var email = emailInput.value.trim();
    if (!email) { fieldError(emailError, emailInput, t('required')); emailInput.focus(); return; }
    if (!EMAIL_RE.test(email)) {
      fieldError(emailError, emailInput, t('invalidEmail'));
      emailInput.focus();
      return;
    }

    setBusy(true);
    try {
      var answer = await window.api.forgotPassword(email);
      form.hidden = true;
      done.hidden = false;
      var spinner = done.querySelector('.spinner');
      if (spinner) spinner.remove();  /* nothing is still running: the answer is in */
      done.querySelector('.msg').textContent = t('forgotDone');
      if (answer && answer.reset_url) {
        devlinkUrl.textContent = answer.reset_url;
        devlinkUrl.setAttribute('href', answer.reset_url);
        devlink.hidden = false;
      }
    } catch (err) {
      setBusy(false);
      if (err.code === 'offline') { showBanner(t('offline')); return; }
      if (err.status === 422) { fieldError(emailError, emailInput, t('invalidEmail')); return; }
      showBanner(t('server'));
    }
  }

  /* ---- reset: set the new password ---- */
  async function submitReset(event) {
    event.preventDefault();
    clearErrors();
    var token = new URLSearchParams(window.location.search).get('token') || '';
    if (!token) { showBanner(t('resetNoToken')); return; }

    var password = passwordInput.value;
    var repeat = repeatInput.value;
    var ok = true;
    if (!password) { fieldError(passwordError, passwordInput, t('required')); ok = false; }
    else if (password.length < 8) { fieldError(passwordError, passwordInput, t('shortPass')); ok = false; }
    if (password && repeat !== password) { fieldError(repeatError, repeatInput, t('passMismatch')); ok = false; }
    if (!ok) {
      var firstBad = form.querySelector('[aria-invalid="true"]');
      if (firstBad) firstBad.focus();
      return;
    }

    setBusy(true);
    try {
      await window.api.resetPassword(token, password);
      /* The reset ends every session on the account, this device's included. */
      window.api.clearTokens();
      form.hidden = true;
      done.hidden = false;
      done.querySelector('.msg').textContent = t('resetDone');
      setTimeout(function () { window.location.replace('signin.html?reason=reset'); }, 1400);
    } catch (err) {
      setBusy(false);
      if (err.code === 'offline') { showBanner(t('offline')); return; }
      if (err.status === 400) { showBanner(t('resetBadToken')); return; }
      if (err.status === 422) {
        var detail = err.data && err.data.detail;
        var names = Array.isArray(detail) ? detail.map(function (item) {
          var loc = (item && item.loc) || [];
          return loc[loc.length - 1];
        }) : [];
        if (names.indexOf('password') !== -1) { fieldError(passwordError, passwordInput, t('shortPass')); return; }
        showBanner(t('resetBadToken'));
        return;
      }
      showBanner(t('server'));
    }
  }

  if (page === 'reset') {
    var token = new URLSearchParams(window.location.search).get('token') || '';
    if (!token) {
      showBanner(t('resetNoToken'));
      setBusy(true);
    }
    form.addEventListener('submit', submitReset);
  } else {
    form.addEventListener('submit', submitForgot);
    [emailInput].forEach(function (input) {
      input.addEventListener('input', function () {
        emailError.textContent = '';
        emailError.classList.remove('show');
        input.removeAttribute('aria-invalid');
      });
    });
  }
})();
