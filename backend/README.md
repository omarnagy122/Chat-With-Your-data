# backend

The backend for Chat with Your Data: SQLAlchemy 2.0 models, two Alembic migrations, and a
FastAPI layer for auth, documents and conversations, including the event stream an answer can
arrive on. The retrieval and generation come from the `rag` package, not from anything here.

**Bringing the whole thing up for the first time - Postgres, this API, the `rag` package and the
frontend together - is RUN.md, step by step with what each step should print.** This file is the
reference for the endpoints and the decisions behind them.

## Run it locally (zip to a working call)

Needs Python 3.10+ and a local Postgres 16. Linux or macOS shell.

```bash
unzip backend-api-src.zip && cd backend
python3 -m venv ~/.venvs/chatdata && source ~/.venvs/chatdata/bin/activate
pip install -r requirements.txt

createdb -U postgres chatdata          # or in psql: CREATE DATABASE chatdata;

export DATABASE_URL='postgresql+psycopg2://postgres:postgres@localhost:5432/chatdata'
export SECRET_KEY='replace-with-a-long-random-string'
export DATA_DIR="$HOME/.local/share/chatdata"   # uploads and indexes, kept outside the project

alembic upgrade head                   # creates the six tables (0001 then 0002)
uvicorn app.main:app --reload          # serves on http://127.0.0.1:8000
```

Change `postgres:postgres` to your own Postgres user and password. With `DATABASE_URL` and
`SECRET_KEY` unset the app uses the defaults in the table below, which match the example.
Optional variables, each with a working example:

```bash
export GROQ_API_KEY='gsk_...'          # uploads and questions need it
export ASK_RATE_LIMIT=3                # questions per user per window, default 3 per 60 s
export DEBUG=1                         # also hand the reset link back in the response, for testing
export EMAIL_SENDER=console            # the default: the reset link goes to the log
```

Interactive docs: http://127.0.0.1:8000/docs. Quick check: `GET /health`.

The frontend is a separate artifact (`frontend-src.zip`). Unzip it into this directory as
`frontend/` and `app/main.py` serves it at `/app`, same origin as the API, so no CORS is needed;
without that directory nothing is mounted and the API runs alone. RUN.md has the exact command.

### Click-through order in /docs

1. `POST /auth/register` with `{"email": "a@b.com", "password": "password123"}` returns 201
   `{"detail": "account created; sign in"}`. The account is active straight away: there is no
   verification step and no mail. The password needs at least 8 characters. The `email` field is
   validated as an email address (pydantic `EmailStr`, so `/docs` shows format `email`); anything
   else, such as `notanemail` or `a@.com`, returns 422. Addresses are lowercased, so `A@B.com`
   and `a@b.com` are the same account, and a second signup on the same address returns 409.
2. `POST /auth/login` with the same two fields returns `access_token` and `refresh_token`.
   Copy `access_token`.
3. Click the Authorize button (top right; each protected endpoint also shows a padlock) and paste
   the `access_token` value alone, with no "Bearer " prefix, because /docs adds that itself. It then
   applies to every protected endpoint until you click Authorize again and log out.
4. `POST /documents`: choose a `.pdf`, `.xlsx` or `.xls` file in the `file` field. Returns 201
   with a `status`. Any other type returns 415, and a file with no readable text (a scan) returns
   422; in both cases nothing is stored (see Endpoints).
5. `POST /conversations` with `{}` or `{"title": "test"}`. Copy the `id`.
6. `POST /conversations/{id}/messages` with `{"content": "your question"}`.

7. `POST /auth/forgot-password` with `{"email": "a@b.com"}` answers 200 either way, and with the
   default `EMAIL_SENDER=console` and `DEBUG=1` the answer also carries `reset_url`, so the flow can
   be finished in a browser without a mailbox: open it, or take its `token` and post
   `{"token": "...", "password": "newpassword123"}` to `POST /auth/reset-password`. That changes the
   password and ends every session the account had, so the tokens from step 2 stop working and step 2
   has to be repeated.

