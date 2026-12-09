/* The Files screen, wired to the API as it is now:
     GET    /documents?limit=&offset=   one page {items, total, limit, offset, has_more}
     POST   /documents                  multipart, field "file"; 415 / 413 / 409 / 422 with a detail
     PATCH  /documents/{id}             {"filename": "..."} keeps the extension, 409 on a taken name
     DELETE /documents/{id}             204; the row, the bytes and the cached index go away
   The backend accepts .pdf, .xlsx and .xls up to 20 MiB. */
(function () {
  'use strict';

  if (!window.app.requireSession()) return;

  var app = window.app;
  var t = window.i18n.t;

  var table = document.getElementById('table');
  var emptyNode = document.getElementById('empty');
  var countNode = document.getElementById('count');
  var page = document.getElementById('page');
  var dropzone = document.getElementById('dropzone');

  app.shell({ active: 'files' });

  var PAGE_SIZE = 20;
  var state = { items: [], total: 0, hasMore: false, busy: false };
  var more = null;

  function kindOf(name) {
    return (name || '').toLowerCase().slice(-4) === '.pdf' ? 'pdf' : 'sheet';
  }
  function kindIcon(name) {
    var node = app.el('span');
    node.innerHTML = app.icon(kindOf(name) === 'pdf' ? 'pdf' : 'sheet', 15);
    node.style.color = kindOf(name) === 'pdf' ? 'var(--pdf)' : 'var(--sheet)';
    node.style.flex = 'none';
    return node;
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

  /* ---- one row ---- */
  function rowFor(document_) {
    var row = app.el('div', { class: 'trow', 'data-id': document_.id });
    var size = app.el('div', { class: 'sz', text: app.bytes(document_.bytes) });
    var status = app.el('div');
    status.appendChild(app.statusBadge(document_.status));
    var when = app.el('div', { class: 'dt', text: app.date(document_.created_at) });

    var cell = app.el('div', { class: 'nm' + (document_.status === 'failed' ? ' col' : '') });
    var line = app.el('div', { class: 'nline' });
    line.appendChild(kindIcon(document_.filename));
    var label = app.el('span', { class: 'nl', text: document_.filename, title: document_.filename });
    line.appendChild(label);
    var acts = app.el('span', { class: 'racts' });
    acts.appendChild(iconButton('pencil', t('renameFile'), function () {
      beginRename(document_, row, line, label, acts);
    }));
    acts.appendChild(iconButton('trash', t('delete'), function () { askDelete(document_, row); }));
    line.appendChild(acts);
    cell.appendChild(line);
    if (document_.status === 'failed') {
      /* `failed` means the index could not be built. The backend keeps the row and the reason only
         reaches the server log, so say what is known and nothing more. */
      cell.appendChild(app.el('div', { class: 'reason', text: t('failedReason') }));
    }

    row.appendChild(cell);
    row.appendChild(size);
    row.appendChild(status);
    row.appendChild(when);
    return row;
  }

  /* ---- rename, in place ---- */
  function beginRename(document_, row, line, label, acts) {
    if (row.querySelector('.reninput')) return;
    var input = app.el('input', {
      class: 'reninput', type: 'text', value: document_.filename, maxlength: '255',
      'aria-label': t('renameFile')
    });
    var saving = false;

    var save = iconButton('check', t('save'), function () { commit(); });
    var cancel = iconButton('x', t('cancel'), function () { stop(); });

    function stop() {
      if (saving) return;
      input.replaceWith(label);
      acts.textContent = '';
      acts.appendChild(iconButton('pencil', t('renameFile'), function () {
        beginRename(document_, row, line, label, acts);
      }));
      acts.appendChild(iconButton('trash', t('delete'), function () { askDelete(document_, row); }));
    }

    async function commit() {
      var name = input.value.trim();
      if (saving) return;
      if (!name || name === document_.filename) { stop(); return; }
      saving = true;
      row.classList.add('saving');
      try {
        var updated = await window.api.renameDocument(document_.id, name);
        document_.filename = updated.filename;
        label.textContent = updated.filename;
        label.title = updated.filename;
        saving = false;
        row.classList.remove('saving');
        stop();
        app.toast(t('renamed'));
      } catch (err) {
        saving = false;
        row.classList.remove('saving');
        if (err.status === 401) { app.sessionLost(); return; }
        app.toast(t('renameFailed', { detail: renameProblem(err, document_.filename) }), 'err');
        input.focus();
        input.select();
      }
    }

    input.addEventListener('keydown', function (event) {
      if (event.key === 'Enter') { event.preventDefault(); commit(); }
      else if (event.key === 'Escape') { event.preventDefault(); stop(); }
    });

    label.replaceWith(input);
    acts.textContent = '';
    acts.appendChild(save);
    acts.appendChild(cancel);
    input.focus();
    var dot = document_.filename.lastIndexOf('.');
    input.setSelectionRange(0, dot > 0 ? dot : document_.filename.length);
  }

  /* The backend's own reasons, in the interface language where we have a sentence for it. */
  function renameProblem(err, currentName) {
    if (err.code === 'offline') return t('offline');
    var detail = String(err.message || '');
    if (err.status === 409) return t('nameTaken');
    if (err.status === 422) {
      var suffix = currentName.slice(currentName.lastIndexOf('.'));
      if (detail.indexOf('extension') !== -1) return t('keepExt', { ext: suffix || '—' });
      if (detail.indexOf('path') !== -1) return t('badName');
    }
    return detail || ('HTTP ' + err.status);
  }

  /* ---- delete, behind a question ---- */
  function askDelete(document_, row) {
    app.confirm({
      title: t('deleteFileTitle'),
      body: t('deleteFileBody'),
      onConfirm: async function () {
        try {
          await window.api.deleteDocument(document_.id);
          row.remove();
          state.items = state.items.filter(function (item) { return item.id !== document_.id; });
          state.total = Math.max(0, state.total - 1);
          app.toast(t('deleted'));
          refreshSummary();
          if (!state.items.length && state.hasMore) load(true);
          if (!state.total) { table.hidden = true; emptyNode.hidden = false; }
        } catch (err) {
          if (err.status === 401) { app.sessionLost(); return; }
          app.toast(t('deleteFailed', { detail: err.message || ('HTTP ' + err.status) }), 'err');
        }
      }
    });
  }

  /* ---- header count and the table itself ---- */
  function refreshSummary() {
    if (!state.total) { countNode.textContent = ''; return; }
    if (state.hasMore) {
      countNode.textContent = t('filesCountPartial', { shown: state.items.length, total: state.total });
      return;
    }
    var size = state.items.reduce(function (sum, row) { return sum + (Number(row.bytes) || 0); }, 0);
    countNode.textContent = window.i18n.count('filesCount', state.items.length, { size: app.bytes(size) });
  }

  function renderMore() {
    if (more) { more.remove(); more = null; }
    if (!state.hasMore) return;
    more = app.el('button', { class: 'loadmore', type: 'button', text: t('loadMore') });
    more.addEventListener('click', function () { load(false); });
    page.appendChild(more);
  }

  function render(reset) {
    if (reset) {
      Array.prototype.slice.call(table.querySelectorAll('.trow')).forEach(function (row) { row.remove(); });
      state.items.forEach(function (document_) { table.appendChild(rowFor(document_)); });
    } else {
      /* only the rows of the page that just arrived; the earlier ones are already in the table */
      state.items.slice(-PAGE_SIZE).forEach(function (document_) {
        if (table.querySelector('.trow[data-id="' + document_.id + '"]')) return;
        table.appendChild(rowFor(document_));
      });
    }
    table.hidden = state.items.length === 0;
    emptyNode.hidden = state.items.length !== 0;
    refreshSummary();
    renderMore();
  }

  async function load(reset) {
    if (state.busy) return;
    state.busy = true;
    if (more) { more.disabled = true; more.textContent = t('loadingFiles'); }
    try {
      var offset = reset ? 0 : state.items.length;
      var result = await window.api.documents({ limit: PAGE_SIZE, offset: offset });
      var items = result.items || [];
      state.items = reset ? items : state.items.concat(items);
      state.total = Number(result.total) || state.items.length;
      state.hasMore = !!result.has_more;
      render(reset);
    } catch (err) {
      if (err.status === 401) { app.sessionLost(); return; }
      var info = app.errorInfo(err);
      if (!page.querySelector('.bar')) {
        page.insertBefore(app.banner({ kind: 'err', text: info.text }), page.firstChild);
      }
      emptyNode.hidden = true;
      table.hidden = true;
    } finally {
      state.busy = false;
      if (more) { more.disabled = false; more.textContent = t('loadMore'); }
    }
  }

  /* ---- uploads: one row per file while it goes, then the backend's own row ---- */
  function uploadRow(file) {
    var row = app.el('div', { class: 'trow' });
    var nameCell = app.el('div', { class: 'nm' });
    nameCell.appendChild(kindIcon(file.name));
    var column = app.el('div', { style: 'min-width:0;flex:1' });
    column.appendChild(app.el('span', { class: 'nl', text: file.name, title: file.name }));
    var progress = app.el('div', { class: 'prog' });
    var bar = app.el('i');
    progress.appendChild(bar);
    column.appendChild(progress);
    nameCell.appendChild(column);
    row.appendChild(nameCell);
    row.appendChild(app.el('div', { class: 'sz', text: app.bytes(file.size) }));
    var status = app.el('div');
    status.appendChild(app.statusBadge('uploading'));
    row.appendChild(status);
    row.appendChild(app.el('div', { class: 'dt', text: app.date(new Date().toISOString()) }));
    table.appendChild(row);
    table.hidden = false;
    emptyNode.hidden = true;
    return {
      setProgress: function (pct) {
        bar.style.width = Math.max(3, pct) + '%';
        var badge = status.querySelector('.badge');
        if (badge) badge.textContent = t('stUploading', { pct: pct });
      },
      remove: function () { row.remove(); }
    };
  }

  function startUploads(files) {
    var list = Array.prototype.slice.call(files || []);
    if (!list.length) return;
    list.forEach(function (file) {
      var problem = app.checkFile(file);
      if (problem) { app.toast(file.name + ' · ' + problem.text, 'err'); return; }
      var row = uploadRow(file);
      window.api.upload(file, { onProgress: function (pct) { row.setProgress(pct); } })
        .then(function (document_) {
          row.remove();
          app.toast(document_.filename + ' · ' + t('uploadDone'));
          load(true);
        })
        .catch(function (err) {
          row.remove();
          if (err.status === 401) { app.sessionLost(); return; }
          app.toast(file.name + ' · ' + app.uploadProblem(err), 'err');
          if (err.status === 422) load(true);
        });
    });
  }

  var input = app.el('input', { type: 'file', accept: '.pdf,.xlsx,.xls', multiple: true, class: 'sr-only' });
  document.body.appendChild(input);
  input.addEventListener('change', function () {
    startUploads(input.files);
    input.value = '';
  });

  document.getElementById('upload-btn').addEventListener('click', function () { input.click(); });
  dropzone.addEventListener('click', function () { input.click(); });

  ['dragenter', 'dragover'].forEach(function (name) {
    dropzone.addEventListener(name, function (event) {
      event.preventDefault();
      dropzone.classList.add('drag');
    });
  });
  ['dragleave', 'dragend'].forEach(function (name) {
    dropzone.addEventListener(name, function () { dropzone.classList.remove('drag'); });
  });
  dropzone.addEventListener('drop', function (event) {
    event.preventDefault();
    dropzone.classList.remove('drag');
    startUploads(event.dataTransfer && event.dataTransfer.files);
  });

  load(true);
})();
