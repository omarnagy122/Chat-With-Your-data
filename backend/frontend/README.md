# Chat with Your Data — frontend

Plain HTML, CSS and JavaScript. No build step, no framework, no dependencies, no CDN: the fonts are
in the folder. Every screen is wired to an endpoint that exists in the backend source (API 0.2.0).

```
frontend/
  index.html            redirects to chat.html
  signup.html           create your account
  signin.html           sign in, with the way to a reset
  forgot-password.html  ask for a reset link
  reset-password.html   set a new password from the link's ?token=
  chat.html             the chat: empty state, question streamed in, answer with sources
  files.html            the library: paged list, upload, drop, progress, rename, delete
  history.html          past conversations: paged list, rename, delete
  settings.html         language, theme, account, sign out
  states.html           reference sheet of every banner and toast the app can show
  css/styles.css        all styling: design tokens for light and dark, RTL type block
  js/config.js          where the API lives (one line)
  js/i18n.js            every string, English and Egyptian Arabic
  js/theme.js           light/dark/system and en/ar resolution
  js/api.js             the only file that talks to the backend
  js/app.js             sidebar, toasts, banners, dialogs, uploads, dates and sizes, citations
  js/auth.js            the two auth forms
  js/reset.js           forgot-password.html and reset-password.html
  js/chat.js            chat.html
  js/files.js           files.html
  js/history.js         history.html
  js/settings.js        settings.html
  fonts/                Inter + IBM Plex Sans Arabic
```

## Run it against the backend

**Option A — let the backend serve this folder (recommended, no CORS needed).**
Copy `frontend/` into the backend project and add one line to `app/main.py`, after the routers:

```python
from fastapi.staticfiles import StaticFiles
app.mount("/app", StaticFiles(directory="frontend", html=True), name="app")
```

Then open `http://127.0.0.1:8000/app/`. `js/config.js` already points at the same origin, so nothing
else changes. The backend builds password-reset links from `APP_BASE_URL`, whose default is
`http://127.0.0.1:8000/app`, which is exactly this mount.

**Option B — serve the frontend on its own port** (for example `python3 -m http.server 5500` inside
this folder), then set `apiBase` in `js/config.js` to the API origin **and** add CORS to the backend,
which has none. Set `APP_BASE_URL` to that same origin so the reset link comes back to this folder.

## Endpoints used, and where each one comes from

| Call | Screen | Source |
| --- | --- | --- |
| `POST /auth/register` `{email, password}` → `201` | sign-up | `app/routers/auth.py` |
| `POST /auth/login` `{email, password}` → `{access_token, refresh_token, token_type}` | sign-up, sign-in | same |
| `POST /auth/refresh` `{refresh_token}` (rotates) | everywhere, on an expired access token | same |
| `POST /auth/logout` `{refresh_token}` | settings | same |
| `POST /auth/forgot-password` `{email}` → `{detail, reset_url?}` | forgot-password | same |
| `POST /auth/reset-password` `{token, password}` → `{detail}` | reset-password | same |
| `GET /documents?limit=&offset=` → `{items, total, limit, offset, has_more}` | files | `app/routers/documents.py` |
| `POST /documents` multipart, field `file` → `201 DocumentOut` | files, chat paperclip | same |
| `PATCH /documents/{id}` `{filename}` → `200 DocumentOut` | files | same |
| `DELETE /documents/{id}` → `204` | files | same |
| `POST /conversations` `{title?}` → `201 ConversationOut` | chat, first question | `app/routers/conversations.py` |
| `GET /conversations?limit=&offset=` → page of `ConversationSummary` | sidebar, history | same |
| `GET /conversations/{id}` → `{conversation, messages[]}` | chat | same |
| `PATCH /conversations/{id}` `{title}` → `200 ConversationOut` | history | same |
| `DELETE /conversations/{id}` → `204` | history | same |
| `POST /conversations/{id}/messages/stream` → SSE frames | chat | `app/streaming.py` |
| `POST /conversations/{id}/messages` `{content}` → `AnswerOut` | kept in `api.js`, not used by a screen | `app/routers/conversations.py` |
| `GET /health` | — | `app/main.py` |