### Without the rag package or the key

The `rag` package is a separate artifact (`rag-src.zip`), not part of this zip. Without it:
auth, conversations and listing all work; the upload in step 4 is stored but its `status` is
`failed`; the question in step 6 returns 503 `the rag package is not installed`, and so does the
stream endpoint, before its first frame. With the package installed but `GROQ_API_KEY` empty, the
question returns 503 `GROQ_API_KEY is not set; the answer needs it. Put it in the environment and
restart the server.` and the upload still ends `failed`, because the key is read while the index is
built. Neither case is a 500.

Install the package into the venv, not into this directory (see Install below), set
`GROQ_API_KEY`, and upload the file again.

## Install

```bash
python3 -m venv ~/.venvs/chatdata
source ~/.venvs/chatdata/bin/activate
pip install --upgrade pip
pip install -r requirements.txt                  # this API's dependencies

mkdir -p /tmp/rag-src && unzip -o rag-src.zip -d /tmp/rag-src
pip install -r /tmp/rag-src/requirements.txt     # the rag package's dependencies
pip install /tmp/rag-src                         # the rag package itself
```

The `rag` package is a separate artifact (`rag-src.zip`). It is installed into the venv, so the
project folder holds only this API and can be deleted and unpacked again without touching the
package, the uploads or the index. `app/rag_service.py` imports it lazily, so auth and the
list endpoints work without it. `pip install /tmp/rag-src` needs the directory that holds
`pyproject.toml`, which is the top level of that zip, not its `rag/` subdirectory.

## Configure

Everything comes from the environment. Only `DATABASE_URL` and `SECRET_KEY` matter in
practice; the rest have local defaults.

| variable | default | what it is |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+psycopg2://postgres:postgres@localhost:5432/chatdata` | Postgres 16 connection |
| `SECRET_KEY` | `dev-only-change-me` | signs access tokens |
| `DATA_DIR` | `~/.local/share/chatdata` | uploads and per-user vector stores, outside the project |
| `GROQ_API_KEY` | empty | the key the rag graph calls the model with |
| `ASK_RATE_LIMIT` | `3` | questions one user may ask inside one window |
| `ASK_RATE_WINDOW_SECONDS` | `60` | the window those questions are counted over |
| `CHAT_MODEL_ID` | `qwen/qwen3.8-27b` | chat model for the graph |
| `EMBED_MODEL` | `BAAI/bge-m3` | embedding model for the index |
| `EMAIL_SENDER` | `console` | who sends a password reset mail: `console` writes the link to the log, `smtp` sends it |
| `APP_BASE_URL` | `http://127.0.0.1:8000/app` | where the frontend is served, used to build the link in that mail |
| `DEBUG` | empty (off) | when on **and** the sender is `console`, the reset link also comes back in the response body |
| `SMTP_HOST` | empty | `EMAIL_SENDER=smtp` needs it; `SMTP_PORT` defaults to 587 (25 skips STARTTLS) |
| `SMTP_USER`, `SMTP_PASSWORD` | empty | the login for that SMTP server, if it needs one |
| `MAIL_FROM` | `no-reply@localhost` | the From address of the reset mail |

The one mail this API sends is a password reset link, and `EMAIL_SENDER` decides who carries it.
`console` writes the link to the log, which is the default because the project has no mail account;
`smtp` sends the same message through the standard library, so it needs no new dependency; a hosted
sender is one more class with the same method in `app/mailer.py`. A sender that cannot send never
changes the answer to a reset request: the error is logged and the endpoint answers as usual.

## Migrate and run

From this directory:

```bash
alembic upgrade head            # create the six tables (0001 then 0002)
alembic upgrade head --sql      # print the SQL without a database
uvicorn app.main:app --reload   # serve the API
```

## Endpoints

Auth (no token needed):
- `POST /auth/register` - create an active account; 409 when the address is taken
- `POST /auth/login` - access token plus refresh session
- `POST /auth/refresh` - exchange a refresh token for a new access token; the refresh token is
  rotated, so the old one stops working and the response carries the new one
