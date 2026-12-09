/* The chat screen: one conversation at a time. A question goes to
   POST /conversations/{id}/messages/stream and the answer is drawn while it is written, then replaced
   by the answer frame, which is authoritative because verify can swap the text. Every call is in
   js/api.js; nothing here invents a route. */
(function () {
  'use strict';

  if (!window.app.requireSession()) return;

  var app = window.app;
  var t = window.i18n.t;

  var thread = document.getElementById('thread');
  var empty = document.getElementById('empty');
  var titleNode = document.getElementById('conv-title');
  var composer = document.getElementById('ask');
  var sendBtn = document.getElementById('send');
  var clip = document.getElementById('clip');
  var pop = document.getElementById('pop');
  var chint = document.getElementById('chint');

  var state = { id: null, busy: false, banner: null, rateUntil: 0, lastQuestion: '', ticker: null };

  function idFromUrl() {
    var value = new URLSearchParams(window.location.search).get('c');
    return value || null;
  }

  app.shell({ active: 'chat', current: idFromUrl() });

  /* ---------------- composer ---------------- */
  function autoGrow() {
    composer.style.height = 'auto';
    composer.style.height = Math.min(150, Math.max(36, composer.scrollHeight)) + 'px';
  }
  function refreshSend() {
    var ready = composer.value.trim().length > 0 && !state.busy && Date.now() >= state.rateUntil;
    sendBtn.disabled = !ready;
    sendBtn.classList.toggle('off', !ready);
  }
  composer.addEventListener('input', function () { autoGrow(); refreshSend(); });
  composer.addEventListener('keydown', function (event) {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      send();
    }
  });
  document.getElementById('chips').addEventListener('click', function (event) {
    var chip = event.target.closest('.chip');
    if (!chip) return;
    composer.value = chip.textContent;
    autoGrow();
    refreshSend();
    send();
  });

  /* ---------------- banners ---------------- */
  function clearBanner() {
    if (state.ticker) { clearInterval(state.ticker); state.ticker = null; }
    if (state.banner) { state.banner.remove(); state.banner = null; }
  }
  function showBanner(kind, text, options) {
    clearBanner();
    var opts = options || {};
    var node = app.banner({ kind: kind, text: text, action: opts.action, onAction: opts.onAction });
    if (opts.title) node.title = opts.title;
    thread.insertBefore(node, thread.firstChild);
    state.banner = node;
    return node;
  }

  /* ---------------- rendering ---------------- */
  function scrollDown() { thread.scrollTop = thread.scrollHeight; }

  function hideEmpty() {
    if (empty && empty.parentNode) empty.remove();
    thread.classList.remove('center');
  }

  function setTitle(text) {
    titleNode.textContent = text;
    document.title = text + ' · Chat with Your Data';
  }

  function appendUser(text) {
    thread.appendChild(app.el('div', { class: 'msg-user', text: text }));
    scrollDown();
  }

  function appendThinking() {
    var node = app.el('div', { class: 'thinking' });
    node.innerHTML = '<span class="spinner" style="width:12px;height:12px"></span>';
    node.appendChild(app.el('span', { text: t('thinking') }));
    thread.appendChild(node);
    scrollDown();
    return node;
  }

  /* The answer text is the model's, so it goes in as text nodes; only [n] markers become elements,
     and only when the backend actually sent that many citations. */
  function fillAnswer(bubble, text, citations) {
    var blocks = String(text || '').split(/\n{2,}/);
    blocks.forEach(function (block) {
      var line = app.el('p');
      var pattern = /\[(\d{1,2})\]/g;
      var last = 0;
      var match;
      while ((match = pattern.exec(block)) !== null) {
        var index = Number(match[1]);
        if (index >= 1 && index <= citations.length) {
          if (match.index > last) line.appendChild(document.createTextNode(block.slice(last, match.index)));
          var marker = app.el('span', { class: 'cite', text: '[' + index + ']', role: 'button', tabindex: '0' });
          marker.addEventListener('click', function (citation, anchor) {
            return function () { openCitation(citation, anchor); };
          }(citations[index - 1], marker));
          line.appendChild(marker);
          last = match.index + match[0].length;
        }
      }
      if (last < block.length) line.appendChild(document.createTextNode(block.slice(last)));
      if (line.childNodes.length) bubble.appendChild(line);
    });
    if (!bubble.childNodes.length) {
      bubble.appendChild(app.el('p', { class: 'none', text: t('emptyAnswer') }));
    }
  }

  function appendAnswer(answer, createdAt) {
    var citations = (answer.citations || []).map(app.readCitation);
    var bubble = app.el('div', { class: 'msg-ai' });
    fillAnswer(bubble, answer.answer, citations);
    thread.appendChild(bubble);

    if (citations.length) {
      var row = app.el('div', { class: 'srcs' });
      citations.forEach(function (citation) {
        var label = citation.source + (citation.place ? ' · ' + citation.place : '');
        var chip = app.el('button', { class: 'src', type: 'button', title: label });
        chip.innerHTML = app.icon('doc', 13);
        chip.appendChild(app.el('span', { class: 'sl', text: label || t('sources') }));
        chip.addEventListener('click', function () { openCitation(citation, chip); });
        row.appendChild(chip);
      });
      thread.appendChild(row);
    }

    var meta = app.el('div', { class: 'meta' });
    meta.appendChild(app.el('span', { text: app.dateTime(createdAt || new Date().toISOString()) }));
    var copy = app.el('button', { class: 'copy', type: 'button', text: t('copyAnswer') });
    copy.addEventListener('click', function () {
      var text = answer.answer || '';
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () {
          copy.textContent = t('copied');
          setTimeout(function () { copy.textContent = t('copyAnswer'); }, 1800);
        });
      }
    });
    meta.appendChild(copy);
    thread.appendChild(meta);
    scrollDown();
  }

  /* ---------------- citation popover ---------------- */
  function closeCitation() { pop.hidden = true; }
  function openCitation(citation, anchor) {
    pop.textContent = '';
    pop.appendChild(app.el('div', { class: 't', text: citation.source || t('sources') }));
    if (citation.place) pop.appendChild(app.el('div', { class: 's', text: citation.place }));
    if (citation.snippet) pop.appendChild(app.el('div', { class: 's', text: citation.snippet }));
    if (citation.score !== null) {
      pop.appendChild(app.el('div', { class: 'r', text: t('relevance') + ': ' + citation.score.toFixed(2) }));
    }
    pop.hidden = false;

    var box = anchor.getBoundingClientRect();
    var width = pop.offsetWidth;
    var height = pop.offsetHeight;
    var left = Math.min(Math.max(12, box.left), window.innerWidth - width - 12);
    var top = box.bottom + 8;
    if (top + height > window.innerHeight - 12) top = Math.max(12, box.top - height - 8);
    pop.style.left = left + 'px';
    pop.style.top = top + 'px';
  }
  document.addEventListener('click', function (event) {
    if (!pop.hidden && !pop.contains(event.target) && !event.target.closest('.cite') && !event.target.closest('.src')) closeCitation();
  });
  document.addEventListener('keydown', function (event) { if (event.key === 'Escape') closeCitation(); });

  /* ---------------- sending ---------------- */
  function rateLimit(seconds) {
    var wait = Number(seconds) || 60;
    state.rateUntil = Date.now() + wait * 1000;
    var node = showBanner('warn', t('rateLimited', { s: wait }), {
      action: t('tryAgain'),
      onAction: function () { if (Date.now() >= state.rateUntil) { clearBanner(); composer.value = state.lastQuestion; refreshSend(); send(); } }
    });
    if (state.ticker) clearInterval(state.ticker);
    state.ticker = setInterval(function () {
      var left = Math.ceil((state.rateUntil - Date.now()) / 1000);
      if (left <= 0) {
        clearBanner();
        refreshSend();
        return;
      }
      var msg = node.querySelector('.msg');
      if (msg) msg.textContent = t('rateLimited', { s: left });
    }, 1000);
    refreshSend();
  }

  function handleSendError(err, question) {
    state.lastQuestion = question;
    composer.value = question;
    autoGrow();
    refreshSend();

    if (err.code === 'offline') { showBanner('info', t('noConnection')); return; }
    if (err.status === 401) { app.sessionLost(); return; }
    if (err.status === 429) { rateLimit(err.retryAfter || 60); return; }
    if (err.status === 503) { showBanner('err', t('assistantDown'), { title: err.message }); return; }
    showBanner('err', t('backendDetail', { detail: err.message }));
  }

  /* A bubble that fills as the answer is written. The tokens are plain text until the answer frame
     lands, because only that frame has passed verify. */
  function streamBubble() {
    var bubble = app.el('div', { class: 'msg-ai streaming' });
    var line = app.el('p', { class: 'draft' });
    bubble.appendChild(line);
    thread.appendChild(bubble);
    scrollDown();
    return {
      node: bubble,
      write: function (text) { line.textContent = text; scrollDown(); },
      remove: function () { bubble.remove(); }
    };
  }

  async function send() {
    var text = composer.value.trim();
    if (!text || state.busy) return;
    if (text.length > 4000) { showBanner('err', t('questionTooLong')); return; }

    clearBanner();
    state.busy = true;
    state.lastQuestion = text;
    composer.value = '';
    autoGrow();
    refreshSend();
    hideEmpty();
    appendUser(text);

    var thinking = appendThinking();
    var thinkingLabel = thinking.querySelector('span:last-child');
    var draft = null;
    var written = '';
    var settled = false;

    function note(message) {
      if (thinkingLabel && !draft) thinkingLabel.textContent = message;
    }
    function ensureDraft() {
      if (draft) return draft;
      thinking.remove();
      draft = streamBubble();
      return draft;
    }

    try {
      if (!state.id) {
        /* There is a rename route now, but the title is still set at creation: the first question,
           trimmed to the 200 characters POST /conversations accepts. */
        var conversation = await window.api.createConversation(text.slice(0, 60));
        state.id = conversation.id;
        window.history.replaceState(null, '', 'chat.html?c=' + encodeURIComponent(conversation.id));
        setTitle(app.titleOf(conversation.title));
        app.shell({ active: 'chat', current: state.id });
      }

      var result = await window.api.askStream(state.id, text, {
        onProgress: function (node) {
          if (node === 'retrieve') note(t('nodeRetrieve'));
          else if (node === 'verify') note(t('nodeVerify'));
          else note(t('nodeGenerate'));
        },
        onToken: function (delta) {
          written += delta;
          ensureDraft().write(written);
        },
        onAnswer: function (answer) {
          settled = true;
          if (draft) draft.remove();
          thinking.remove();
          appendAnswer(answer);
        },
        onError: function (detail) {
          settled = true;
          if (draft) draft.remove();
          thinking.remove();
          showBanner('err', t('assistantDown'), { title: detail });
        }
      });

      if (!result.answer && !result.error) {
        if (draft) draft.remove();
        thinking.remove();
        showBanner('err', t('assistantDown'));
      }
    } catch (err) {
      if (draft) draft.remove();
      thinking.remove();
      if (!settled) handleSendError(err, text);
    } finally {
      state.busy = false;
      refreshSend();
    }
  }
  sendBtn.addEventListener('click', send);

  /* ---------------- uploads from the composer ---------------- */
  function pickFiles() {
    app.pickFiles({
      onStart: function (file) { app.toast(t('stUploading', { pct: 0 })); },
      onProgress: function (file, pct) {
        var msg = document.querySelector('.toasts .toast:last-child span');
        if (msg) msg.textContent = file.name + ' · ' + pct + '%';
      },
      onDone: function (file, document_) {
        app.toast(document_.filename + ' · ' + t('uploadDone'));
      },
      onRejected: function (file, problem) { app.toast(file.name + ' · ' + problem.text, 'err'); },
      onFailed: function (file, err, text) { app.toast(file.name + ' · ' + text, 'err'); }
    });
  }
  clip.addEventListener('click', pickFiles);
  document.getElementById('upload-btn').addEventListener('click', pickFiles);

  /* ---------------- opening an existing conversation ---------------- */
  async function load() {
    var id = idFromUrl();
    if (!id) { refreshSend(); return; }
    state.id = id;
    hideEmpty();
    var loading = app.el('div', { class: 'thinking' });
    loading.innerHTML = '<span class="spinner" style="width:12px;height:12px"></span>';
    loading.appendChild(app.el('span', { text: t('loadingChat') }));
    thread.appendChild(loading);

    try {
      var data = await window.api.conversation(id);
      loading.remove();
      var title = app.titleOf(data.conversation && data.conversation.title);
      setTitle(title);
      var messages = data.messages || [];
      messages.forEach(function (message) {
        if (message.role === 'user') appendUser(message.content);
        else appendAnswer({ answer: message.content, citations: message.citations || [] }, message.created_at);
      });
      /* The backend stores the question before it asks the graph, so a failed turn leaves a
         question with no answer behind it. Say so instead of showing a question that looks ignored. */
      var last = messages[messages.length - 1];
      if (last && last.role === 'user') {
        thread.appendChild(app.el('p', { class: 'meta', text: t('unanswered') }));
      }
      scrollDown();
    } catch (err) {
      loading.remove();
      if (err.status === 401) { app.sessionLost(); return; }
      if (err.status === 404) { showBanner('err', t('chatNotFound')); return; }
      var info = app.errorInfo(err);
      showBanner(info.kind === 'other' ? 'err' : info.kind === 'warn' ? 'warn' : 'info', info.text);
    }
    refreshSend();
  }

  load();
})();