`ConversationSummary` carries `message_count`, `last_message_at` and `last_source`, so History shows
real numbers from the list call itself.

Error mapping uses the backend's own answers, not invented ones:

- `409` on sign-up → "That email already has an account." under the email field
- `422` from pydantic → under the field named in `loc`
- `401` on login → red banner, password field cleared
- `403` → "This account is closed."
- `429` on a question → warning banner with a live countdown from the `Retry-After` header, send blocked until it clears, the question kept in the box
- `503` → "The assistant is unavailable right now. Your files are safe." (the backend's own message is in the banner's tooltip)
- upload `415` / `413` / `409` / `422` → the file's row or a toast, with the backend's reason mapped to the user's language
- rename `409` (name taken) and `422` (empty, a path, or a different extension) → a toast that says which
- `400` on reset → "That reset link is invalid or has expired; ask for a new one."
- any network failure → "No connection. Your question is saved here until you're back."

## Decisions worth knowing

- **A conversation still gets its title when it is created.** `PATCH /conversations/{id}` exists now,
  but the chat still sends the first question (60 characters) at creation, so a new chat is named
  immediately instead of waiting for a second call. History can rename it afterwards, and a title
  cleared there shows "New chat" in the interface language, not an English placeholder.
- **History no longer enriches anything.** The old build fetched `GET /conversations/{id}` for its
  first 20 rows to count turns; the list now carries the count, the newest turn and the last cited
  source, so those calls are gone.
- **Paging is "load more", not numbered pages.** The backend returns `total` and `has_more`, so Files
  and History ask for 20 rows and add another 20 when the button is pressed. The header reads
  "20 of 63 files" while there is more, and the exact count with the total size once everything is
  loaded (the size of the whole library is only known then).