- `POST /auth/logout` - revoke one refresh session
- `POST /auth/forgot-password` - start a reset. The answer is identical whether the address has an
  account or not (`{"detail": "if that address has an account, a reset link is on its way"}`), so it
  cannot be used to find out who is registered. A link lives one hour, only its SHA-256 is stored,
  and asking again kills the earlier link. With `DEBUG` on and `EMAIL_SENDER=console` the answer also
  carries `reset_url` (`null` in every other configuration, including any deployment)
- `POST /auth/reset-password` - `{"token", "password"}`. The password needs at least 8 characters
  (422 otherwise). A bad, used or expired token is one 400 with one message, never a hint about which.
  On success the password changes, that account's reset tokens are deleted, every refresh session is
  revoked and `users.token_version` moves, which refuses every access token issued before the reset

Bearer token needed:
- `POST /documents` - upload one file. `GET /documents?limit=&offset=` lists them, newest first, as a
  page (see Paging below). `PATCH /documents/{id}` with `{"filename": "..."}` renames one, and
  `DELETE /documents/{id}` deletes it (204). A rename has to keep the file's extension: the index
  decides what it can read by suffix, so `report.pdf` may become `Q3 report.pdf` but not
  `Q3 report.xlsx` (422). An empty name, one with a path separator, or one another of this user's
  files already has is refused (422, 409). A delete removes the row and the bytes on disk; both a
  rename and a delete drop the cached index, so the next question rebuilds it, the same full rebuild
  an upload does. Answers already given keep the citations they had. The upload is multipart form
  data with the file in the field named `file`. Accepted types, matched on the lowercased file name
  suffix: `.pdf`, `.xlsx`, `.xls`; anything else returns 415 before the body is read, with no row and
  no file written. 413 over 20 MiB, 409 for the same file (sha256) uploaded twice by one user.
  422 with no row and no file for a file that has no readable text (a scanned PDF with no text
  layer, an empty spreadsheet; the message says to run OCR first) or that cannot be opened (corrupt
  or password protected). The text check reads the file in memory with `pdfplumber` (PDF),
  `openpyxl` (.xlsx) and `xlrd` (.xls) and needs no rag package. The only rule is zero
  non-whitespace characters, so a one-line document passes. It mirrors the text rule in
  `rag/corpus.py` (a PDF page counts when its extracted text is not blank) and must stay in step
  with it; the code is `_has_text` in `app/routers/documents.py`. The accepted-suffix list is
  `ACCEPTED_UPLOAD_SUFFIXES` in `app/config.py`, and it must stay in sync with
  `CORPUS_SUFFIXES` in the rag package (`rag/corpus.py`), which decides what gets indexed.
- `POST /conversations`, `GET /conversations?limit=&offset=` (a page, each row carrying its turn
  count, its newest turn and the source that turn cited), `GET /conversations/{id}` (every turn)
- `PATCH /conversations/{id}` with `{"title": "..."}` renames one and `{"title": null}` puts it back
  to unnamed; an empty string is 422. The updated time is left alone, so renaming does not move the
  conversation to the top of the list. `DELETE /conversations/{id}` deletes it and every turn in it
  (204)
- `POST /conversations/{id}/messages` - one question, answered by the rag graph, both turns
  stored. The graph reads the earlier turns of this conversation from the `messages` table on every
  request, and the assistant turn stores the citations the graph returned in `messages.citations`.
  Returns 503, not 500, when the `rag` package is missing or `GROQ_API_KEY` is empty.
  Limited to `ASK_RATE_LIMIT` questions per `ASK_RATE_WINDOW_SECONDS` per user (3 per 60 seconds by
  default): the request over the limit returns 429 with a `Retry-After` header holding the seconds
  to wait, and the body `{"detail": "too many questions: 3 per 60 seconds. Try again in 41 s."}`.
  A rejected question is not stored and no model call is made.
