/* The only place that talks to the backend.

   Endpoints are the ones in the backend source, not invented:
     app/routers/auth.py
       POST /auth/register  {email, password}                 -> 201 {"detail": "account created; sign in"}
       POST /auth/login     {email, password}                 -> 200 {access_token, refresh_token, token_type}
       POST /auth/refresh   {refresh_token}                   -> 200 {access_token, refresh_token}  (rotates)
       POST /auth/logout    {refresh_token}                   -> 200 {"detail": "signed out"}
     app/routers/documents.py
       GET  /documents                                        -> 200 [DocumentOut]  newest first
       POST /documents      multipart, field named "file"      -> 201 DocumentOut
                                                               415 unsupported suffix, 413 over 20 MiB,
                                                               409 same sha256, 422 no readable text
     app/routers/conversations.py
       POST /conversations  {title?}                           -> 201 ConversationOut
       GET  /conversations                                     -> 200 [ConversationOut]  newest first
       GET  /conversations/{id}                                -> 200 {conversation, messages[]}
       POST /conversations/{id}/messages {content}             -> 200 {answer, route, tokens_in, tokens_out, citations}
                                                               429 with Retry-After, 503 when the assistant is down
     app/main.py
       GET  /health                                           -> 200 {status, rag_configured}

   The access token lives 15 minutes and the refresh token 30 days. Every refresh returns a new
   refresh token and kills the old one, so the pair is always replaced as a whole.

   Tokens are kept in localStorage because the API hands them to the browser in the response body:
   there is no cookie to rely on. That means an XSS on this origin can read them, so keep the pages
   free of untrusted HTML. Moving to httpOnly cookies is a backend change (see README). */