- **The answer is streamed and then replaced.** `chat.js` reads the SSE stream with
  `fetch` + `response.body.getReader()` (EventSource cannot send a POST or an Authorization header),
  draws the `token` deltas, and swaps in the `answer` frame, which is authoritative because verify
  can replace a draft. `progress` nodes change the waiting line ("Searching your files…", "Checking
  the answer…"). A `429` or `503` arrives as ordinary JSON before the first frame, so it goes through
  the same banners as before.
- **Delete asks first.** A file or a chat is removed only after a dialog that names the consequence,
  in the page's language, instead of the browser's `confirm`.
- **Rename is in place.** The pencil turns the name into an input with the extension left out of the
  selection; Enter saves, Escape cancels. The backend refuses a different extension and a duplicate
  name, and those answers are shown as they are.
- **Citation chips are read defensively.** `citations` is `list[dict]` from the rag graph; the API now
  strips the stored hash prefix, so `document` is the uploaded name. The app still looks for
  `document|source|filename|file|name`, `page|row|location`, `relevance|score` and
  `snippet|text|preview|content`, and shows only what it finds.
- **Answers are text.** `[1]`-style markers become markers only when the backend sent that many
  citations. Answer text is inserted as text nodes, never as HTML.
- **A question with no answer is marked.** The backend stores the question before it calls the graph,
  so a failure leaves a question behind. Reopening that conversation says "The assistant did not
  answer this one."
- **The reset link is shown only in development.** `POST /auth/forgot-password` returns `reset_url`
  only when the server runs with `DEBUG` on and `EMAIL_SENDER=console`. The page shows it in a box
  marked as a development link, so the flow can be walked without a mailbox; in any other setup the
  page says one sentence and nothing else, which is also the answer for an address with no account.
- **Tokens live in localStorage**, because the API returns them in the response body and sets no
  cookie. Any XSS on this origin can read them, so keep the pages free of untrusted HTML. Moving to
  httpOnly cookies is a backend change.
- **Language and theme** resolve as: `?theme=` / `?lang=` in the URL, then the choice saved on the
  device, then the device setting. Settings writes the saved choice.
- **Files are checked twice**: the browser refuses a wrong suffix or anything over 20 MiB before it
  uploads, and the backend's 413/415/409/422 are still handled because a client check is not a
  guarantee.

## What the backend still cannot do

Nothing in the UI fakes these; the screens either omit them or say so.

- No download of a stored file, and no re-index of one: deleting and uploading again is the only way
  to rebuild a file whose `status` is `failed`.
- No `GET /auth/me` and no profile fields, no password *change* for a signed-in user (only the reset
  flow), no email verification, no account deletion. Settings shows the address kept from sign-in and
  says the rest does not exist.
- No search endpoint for conversations: History filters the rows it has loaded, so a search only sees
  the pages fetched so far.
- Access tokens cannot be revoked one by one. Sign-out kills the refresh token, and the access token
  lives out its remaining 15 minutes. A password reset is the one action that bumps
  `token_version` and kills live access tokens too.
- Uploads accept `.pdf`, `.xlsx` and `.xls` only (`ACCEPTED_UPLOAD_SUFFIXES`), 20 MiB
  (`MAX_UPLOAD_BYTES`), one file per request, and a file with no readable text is refused with 422.
- There is no mail sender in the project. The reset mail goes to the log with `EMAIL_SENDER=console`;
  `smtp` exists behind the same seam and needs `SMTP_*` settings.

## How this was tested

The real backend needs FastAPI, Postgres and the separate `rag` package, none of which are on the
machine this was built on, so the app was run against `mockapi.py` (kept outside this folder): a
standard-library server that ports `auth.py`, `documents.py`, `conversations.py` and `streaming.py`
for API 0.2.0 — same paths, payloads, status codes, detail strings, page envelope, rename and delete
rules, SSE frame names, scrypt hashing, rotating refresh tokens, the 20 MiB and suffix rules, the
duplicate-sha 409, the reset flow with the console sender, and the 3-per-60-second question limit with
`Retry-After` — and serves this folder same-origin.

Checked against that mock, all passing:

- the two list endpoints answer a page object; page 1 of 25 files holds 20 with `has_more`, page 2
  holds 5; `limit=500` is a 422
- conversation rows carry `message_count`, `last_message_at` and `last_source`, with real values
- `PATCH /documents` renames; a different extension is 422, a taken name 409, a path 422;
  `DELETE` answers 204 and the row is gone from the next page
- `PATCH /conversations` renames, an empty title is 422, `null` clears it; `DELETE` answers 204
- the stream sends `open`, `progress`, `token`…, `answer`, `done`; the answer frame carries three
  citations named after the uploaded files; a draft that verify throws away comes back `replaced: true`
- forgot-password returns the development link, answers the same for an unknown address, the link
  works once, the new password signs in, and the old refresh token is dead afterwards
- in the browser: Files and History page with "load more", the header counts, inline rename, the
  delete dialog, a question streamed in token by token and then replaced by the stored answer with
  its citation chips, the Arabic and dark variants, and the two reset screens

Not exercised at all: the real server. Its CORS or StaticFiles setup, its database, its session
table, its rate limiter, its alembic revision `0002`, and the real graph's citations and streaming
were never run. Three things in the mock are simulated and marked in its header: file text extraction
is a byte heuristic instead of pdfplumber/openpyxl, the answer is a canned generator with the citation
shape the spec describes, and a question containing "replace" returns the not-found answer with
`replaced: true` so that branch can be seen. Run the app against uvicorn before trusting it.

## Design

The tokens, type scale, spacing, states and copy are the approved designs, unchanged: one accent
(`#0E7C66`, lifting to `#4FD1B5` in dark), three status colours, light and dark, Latin and Arabic.