- `POST /conversations/{id}/messages/stream` - the same turn, as server-sent events: `progress` for
  each graph node that finishes, `token` for each piece of the answer while it is written, then one
  `answer` frame with the stored turn. It stores the same two rows the JSON endpoint stores. The rate
  limit and the missing-package and missing-key checks happen before the first frame, so they are
  ordinary JSON errors (429 with `Retry-After`, 503) and not a stream that breaks one frame in.

No token needed:
- `GET /health` - liveness check

## Paging

Both lists - `GET /documents` and `GET /conversations` - answer with a page, not a bare array:

```json
{"items": [ ... ], "total": 63, "limit": 20, "offset": 0, "has_more": true}
```

`limit` is 1 to 100 and defaults to 20; `offset` counts from 0 and defaults to 0. `total` is the size
of the whole list, so a client shows "20 of 63" without asking twice, and `has_more` says whether
`offset + limit` is worth requesting. Anything outside those bounds is a 422 from FastAPI, with the
field named. The two indexes migration `0002` adds (`documents(user_id, created_at)`,
`conversations(user_id, updated_at)`) are what these orderings read.

A conversation row in that page carries three facts the History screen shows, so it does not fetch
every conversation again just to count its turns: `message_count`, `last_message_at`, and
`last_source` (the document the newest cited answer pointed at, or null). They cost two extra queries
per page, not one per row.

`GET /conversations/{id}` still returns every turn of one conversation. A chat screen needs them all
at once, and the graph reads only the last three user turns anyway.

## The answer stream

`POST /conversations/{id}/messages/stream` answers with `text/event-stream`. Each frame is an event
name and one line of JSON:

| frame | payload | when |
| --- | --- | --- |
| `open` | `{"conversation_id", "user_message_id"}` | the stream is live, before any model work |
| `progress` | `{"node": "retrieve"}` | a node of the graph finished, in order |
| `token` | `{"delta": "text"}` | a piece of the answer, while generate or chat writes it |
| `answer` | the stored turn (below) | once, when the graph has finished |
| `error` | `{"detail": "..."}` | the turn failed; nothing is stored as an answer |
| `done` | `{}` | the stream is over |

`answer` is the authoritative frame and carries `answer`, `route`, `tokens_in`, `tokens_out`,
`citations`, `confidence`, `confidence_label`, `replaced`, `message_id` and `created_at`. Render the
tokens as they arrive and then put `answer.answer` in place of what you rendered: `verify` runs after
`generate`, so a claim the passages do not support is replaced with the not-found message, and
`replaced: true` says the text you streamed is not the text that was stored. A `NO_ANSWER` reply
streams as those two words for the same reason.

Only the generate and chat nodes stream text. The router, rewrite, grader, verifier and SQL writer
answer in JSON for the graph's own use, so their tokens are filtered out; a `sql` route streams no
tokens at all and goes straight from `progress` to `answer`. Tokens are whatever the model emits, so
they are pieces of words, not lines.

The frames are plain text over a POST, so a browser reads them with `fetch` and a reader on
`response.body`, not with `EventSource` (which cannot send a POST, an `Authorization` header or a
JSON body). The stream sets `Cache-Control: no-cache` and `X-Accel-Buffering: no` so no proxy holds
it back.

A client that disconnects mid-answer still gets the turn stored when the graph had already produced
one, so a closed tab does not throw away model work that was paid for. A turn that fails mid-stream
stores the question and no answer, the same way a 503 does.

## Password reset, and the sender behind it

`POST /auth/forgot-password` takes `{"email": ...}` and answers 200 whatever the address is. For an
account that exists it makes a random 32-byte token, stores only its SHA-256 with a one-hour expiry,
drops any earlier token for that account, and hands the link to the configured sender. For an address
with no account it does nothing and answers the same way. `reset_url` in the body is filled only when
`DEBUG` is on and `EMAIL_SENDER=console`: that pair is the development setup, and a deployment sets
neither.