(function () {
  'use strict';

  var BASE = (window.APP_CONFIG && window.APP_CONFIG.apiBase) || '';
  var TOKENS_KEY = 'cwyd.tokens';
  var EMAIL_KEY = 'cwyd.email';

  function readTokens() {
    try {
      var raw = window.localStorage.getItem(TOKENS_KEY);
      if (!raw) return null;
      var parsed = JSON.parse(raw);
      return parsed && parsed.access_token ? parsed : null;
    } catch (e) { return null; }
  }
  function saveTokens(pair) {
    try {
      window.localStorage.setItem(TOKENS_KEY, JSON.stringify({
        access_token: pair.access_token,
        refresh_token: pair.refresh_token
      }));
    } catch (e) { /* private mode: the session lasts one page */ }
  }
  function clearTokens() {
    try {
      window.localStorage.removeItem(TOKENS_KEY);
      window.localStorage.removeItem(EMAIL_KEY);
    } catch (e) { /* nothing to clear */ }
  }
  function setEmail(value) {
    try { window.localStorage.setItem(EMAIL_KEY, value || ''); } catch (e) { /* ignore */ }
  }
  function getEmail() {
    try { return window.localStorage.getItem(EMAIL_KEY) || ''; } catch (e) { return ''; }
  }

  /* FastAPI puts the message in "detail": a string for our own HTTPExceptions, a list of
     field errors for a 422 from pydantic. */
  function detailOf(data) {
    if (!data) return '';
    if (typeof data.detail === 'string') return data.detail;
    if (Array.isArray(data.detail)) {
      return data.detail.map(function (item) { return item && item.msg ? item.msg : ''; }).join('; ');
    }
    return '';
  }

  function offlineError() {
    var err = new Error('offline');
    err.code = 'offline';
    return err;
  }

  function httpError(status, data, headers) {
    var err = new Error(detailOf(data) || ('HTTP ' + status));
    err.status = status;
    err.data = data;
    err.retryAfter = headers ? headers.get('Retry-After') : null;
    return err;
  }

  async function request(path, options) {
    var opts = options || {};
    var headers = { 'Accept': 'application/json' };
    if (opts.token) headers['Authorization'] = 'Bearer ' + opts.token;
    if (opts.body !== undefined) headers['Content-Type'] = 'application/json';

    var response;
    try {
      response = await fetch(BASE + path, {
        method: opts.method || 'GET',
        headers: headers,
        body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
        mode: 'cors',
        credentials: 'omit'
      });
    } catch (networkError) {
      throw offlineError();
    }

    var text = await response.text();
    var data = null;
    if (text) { try { data = JSON.parse(text); } catch (e) { data = null; } }

    if (!response.ok) throw httpError(response.status, data, response.headers);
    return data;
  }

  /* A multipart upload through XHR, because fetch cannot report upload progress. */
  function upload(file, options) {
    var opts = options || {};
    return new Promise(function (resolve, reject) {
      var pair = readTokens();
      if (!pair) {
        var missing = new Error('no session');
        missing.status = 401;
        reject(missing);
        return;
      }
      var form = new FormData();
      form.append('file', file, file.name);

      var xhr = new XMLHttpRequest();
      xhr.open('POST', BASE + '/documents', true);
      xhr.setRequestHeader('Accept', 'application/json');
      xhr.setRequestHeader('Authorization', 'Bearer ' + pair.access_token);
      if (xhr.upload && opts.onProgress) {
        xhr.upload.onprogress = function (event) {
          if (event.lengthComputable) opts.onProgress(Math.round((event.loaded / event.total) * 100));
        };
      }
      xhr.onerror = function () { reject(offlineError()); };
      xhr.onabort = function () { reject(offlineError()); };
      xhr.onload = function () {
        var data = null;
        try { data = xhr.responseText ? JSON.parse(xhr.responseText) : null; } catch (e) { data = null; }
        if (xhr.status >= 200 && xhr.status < 300) { resolve(data); return; }
        var err = new Error(detailOf(data) || ('HTTP ' + xhr.status));
        err.status = xhr.status;
        err.data = data;
        reject(err);
      };
      xhr.send(form);
    });
  }

  var api = {
    request: request,
    detailOf: detailOf,
    tokens: readTokens,
    saveTokens: saveTokens,
    clearTokens: clearTokens,
    setEmail: setEmail,
    getEmail: getEmail,
    hasSession: function () { return !!readTokens(); },

    register: function (email, password) {
      return request('/auth/register', { method: 'POST', body: { email: email, password: password } });
    },
    login: function (email, password) {
      return request('/auth/login', { method: 'POST', body: { email: email, password: password } });
    },
    refresh: function (refreshToken) {
      return request('/auth/refresh', { method: 'POST', body: { refresh_token: refreshToken } });
    },
    logout: function (refreshToken) {
      return request('/auth/logout', { method: 'POST', body: { refresh_token: refreshToken } });
    },
    health: function () { return request('/health'); },

    /* Exchange the refresh token for a new pair, or return null when the session is gone. */
    rotate: async function () {
      var current = readTokens();
      if (!current || !current.refresh_token) return null;
      try {
        var next = await api.refresh(current.refresh_token);
        saveTokens(next);
        return readTokens();
      } catch (err) {
        clearTokens();
        return null;
      }
    },

    /* A bearer call that survives one expired access token: the 401 triggers a rotation and the
       request is replayed once with the new token. A second 401 means the session is over. */
    authed: async function (path, options) {
      var opts = options || {};
      var pair = readTokens();
      if (!pair) pair = await api.rotate();
      if (!pair) {
        var missing = new Error('no session');
        missing.status = 401;
        throw missing;
      }
      try {
        return await request(path, Object.assign({}, opts, { token: pair.access_token }));
      } catch (err) {
        if (err.status !== 401) throw err;
        var fresh = await api.rotate();
        if (!fresh) { err.status = 401; throw err; }
        return await request(path, Object.assign({}, opts, { token: fresh.access_token }));
      }
    },

    /* One page of documents: GET /documents?limit=&offset= answers {items, total, limit, offset,
       has_more}. The upload retries once on an expired access token, like authed(). */
    documents: function (options) {
      return api.authed('/documents' + pageQuery(options));
    },
    renameDocument: function (id, filename) {
      return api.authed('/documents/' + encodeURIComponent(id),
                        { method: 'PATCH', body: { filename: filename } });
    },
    deleteDocument: function (id) {
      return api.authed('/documents/' + encodeURIComponent(id), { method: 'DELETE' });
    },
    upload: async function (file, options) {
      try {
        return await upload(file, options);
      } catch (err) {
        if (err.status !== 401) throw err;
        var fresh = await api.rotate();
        if (!fresh) throw err;
        return await upload(file, options);
      }
    },

    /* Conversations. */
    createConversation: function (title) {
      var body = {};
      if (title) body.title = String(title).slice(0, 200);
      return api.authed('/conversations', { method: 'POST', body: body });
    },
    conversations: function (options) { return api.authed('/conversations' + pageQuery(options)); },
    renameConversation: function (id, title) {
      return api.authed('/conversations/' + encodeURIComponent(id),
                        { method: 'PATCH', body: { title: title } });
    },
    deleteConversation: function (id) {
      return api.authed('/conversations/' + encodeURIComponent(id), { method: 'DELETE' });
    },
    conversation: function (id) { return api.authed('/conversations/' + encodeURIComponent(id)); },
    ask: function (id, content) {
      return api.authed('/conversations/' + encodeURIComponent(id) + '/messages',
                        { method: 'POST', body: { content: content } });
    },
    /* The same turn as a stream of server-sent events. See askStream below. */
    askStream: function (id, content, handlers) {
      return askStream(id, content, handlers || {});
    },

    /* Password reset. forgotPassword answers the same way whether the address has an account or
       not; reset_url comes back only when the server runs with DEBUG on and the console sender. */
    forgotPassword: function (email) {
      return request('/auth/forgot-password', { method: 'POST', body: { email: email } });
    },
    resetPassword: function (token, password) {
      return request('/auth/reset-password', { method: 'POST', body: { token: token, password: password } });
    },

    /* Seconds until the current access token expires, or null when it cannot be read. */
    accessTokenSecondsLeft: function () {
      var pair = readTokens();
      if (!pair) return null;
      var claims = decodeJwt(pair.access_token);
      if (!claims || !claims.exp) return null;
      return Math.max(0, claims.exp - Math.floor(Date.now() / 1000));
    }
  };

  /* ?limit=&offset=, or nothing when the caller wants the server's own defaults. */
  function pageQuery(options) {
    var opts = options || {};
    var parts = [];
    if (opts.limit) parts.push('limit=' + encodeURIComponent(opts.limit));
    if (opts.offset) parts.push('offset=' + encodeURIComponent(opts.offset));
    return parts.length ? '?' + parts.join('&') : '';
  }

  /* One question as server-sent events, read with fetch and a body reader: EventSource cannot send
     a POST or an Authorization header. The frames are open, progress, token, answer, error, done.
     The answer frame is the one to keep, because verify can replace what was streamed. A 429 or a
     503 arrives as ordinary JSON before the first frame, so it is raised like any other API error. */
  async function askStream(id, content, handlers) {
    var path = '/conversations/' + encodeURIComponent(id) + '/messages/stream';

    async function open(token) {
      var response;
      try {
        response = await fetch(BASE + path, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Accept': 'text/event-stream',
            'Authorization': 'Bearer ' + token
          },
          body: JSON.stringify({ content: content }),
          mode: 'cors',
          credentials: 'omit'
        });
      } catch (networkError) {
        throw offlineError();
      }
      if (!response.ok) {
        var text = await response.text();
        var data = null;
        if (text) { try { data = JSON.parse(text); } catch (e) { data = null; } }
        throw httpError(response.status, data, response.headers);
      }
      return response;
    }

    var pair = readTokens() || await api.rotate();
    if (!pair) {
      var missing = new Error('no session');
      missing.status = 401;
      throw missing;
    }
    var response;
    try {
      response = await open(pair.access_token);
    } catch (err) {
      if (err.status !== 401) throw err;
      var fresh = await api.rotate();
      if (!fresh) throw err;
      response = await open(fresh.access_token);
    }

    var reader = response.body.getReader();
    var decoder = new TextDecoder();
    var buffer = '';
    var out = { answer: null, error: null };

    function dispatch(raw) {
      var name = 'message';
      var dataLine = '';
      raw.split('\n').forEach(function (line) {
        if (line.indexOf('event:') === 0) name = line.slice(6).trim();
        else if (line.indexOf('data:') === 0) dataLine += line.slice(5).trim();
      });
      var data = {};
      if (dataLine) { try { data = JSON.parse(dataLine); } catch (e) { data = {}; } }
      if (name === 'token') { if (handlers.onToken) handlers.onToken(data.delta || ''); }
      else if (name === 'progress') { if (handlers.onProgress) handlers.onProgress(data.node || ''); }
      else if (name === 'open') { if (handlers.onOpen) handlers.onOpen(data); }
      else if (name === 'answer') { out.answer = data; if (handlers.onAnswer) handlers.onAnswer(data); }
      else if (name === 'error') { out.error = data.detail || ''; if (handlers.onError) handlers.onError(data.detail || ''); }
      else if (name === 'done') { if (handlers.onDone) handlers.onDone(); }
    }

    while (true) {
      var step = await reader.read();
      if (step.done) break;
      buffer += decoder.decode(step.value, { stream: true });
      var cut;
      while ((cut = buffer.indexOf('\n\n')) !== -1) {
        var frame = buffer.slice(0, cut);
        buffer = buffer.slice(cut + 2);
        if (frame.trim()) dispatch(frame);
      }
    }
    if (buffer.trim()) dispatch(buffer);
    return out;
  }

  function decodeJwt(token) {
    try {
      var part = token.split('.')[1];
      if (!part) return null;
      var padded = part.replace(/-/g, '+').replace(/_/g, '/');
      while (padded.length % 4) padded += '=';
      return JSON.parse(decodeURIComponent(escape(window.atob(padded))));
    } catch (e) { return null; }
  }

  window.api = api;
})();
