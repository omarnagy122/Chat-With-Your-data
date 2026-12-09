/* Shared app plumbing: the sidebar, the small UI pieces, dates and sizes, and what each backend
   answer looks like on screen. Every page loads this after api.js, theme.js and i18n.js. */
(function () {
  'use strict';

  var ICONS = {
    plus: '<path d="M12 5v14M5 12h14"/>',
    clock: '<circle cx="12" cy="12" r="8.4"/><path d="M12 7.6V12l3 1.8"/>',
    doc: '<path d="M14 3.5H7.5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h9a2 2 0 0 0 2-2V8l-4.5-4.5Z"/><path d="M14 3.5V8h4.5"/>',
    gear: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-2.9 1.2v.2a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-2.9-1.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1A1.7 1.7 0 0 0 3 15H2.9a2 2 0 1 1 0-4h.2a1.7 1.7 0 0 0 1.2-2.9l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1A1.7 1.7 0 0 0 10 4.1V4a2 2 0 1 1 4 0v.2a1.7 1.7 0 0 0 2.9 1.2l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1A1.7 1.7 0 0 0 20.9 11h.2a2 2 0 1 1 0 4h-.2a1.7 1.7 0 0 0-1.5 1Z"/>',
    clip: '<path d="M20.4 11.6 12 20a5.4 5.4 0 0 1-7.6-7.6l8.8-8.8a3.6 3.6 0 0 1 5.1 5.1l-8.8 8.8a1.8 1.8 0 0 1-2.5-2.5l8.1-8.1"/>',
    up: '<path d="M12 19.5V5M5.5 11.5 12 5l6.5 6.5"/>',
    upload: '<path d="M12 16.5V4.5M7.5 9 12 4.5 16.5 9M4.5 17.5v1.5a1 1 0 0 0 1 1h13a1 1 0 0 0 1-1v-1.5"/>',
    chev: '<path d="M9.5 6.5 15 12l-5.5 5.5"/>',
    search: '<circle cx="11" cy="11" r="6.4"/><path d="M15.6 15.6 20 20"/>',
    alert: '<path d="M12 4.5 21 20H3L12 4.5Z"/><path d="M12 10v4.2M12 17.2v.1"/>',
    info: '<circle cx="12" cy="12" r="8.6"/><path d="M12 11v5.4M12 7.9v.1"/>',
    check: '<path d="M4.5 12.5 9 17 19.5 6.5"/>',
    x: '<path d="M6 6l12 12M18 6 6 18"/>',
    pdf: '<path d="M14 3.5H7.5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h9a2 2 0 0 0 2-2V8l-4.5-4.5Z"/><path d="M14 3.5V8h4.5"/>',
    sheet: '<rect x="4" y="4.5" width="16" height="15" rx="2"/><path d="M4 9.5h16M9.5 9.5v10M4 14.5h16"/>',
    logout: '<path d="M15 4.5h3a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5h-3"/><path d="M10 8.5 6 12l4 3.5M6 12h8"/>',
    pencil: '<path d="M4.5 19.5h4l10-10a2.1 2.1 0 0 0-3-3l-10 10v3Z"/><path d="M14.5 6.5l3 3"/>',
    trash: '<path d="M4.5 6.5h15"/><path d="M9.5 6.5V4.8a1.3 1.3 0 0 1 1.3-1.3h2.4a1.3 1.3 0 0 1 1.3 1.3v1.7"/><path d="M6.6 6.5l.9 12a1.6 1.6 0 0 0 1.6 1.5h5.8a1.6 1.6 0 0 0 1.6-1.5l.9-12"/><path d="M10.4 10.5v6M13.6 10.5v6"/>'
  };

  function icon(name, size, extra) {
    var body = ICONS[name] || '';
    var cls = extra ? ' class="' + extra + '"' : '';
    return '<svg' + cls + ' width="' + (size || 15) + '" height="' + (size || 15) +
      '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" ' +
      'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + body + '</svg>';
  }

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (key) {
        var value = attrs[key];
        if (value === null || value === undefined || value === false) return;
        if (key === 'text') node.textContent = value;
        else if (key === 'html') node.innerHTML = value;
        else if (key.slice(0, 2) === 'on') node.addEventListener(key.slice(2).toLowerCase(), value);
        else node.setAttribute(key, value === true ? '' : String(value));
      });
    }
    (children || []).forEach(function (child) {
      if (child === null || child === undefined) return;
      node.appendChild(typeof child === 'string' ? document.createTextNode(child) : child);
    });
    return node;
  }

  /* ---- numbers, sizes, dates ---- */
  function bytes(size) {
    var n = Number(size) || 0;
    var arabic = window.i18n && window.i18n.lang === 'ar';
    if (n < 1024) return n + (arabic ? ' بايت' : ' B');
    if (n < 1024 * 1024) return Math.round(n / 1024) + (arabic ? ' كيلو' : ' KB');
    return (n / (1024 * 1024)).toFixed(n < 10 * 1024 * 1024 ? 1 : 0) + (arabic ? ' ميجا' : ' MB');
  }
  function locale() { return window.i18n && window.i18n.lang === 'ar' ? 'ar-EG-u-nu-latn' : 'en-GB'; }
  function date(value) {
    var when = value ? new Date(value) : null;
    if (!when || isNaN(when)) return '';
    try { return new Intl.DateTimeFormat(locale(), { day: 'numeric', month: 'short' }).format(when); }
    catch (e) { return when.toISOString().slice(0, 10); }
  }
  function dateTime(value) {
    var when = value ? new Date(value) : null;
    if (!when || isNaN(when)) return '';
    try {
      return new Intl.DateTimeFormat(locale(), {
        day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit'
      }).format(when);
    } catch (e) { return when.toISOString().slice(0, 16).replace('T', ' '); }
  }
  function sameDay(a, b) {
    return a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
  }

  /* ---- toasts ---- */
  function toastHost() {
    var host = document.querySelector('.toasts');
    if (!host) {
      host = el('div', { class: 'toasts', role: 'status', 'aria-live': 'polite' });
      document.body.appendChild(host);
    }
    return host;
  }
  function toast(message, kind) {
    var host = toastHost();
    var node = el('div', { class: 'toast' + (kind === 'err' ? ' err' : '') });
    node.innerHTML = icon(kind === 'err' ? 'alert' : 'check', 15);
    node.appendChild(el('span', { text: message }));
    host.appendChild(node);
    setTimeout(function () { node.remove(); }, 4200);
    return node;
  }

  /* ---- a banner line, the same component the states sheet shows ---- */
  function banner(options) {
    var opts = options || {};
    var kind = opts.kind || 'info';
    var node = el('div', { class: 'bar' + (kind === 'info' ? '' : ' ' + kind), role: kind === 'err' ? 'alert' : 'status' });
    node.innerHTML = icon(kind === 'err' ? 'alert' : (kind === 'warn' ? 'alert' : 'info'), 17);
    if (opts.label) node.appendChild(el('span', { class: 'lbl', text: opts.label }));
    node.appendChild(el('span', { class: 'msg', text: opts.text || '' }));
    if (opts.action) {
      node.appendChild(el('button', { class: 'act', type: 'button', text: opts.action, onclick: opts.onAction }));
    }
    return node;
  }

  /* ---- what a failed call means on screen ---- */
  function errorInfo(err) {
    if (!err) return { kind: 'other', text: window.i18n.t('server') };
    if (err.code === 'offline') return { kind: 'offline', text: window.i18n.t('noConnection') };
    if (err.status === 401) return { kind: 'session', text: window.i18n.t('sessionEnded') };
    if (err.status === 429) {
      var wait = Number(err.retryAfter || 0) || null;
      return { kind: 'rate', seconds: wait, text: window.i18n.t('rateLimited', { s: wait || 60 }) };
    }
    if (err.status === 503) return { kind: 'down', text: window.i18n.t('assistantDown'), detail: err.message };
    return { kind: 'other', text: window.i18n.t('backendDetail', { detail: err.message }) };
  }

  function signInHref() {
    var next = window.location.pathname.split('/').pop() + window.location.search;
    return 'signin.html?reason=expired&next=' + encodeURIComponent(next);
  }
  function sessionLost() {
    window.location.replace(signInHref());
  }
  function requireSession() {
    if (!window.api.hasSession()) {
      window.location.replace(signInHref());
      return false;
    }
    return true;
  }

  /* ---- the sidebar every signed-in page shares ---- */
  function shell(options) {
    var opts = options || {};
    var host = document.getElementById('side');
    if (!host) return Promise.resolve();
    host.textContent = '';

    host.appendChild(el('div', { class: 'wordmark', text: window.i18n.t('appName') }));

    var newChat = el('button', { class: 'newchat', type: 'button' });
    newChat.innerHTML = icon('plus', 13) + '<span>' + window.i18n.t('newChat') + '</span>';
    newChat.addEventListener('click', function () { window.location.href = 'chat.html'; });
    host.appendChild(newChat);

    host.appendChild(el('div', { class: 'sec', text: window.i18n.t('recent') }));
    var list = el('div', { class: 'convs' });
    host.appendChild(list);

    var bottom = el('div', { class: 'bottom' });
    [['history.html', 'clock', 'navHistory', 'history'],
     ['files.html', 'doc', 'navFiles', 'files'],
     ['settings.html', 'gear', 'navSettings', 'settings']].forEach(function (row) {
      var link = el('a', { class: 'navrow' + (opts.active === row[3] ? ' active' : ''), href: row[0] });
      link.innerHTML = icon(row[1], 15) + '<span>' + window.i18n.t(row[2]) + '</span>';
      bottom.appendChild(link);
    });
    host.appendChild(bottom);

    /* The list endpoint answers one page now, so the sidebar asks for the twelve it shows. */
    return window.api.conversations({ limit: 12 }).then(function (page) {
      var rows = (page && page.items) || [];
      rows.slice(0, 12).forEach(function (conversation) {
        var title = titleOf(conversation.title);
        var item = el('a', {
          class: 'conv' + (opts.current === conversation.id ? ' active' : ''),
          href: 'chat.html?c=' + encodeURIComponent(conversation.id),
          title: title
        });
        item.innerHTML = '<span class="dot"></span><span class="lbl"></span>';
        item.querySelector('.lbl').textContent = title;
        list.appendChild(item);
      });
      if (!rows.length) {
        list.appendChild(el('div', { class: 'conv', style: 'color:var(--ink4);cursor:default' },
                            [el('span', { class: 'lbl', text: window.i18n.t('noChats') })]));
      }
    }).catch(function (err) {
      if (err && err.status === 401) { sessionLost(); return; }
      list.appendChild(el('div', { class: 'conv', style: 'color:var(--ink4);cursor:default' },
                          [el('span', { class: 'lbl', text: window.i18n.t('server') })]));
    });
  }

  /* ---- one upload path, used by the chat paperclip and the Files page ---- */
  var ALLOWED = ['.pdf', '.xlsx', '.xls'];
  var MAX_BYTES = 20 * 1024 * 1024;

  function checkFile(file) {
    var name = (file.name || '').toLowerCase();
    var okSuffix = ALLOWED.some(function (suffix) { return name.slice(-suffix.length) === suffix; });
    if (!okSuffix) return { kind: 'type', text: window.i18n.t('badType') };
    if (file.size > MAX_BYTES) return { kind: 'size', text: window.i18n.t('tooBig') };
    return null;
  }

  /* The backend's own reasons, in the user's language where we have a matching string. */
  function uploadProblem(err) {
    if (err.code === 'offline') return window.i18n.t('offline');
    if (err.status === 413) return window.i18n.t('tooBig');
    if (err.status === 415) return window.i18n.t('badType');
    if (err.status === 409) return window.i18n.t('dupFile');
    if (err.status === 422) {
      var detail = (err.message || '').toLowerCase();
      if (detail.indexOf('no readable text') !== -1) return window.i18n.t('noText');
      if (detail.indexOf('could not be read') !== -1) return window.i18n.t('unreadable');
      return err.message;
    }
    if (err.status === 401) return window.i18n.t('sessionEnded');
    return err.message || window.i18n.t('server');
  }

  function statusBadge(status) {
    var span = el('span', { class: 'badge' });
    if (status === 'ingested') { span.className = 'badge b-ready'; span.innerHTML = icon('check', 11) + '<span>' + window.i18n.t('stReady') + '</span>'; }
    else if (status === 'failed') { span.className = 'badge b-danger'; span.textContent = window.i18n.t('stFailed'); }
    else if (status === 'uploaded') { span.className = 'badge b-queued'; span.textContent = window.i18n.t('stQueued'); }
    else { span.className = 'badge b-wait'; span.innerHTML = '<span class="spin"></span><span>' + window.i18n.t('stIndexing') + '</span>'; }
    return span;
  }

  function hiddenInput() {
    var input = document.getElementById('file-input');
    if (!input) {
      input = el('input', { type: 'file', id: 'file-input', accept: '.pdf,.xlsx,.xls', multiple: true, class: 'sr-only' });
      document.body.appendChild(input);
    }
    return input;
  }

  /* Pick files, upload them one by one, and hand each outcome back to the caller. */
  function pickFiles(handlers) {
    var input = hiddenInput();
    input.value = '';
    input.onchange = function () {
      var files = Array.prototype.slice.call(input.files || []);
      if (files.length) uploadAll(files, handlers);
    };
    input.click();
  }

  async function uploadAll(files, handlers) {
    var opts = handlers || {};
    for (var i = 0; i < files.length; i++) {
      var file = files[i];
      var problem = checkFile(file);
      if (problem) { if (opts.onRejected) opts.onRejected(file, problem); continue; }
      if (opts.onStart) opts.onStart(file);
      try {
        var document_ = await window.api.upload(file, {
          onProgress: function (pct) { if (opts.onProgress) opts.onProgress(file, pct); }
        });
        if (opts.onDone) opts.onDone(file, document_);
      } catch (err) {
        if (err.status === 401) { sessionLost(); return; }
        if (opts.onFailed) opts.onFailed(file, err, uploadProblem(err));
      }
    }
  }

  /* ---- citation shape ----
     The backend returns `citations: list[dict]` straight from the rag graph, and the graph is a
     separate package that is not part of the backend source, so the keys are read defensively:
     the first of the known names wins, and anything missing is simply not shown. */
  var SOURCE_KEYS = ['source', 'filename', 'file', 'document', 'doc', 'name', 'title'];
  var PLACE_KEYS = ['location', 'page', 'row', 'locator', 'where', 'chunk'];
  var SCORE_KEYS = ['relevance', 'score', 'similarity', 'confidence'];
  var SNIPPET_KEYS = ['snippet', 'text', 'preview', 'content', 'excerpt', 'chunk_text'];

  function firstOf(object, keys) {
    for (var i = 0; i < keys.length; i++) {
      var value = object[keys[i]];
      if (value !== undefined && value !== null && value !== '') return value;
    }
    return null;
  }

  function readCitation(raw, index) {
    var item = raw && typeof raw === 'object' ? raw : { text: String(raw) };
    var source = firstOf(item, SOURCE_KEYS);
    var place = firstOf(item, PLACE_KEYS);
    var score = firstOf(item, SCORE_KEYS);
    var snippet = firstOf(item, SNIPPET_KEYS);
    var placeText = '';
    if (item.page !== undefined && item.page !== null && item.page !== '') {
      placeText = (window.i18n.lang === 'ar' ? 'صفحة ' : 'page ') + item.page;
    } else if (item.row !== undefined && item.row !== null && item.row !== '') {
      placeText = (window.i18n.lang === 'ar' ? 'صف ' : 'row ') + item.row;
    } else if (place !== null && place !== undefined && place !== '') {
      var value = String(place);
      placeText = /^\d+$/.test(value)
        ? (window.i18n.lang === 'ar' ? 'صفحة ' : 'page ') + value
        : value;
    }
    return {
      number: index + 1,
      source: source === null ? '' : String(source),
      place: placeText,
      snippet: snippet === null ? '' : String(snippet).slice(0, 160),
      score: score === null || isNaN(Number(score)) ? null : Number(score)
    };
  }

  /* A small yes/no dialog. Deleting a file or a chat is not undoable, so it asks first, in the
     page's own language, instead of using the browser's confirm box. */
  function confirmBox(options) {
    var opts = options || {};
    var back = el('div', { class: 'modal' });
    var box = el('div', { class: 'mbox', role: 'dialog', 'aria-modal': 'true' });
    box.appendChild(el('h3', { text: opts.title || '' }));
    if (opts.body) box.appendChild(el('p', { text: opts.body }));
    var acts = el('div', { class: 'mact' });
    var no = el('button', { class: 'mbtn', type: 'button', text: opts.cancelLabel || window.i18n.t('cancel') });
    var yes = el('button', { class: 'mbtn danger', type: 'button', text: opts.confirmLabel || window.i18n.t('delete') });
    function close() {
      back.remove();
      document.removeEventListener('keydown', onKey);
      if (opts.onCancel) opts.onCancel();
    }
    function onKey(event) { if (event.key === 'Escape') close(); }
    no.addEventListener('click', close);
    yes.addEventListener('click', function () {
      back.remove();
      document.removeEventListener('keydown', onKey);
      if (opts.onConfirm) opts.onConfirm();
    });
    acts.appendChild(no);
    acts.appendChild(yes);
    box.appendChild(acts);
    back.appendChild(box);
    back.addEventListener('click', function (event) { if (event.target === back) close(); });
    document.addEventListener('keydown', onKey);
    document.body.appendChild(back);
    yes.focus();
    return { close: close };
  }

  /* A conversation with no title, or the placeholder an older build wrote, reads in the
     interface language instead of showing an English string in the Arabic screens. */
  function titleOf(title) {
    var value = (title || '').trim();
    if (!value || value === 'New chat' || value === 'Untitled' || value === 'Untitled chat') {
      return window.i18n.t('chatTitleNew');
    }
    return value;
  }

  window.app = {
    icon: icon,
    titleOf: titleOf,
    confirm: confirmBox,
    el: el,
    bytes: bytes,
    date: date,
    dateTime: dateTime,
    sameDay: sameDay,
    locale: locale,
    toast: toast,
    banner: banner,
    errorInfo: errorInfo,
    requireSession: requireSession,
    sessionLost: sessionLost,
    signInHref: signInHref,
    shell: shell,
    checkFile: checkFile,
    uploadProblem: uploadProblem,
    pickFiles: pickFiles,
    uploadAll: uploadAll,
    statusBadge: statusBadge,
    readCitation: readCitation,
    MAX_BYTES: MAX_BYTES,
    ALLOWED: ALLOWED
  };
})();
