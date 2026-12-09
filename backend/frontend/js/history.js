/* The History screen, wired to the API as it is now:
     GET    /conversations?limit=&offset=  one page {items, total, limit, offset, has_more}, and each
                                           row already carries message_count, last_message_at and
                                           last_source, so no per-conversation call is needed
     PATCH  /conversations/{id}            {"title": "..."} to rename, {"title": null} to clear
     DELETE /conversations/{id}            204, and its turns go with it */
(function () {
  'use strict';

  if (!window.app.requireSession()) return;

  var app = window.app;
  var t = window.i18n.t;

  var groupsNode = document.getElementById('groups');
  var countNode = document.getElementById('count');
  var emptyNode = document.getElementById('empty');
  var search = document.getElementById('search');
  var wrap = document.querySelector('.hwrap');

  app.shell({ active: 'history' });

  var PAGE_SIZE = 20;
  var state = { rows: [], total: 0, hasMore: false, busy: false };
  var more = null;

  function rowFrom(conversation) {
    return {
      id: conversation.id,
      title: app.titleOf(conversation.title),
      rawTitle: conversation.title || '',
      updated: conversation.last_message_at || conversation.updated_at || conversation.created_at,
      count: typeof conversation.message_count === 'number' ? conversation.message_count : null,
      source: conversation.last_source || ''
    };
  }

  function subtitle(row) {
    var parts = [];
    if (row.count !== null) parts.push(window.i18n.count('messagesN', row.count));
    parts.push(app.date(row.updated));
    if (row.source) parts.push(row.source);
    return parts.join(' · ');
  }

  function iconButton(icon, label, onClick) {
    var button = app.el('button', { class: 'ract', type: 'button', title: label, 'aria-label': label });
    button.innerHTML = app.icon(icon, 13);
    button.addEventListener('click', function (event) {
      event.preventDefault();
      event.stopPropagation();
      onClick();
    });
    return button;
  }

  /* ---- one row: the link, then rename and delete ---- */
  function nodeFor(row) {
    var wrapRow = app.el('div', { class: 'hrow', 'data-id': row.id });
    var link = app.el('a', { class: 'htxt', href: 'chat.html?c=' + encodeURIComponent(row.id) });
    var text = app.el('div', { class: 'txt' });
    var title = app.el('div', { class: 't', text: row.title });
    text.appendChild(title);
    text.appendChild(app.el('div', { class: 'm', text: subtitle(row) }));
    link.appendChild(text);
    var chev = app.el('span', { class: 'chev' });
    chev.innerHTML = app.icon('chev', 15);
    link.appendChild(chev);
    wrapRow.appendChild(link);

    var acts = app.el('span', { class: 'racts' });
    acts.appendChild(iconButton('pencil', t('renameChat'), function () {
      beginRename(row, wrapRow, title, acts);
    }));
    acts.appendChild(iconButton('trash', t('delete'), function () { askDelete(row, wrapRow); }));
    wrapRow.appendChild(acts);
    return wrapRow;
  }

  function beginRename(row, wrapRow, titleNode, acts) {
    if (wrapRow.querySelector('.reninput')) return;
    var input = app.el('input', {
      class: 'reninput', type: 'text', value: row.rawTitle || row.title, maxlength: '200',
      'aria-label': t('renameChat')
    });
    var saving = false;

    function restore() {
      acts.textContent = '';
      acts.appendChild(iconButton('pencil', t('renameChat'), function () {
        beginRename(row, wrapRow, titleNode, acts);
      }));
      acts.appendChild(iconButton('trash', t('delete'), function () { askDelete(row, wrapRow); }));
    }

    function stop() {
      if (saving) return;
      input.replaceWith(titleNode);
      restore();
    }

    async function commit() {
      var title = input.value.trim();
      if (saving) return;
      if (!title || title === row.rawTitle) { stop(); return; }
      saving = true;
      try {
        var updated = await window.api.renameConversation(row.id, title);
        row.rawTitle = updated.title || '';
        row.title = app.titleOf(updated.title);
        titleNode.textContent = row.title;
        saving = false;
        stop();
        app.toast(t('renamed'));
      } catch (err) {
        saving = false;
        if (err.status === 401) { app.sessionLost(); return; }
        app.toast(t('renameFailed', { detail: err.message || ('HTTP ' + err.status) }), 'err');
        input.focus();
        input.select();
      }
    }

    input.addEventListener('keydown', function (event) {
      if (event.key === 'Enter') { event.preventDefault(); commit(); }
      else if (event.key === 'Escape') { event.preventDefault(); stop(); }
    });

    titleNode.replaceWith(input);
    acts.textContent = '';
    acts.appendChild(iconButton('check', t('save'), function () { commit(); }));
    acts.appendChild(iconButton('x', t('cancel'), function () { stop(); }));
    input.focus();
    input.select();
  }

  function askDelete(row, wrapRow) {
    app.confirm({
      title: t('deleteChatTitle'),
      body: t('deleteChatBody'),
      onConfirm: async function () {
        try {
          await window.api.deleteConversation(row.id);
          wrapRow.remove();
          state.rows = state.rows.filter(function (item) { return item.id !== row.id; });
          state.total = Math.max(0, state.total - 1);
          app.toast(t('deleted'));
          refreshCount();
          render();
          if (!state.rows.length && state.hasMore) load(true);
        } catch (err) {
          if (err.status === 401) { app.sessionLost(); return; }
          app.toast(t('deleteFailed', { detail: err.message || ('HTTP ' + err.status) }), 'err');
        }
      }
    });
  }

  function refreshCount() {
    if (!state.total) { countNode.textContent = ''; return; }
    countNode.textContent = state.hasMore
      ? t('chatsCountPartial', { shown: state.rows.length, total: state.total })
      : window.i18n.count('chatsCount', state.rows.length);
  }

  function renderMore() {
    if (more) { more.remove(); more = null; }
    if (!state.hasMore) return;
    more = app.el('button', { class: 'loadmore', type: 'button', text: t('loadMore') });
    more.addEventListener('click', function () { load(false); });
    groupsNode.appendChild(more);
  }

  function render() {
    var needle = search.value.trim().toLowerCase();
    var shown = state.rows.filter(function (row) {
      return !needle || row.title.toLowerCase().indexOf(needle) !== -1;
    });

    groupsNode.textContent = '';
    emptyNode.hidden = state.rows.length !== 0;
    refreshCount();

    if (!shown.length) {
      if (state.rows.length) {
        groupsNode.appendChild(app.el('div', { class: 'glabel', text: t('searchPh') }));
        groupsNode.appendChild(app.el('div', { class: 'empty-state', text: t('noChats') }));
      }
      renderMore();
      return;
    }

    var today = new Date();
    var buckets = [[t('today'), []], [t('earlier'), []]];
    shown.forEach(function (row) {
      var when = new Date(row.updated);
      (isNaN(when) || app.sameDay(when, today) ? buckets[0][1] : buckets[1][1]).push(row);
    });

    buckets.forEach(function (bucket) {
      if (!bucket[1].length) return;
      groupsNode.appendChild(app.el('div', { class: 'glabel', text: bucket[0] }));
      bucket[1].forEach(function (row) { groupsNode.appendChild(nodeFor(row)); });
    });
    renderMore();
  }

  async function load(reset) {
    if (state.busy) return;
    state.busy = true;
    if (more) { more.disabled = true; more.textContent = t('loadingHistory'); }
    try {
      var offset = reset ? 0 : state.rows.length;
      var result = await window.api.conversations({ limit: PAGE_SIZE, offset: offset });
      var items = (result.items || []).map(rowFrom);
      state.rows = reset ? items : state.rows.concat(items);
      state.total = Number(result.total) || state.rows.length;
      state.hasMore = !!result.has_more;
      render();
    } catch (err) {
      if (err.status === 401) { app.sessionLost(); return; }
      var info = app.errorInfo(err);
      groupsNode.appendChild(app.banner({ kind: 'err', text: info.text }));
    } finally {
      state.busy = false;
      if (more) { more.disabled = false; more.textContent = t('loadMore'); }
    }
  }

  search.addEventListener('input', render);
  load(true);
})();