`POST /auth/reset-password` takes `{"token", "password"}`. It validates the password (8 to 128
characters, 422 otherwise), checks the token's hash and expiry, sets the new hash, deletes that
account's reset tokens, revokes every live refresh session, and bumps `users.token_version`. That last
step is the kill switch: every access token issued before the reset is refused at once instead of
living out its 15 minutes. One message covers every bad token, so an expired link and a made-up one
are indistinguishable.

The link points at `APP_BASE_URL` + `/reset-password.html?token=...`, which is the page the frontend
has to provide; nothing in this API serves it.

## First upload and first question

Both go through the rag package, so both are slow the first time and need `GROQ_API_KEY` set.

1. **First upload** (`POST /documents`) does the whole index build: it loads `BAAI/bge-m3` from
   Hugging Face (about 2.2 GB, downloaded once into `~/.cache/huggingface`, so the first upload can
   take minutes), embeds every chunk of every file this user has uploaded, and writes them to
   `$DATA_DIR/users/<user id>/chroma`. The response is 201 with `status: "ingested"`;
   `status: "failed"` means the build raised, and the row says so. A second upload rebuilds the
   whole index again (the first cut is a full rebuild), so it costs the same work without the
   download.
2. **First question** (`POST /conversations/{id}/messages`) reuses the built app while the process
   lives, so it is a routed graph run: a model call to route, retrieval, a model call to answer, a
   model call to verify, then the reply. Expect a few seconds, with `tokens_in` / `tokens_out`
   filled from the model's own usage metadata. `route` is `retrieve`, `sql` or `chat`; `citations`
   lists the chunks the answer used and is now also stored on the assistant turn.
3. Every later question in the same conversation sends the previous three turns with it, so a
   follow-up like "and the second one?" resolves against what was already asked.

## Upgrading an existing database

A database created by an earlier copy of this zip is at revision `0001_initial`. Two things changed
since, and one command covers both:

```bash
alembic upgrade head
```

That applies `0002_paging_and_reset`: two indexes for the paged lists, and the `password_reset_tokens`
table. Nothing existing is altered, so every row survives. A database that still predates `0001`'s
current shape needs the repair below first.

## Upgrading a database migrated from an earlier build

`0001_initial` changed shape: it no longer creates `otp_codes`, and `users` no longer has
`email_verified_at`. An existing database still has both and still records `0001_initial` as its
revision, so `alembic upgrade head` will do nothing there. Two ways forward.

Keep the accounts (no data loss beyond the codes themselves). Use the plain `postgresql://` URL,
without `+psycopg2`:

```bash
psql 'postgresql://postgres:postgres@localhost:5432/chatdata' \
  -c 'DROP TABLE otp_codes; ALTER TABLE users DROP COLUMN email_verified_at;'
```

That is the whole difference; the revision row stays `0001_initial` and the schema then matches the
migration. What it destroys: only the outstanding one-time codes, which nothing reads any more.
Users, sessions, documents, conversations and messages are untouched.

Start clean (loses every row in every table):

```bash
alembic downgrade base && alembic upgrade head
```

which drops all six tables and recreates them empty.

## Decisions the schema forced

- **`users.token_version` is the kill switch, and a password reset is what moves it.** It is
  stamped into every access token and every refresh session; the moment it moves, every token issued
  before it is refused at once rather than waiting out the 15 minute TTL. There is no deny-list
  table. Logout revokes that session's refresh token only, so its access token lives until it
  expires. A refresh rotates: the token presented is revoked and a new one comes back, so a copied
  refresh token is only good once.
- **A reset is also a sign-out everywhere.** It bumps `token_version` and revokes every live refresh
  session, because someone resetting a password usually means the old password may have leaked. The
  cost is that the person doing it has to sign in again on every device.
- **The reset token is stored as a SHA-256, never as itself.** A copy of the table is then useless:
  the link only exists in the mail. One live token per account, because asking again drops the
  earlier one; a used token is deleted with the rest.
- **There is no email verification, and the only mail is a reset link.** Signing up activates the
  account, and the OTP layer the first cut had is gone: no `otp_codes` table, no `app/otp.py`. The
  reset mail goes through the one sender in `app/mailer.py`, chosen with `EMAIL_SENDER`; `console`
  logs the link, so the flow works with no mail account at all, and `smtp` sends it for real.
- **`reset_url` in a forgot-password response is a development door.** It is filled only when
  `DEBUG` is on and the sender is `console`, which is the pair that has no mailbox to read. Any
  deployment leaves both alone, so the link never travels in a response body.
- **The two lists answer with a page, not an array.** `items`, `total`, `limit`, `offset`,
  `has_more`: the shape is the same for files and conversations, so one client helper reads both, and
  `total` means a screen can say "20 of 63" without a second call. Changing the shape of `GET
  /documents` and `GET /conversations` is what version 0.2.0 is.
- **A rename keeps the file's extension.** The index picks what it reads by suffix (`CORPUS_SUFFIXES`
  in the rag package), so renaming `report.pdf` to `report.txt` would quietly drop the file out of
  every future index build. The row and the file on disk are renamed together, and the cached index
  is dropped, so the next question rebuilds it with the new name and citations agree with the list.
- **A delete removes the bytes, not just the row.** Leaving the file on disk would leave it in the
  next index build, so the answers would keep citing a document the user deleted. The cached index is
  dropped for the same reason. Answers already given keep the citations they had: history is a
  record, not a live query.
- **Citations carry the name the file was uploaded with.** The index names every chunk after the file
  on disk, and a file is stored as `<12 hex digits of its sha256>-<name>` so two uploads of the same
  name stay apart. The API strips that prefix on the way out (`rag_service.display_name`), in one
  place, so a stored name is never cleaned twice and a citation reads like the file the user chose.
- **Email uniqueness is case-insensitive in the database**: the unique index is on
  `lower(email)`, so two accounts cannot differ only by case. The model's validator still stores
  every address lowercased.
- **`documents.status` carries the ingest outcome**: a row is written first as `uploaded`, then
  `ingested` or `failed`, so an upload that cannot be indexed is still visible.
- **`messages.route` is nullable** because a stored user turn has no route; the assistant turn
  records the route and token counts the graph reported.
- **Conversation history comes from the database, not from the graph.** The graph keeps a
  checkpointer, but a process restart, a second worker or a re-upload would lose it, so the router
  reads this conversation's earlier turns and passes them into the graph on every request, and the
  checkpointer thread is used once and thrown away. The window is the last three user turns plus
  their answers: the graph folds older turns into a summary once a thread holds more than four of
  the user's messages, and that summary would go to waste with the thread.
- **The question limit is counted in memory, per process.** A dict of request times keyed by user
  id, pruned on every check, so the counter is exact for one uvicorn worker and starts empty after a
  restart. Two workers would each allow the full limit, and a restart hands the limit back. That is
  the trade for having no table, no Redis and no migration; it is one module (`app/ratelimit.py`) if
  the count ever has to be shared.
- **Citations are stored per message** in `messages.citations` (JSON, nullable), so a reloaded
  conversation shows the sources the answer was given with instead of dropping them. A user turn
  has none. They are stored exactly as the graph reported them (hash prefix included) and cleaned
  when a response is built, so the stored value is the graph's own record.
- **The stream and the JSON endpoint store the same rows.** The streamed turn is written by the
  same rules, in its own short-lived session per frame that needs one, so no database session is held
  open across a `yield`. That is what makes a disconnect at any point safe.
- **Only generate and chat stream text.** The other model calls in the graph answer in JSON for the
  graph's own use, and streaming them would put router and grader JSON in front of the user. The
  filter is the node name LangGraph reports with each token.
- **The index is per user** (`DATA_DIR/users/<id>/chroma`), rebuilt on the first turn after an
  upload, matching `rag.Config`'s per-user `user_id` filter.
