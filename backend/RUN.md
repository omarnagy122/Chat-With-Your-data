# RUN.md - bring the whole thing up

Four parts, one process for three of them: Postgres, the API on uvicorn, the frontend served by that
same uvicorn at `/app`, and the `rag` package installed in the same venv. The model is not local: the
API calls Groq from inside that process.

Three artifacts go together: `backend-api-src.zip` (this one), `rag-src.zip` (the pipeline), and
`frontend-src.zip` (the pages). Each command below is meant to be run as written, in order.

You need Python 3.10 or newer (`pyproject.toml` says `requires-python = ">=3.10"`), PostgreSQL (16 is
what this was written against), a Groq API key, and about 6 GB of disk: roughly 2.5 GB of wheels
(torch, chromadb, pandas come with the rag package), 2.3 GB for the embedding model, and the rest for
the uploads and the vector store.

The commands are a POSIX shell (Linux, macOS, or WSL on Windows).

## 1. Python, the venv, and the two installs

```bash
mkdir -p ~/chatdata && cd ~/chatdata
unzip -o backend-api-src.zip
unzip -o rag-src.zip -d rag-src
unzip -o frontend-src.zip -d backend/frontend

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r backend/requirements.txt
pip install -r rag-src/requirements.txt
pip install ./rag-src
```

Where each zip lands, because the three have different shapes: `backend-api-src.zip` unpacks to a
`backend/` directory; `rag-src.zip` holds `pyproject.toml` and `rag/` at its top level, so `-d
rag-src` gives `rag-src/pyproject.toml`; `frontend-src.zip` holds the `.html` pages at its top level,
so `-d backend/frontend` puts `chat.html` at `backend/frontend/chat.html`. That last path is where
`app/main.py` looks for the pages.

**Worked when:** the last command ends with `Successfully installed rag-1.0.0`, and
`python -c "import rag; print(rag.__file__)"` prints a path inside `.venv`.

**Most likely failure:** `pip install ./rag-src` stops with "does not appear to be a Python project"
or "no pyproject.toml". That means it was pointed at `rag-src/rag` instead of `rag-src`: the package
root is the directory that holds `pyproject.toml`, one level above the `rag/` package folder.

This step is slow the first time, several minutes: the rag requirements pull torch, chromadb and
pandas.

## 2. Postgres and the `chatdata` database

```bash
pg_isready
createdb -U postgres chatdata
psql -U postgres -d chatdata -c 'select version();'
```

If the server is not running: `sudo service postgresql start` (or `sudo systemctl start postgresql`)
on Linux, `brew services start postgresql@16` on macOS.

**Worked when:** `pg_isready` says `accepting connections`, `createdb` prints nothing at all, and
`psql` prints one `PostgreSQL 16.x ...` line.

**Most likely failure:** `createdb: error: connection to server on socket "/var/run/postgresql/.s.PGSQL.5432" failed: No such file or directory`
means Postgres is installed but not running, so start it with the command above. If instead it says
`role "postgres" does not exist`, your cluster has no `postgres` role (common with Homebrew): use
`createdb chatdata` with your own user, and make `DATABASE_URL` in the next step name that same user.

## 3. The `.env`, and how it reaches the process

The API reads `os.environ` and nothing else. There is no dotenv loader in this code and
`python-dotenv` is not in `requirements.txt`, so a `.env` file sitting next to the code does **not**
load itself. Three lines are the ones that matter:

```
DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/chatdata
SECRET_KEY=replace-with-a-long-random-string
GROQ_API_KEY=gsk_your_key_here
```

Make the secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep the
`+psycopg2` part of the URL. If your Postgres has no password for that role, drop `:postgres` and
write `postgresql+psycopg2://postgres@localhost:5432/chatdata`.

Load it into the shell that will start uvicorn:

```bash
cd ~/chatdata
set -a; source .env; set +a
```

The other settings have working defaults and do not belong in `.env` (`DATA_DIR`, `CHAT_MODEL_ID`,
`EMBED_MODEL`, `ASK_RATE_LIMIT`, `ASK_RATE_WINDOW_SECONDS`, `EMAIL_SENDER=console`,
`APP_BASE_URL`, `SMTP_*`, `MAIL_FROM`). Two of them are worth adding while you are testing the
password reset: `DEBUG=true` and `APP_BASE_URL=http://127.0.0.1:8000/app`. `EMAIL_SENDER=console` is
already the default, and with `DEBUG=true` the reset link comes back in the response body instead of
only going to the log.

**Worked when:** `echo $GROQ_API_KEY` prints the key in the same terminal you are about to run
uvicorn in.

**Most likely failure:** the app starts and `/health` answers `"rag_configured": false`. The key did
not reach the process, almost always because it was exported in a different shell or before a
`source .env` that then failed on a line.

## 4. Migrate

```bash
cd ~/chatdata/backend
alembic upgrade head
alembic current
```

**Worked when:** the first run prints `Running upgrade  -> 0001_initial` and
`Running upgrade 0001_initial -> 0002_paging_and_reset`, and `alembic current` prints
`0002_paging_and_reset (head)`.

**Most likely failure:** `(psycopg2.OperationalError) connection to server at "localhost" ... failed`
means step 2 did not happen or `DATABASE_URL` is not in this shell. Nothing is half-created: alembic
runs both revisions in one transaction.

## 5. Serve everything with one command

```bash
cd ~/chatdata/backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

`app/main.py` mounts `backend/frontend` at `/app` when that directory exists, so this one process
serves the pages and the API from the same origin, which is why no CORS is needed. If the directory
is missing the mount is skipped and the API runs alone.

**Worked when:** it prints `Uvicorn running on http://127.0.0.1:8000` and
`Application startup complete`, with no traceback above them.

**Most likely failure:** `ModuleNotFoundError: No module named 'app'` means the shell is not in
`~/chatdata/backend`, or the venv is not active. `Address already in use` means something else holds
port 8000: use `--port 8001` and change `APP_BASE_URL` to match.

Leave `--reload` off for this first run. It restarts the process whenever a file changes, and a
restart throws away the built index, so the next question pays for a rebuild.

## 6. Click through, in this order

1. **The API is alive.** `curl -s http://127.0.0.1:8000/health` prints
   `{"status":"ok","rag_configured":true}`. If `rag_configured` is false, go back to step 3.

2. **The pages are served.** Open `http://127.0.0.1:8000/app/` in a browser. It redirects to the
   chat screen. If you get `{"detail":"Not Found"}`, `backend/frontend` is missing or empty, so step 1
   unzipped the frontend somewhere else.

3. **An account exists.** Sign up on that screen with an email and a password of 8 characters or
   more. You land on the chat with an empty state. A 409 on the same address means it already exists;
   sign in instead. The API's own docs are at `http://127.0.0.1:8000/docs`.

4. **A file is ingested.** On the Files screen, upload a `.pdf`, `.xlsx` or `.xls` under 20 MiB. Or
   from the shell, which also gives you the token the next step needs:

   ```bash
   TOKEN=$(curl -s -X POST http://127.0.0.1:8000/auth/login \
     -H 'content-type: application/json' \
     -d '{"email":"you@example.com","password":"yourpassword"}' \
     | python3 -c 'import sys,json; print(json.load(sys.stdin)["access_token"])')

   curl -s -X POST http://127.0.0.1:8000/documents \
     -H "Authorization: Bearer $TOKEN" \
     -F "file=@/path/to/sample.xlsx"
   ```

   **Worked when:** the row's `status` is `ingested`, in the browser or in that JSON. **`failed`**
   means the index build raised: read the uvicorn output, it prints the exception. The two usual
   causes are a missing `GROQ_API_KEY` (the key is read while the index is built) and a file the rag
   package cannot read. This is the slow step: see the costs below.

5. **An answer streams.** From the chat screen, ask something about that file. Or:

   ```bash
   CID=$(curl -s -X POST http://127.0.0.1:8000/conversations \
     -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
     -d '{"title":"first"}' \
     | python3 -c 'import sys,json; print(json.load(sys.stdin)["id"])')

   curl -s -N -X POST "http://127.0.0.1:8000/conversations/$CID/messages/stream" \
     -H "Authorization: Bearer $TOKEN" -H 'content-type: application/json' \
     -d '{"content":"how much revenue is in the sheet?"}'
   ```

   **Worked when:** `event: open`, then a few `event: progress` frames (`prepare`, `route`,
   `retrieve`, `grade`, `generate`, `verify`, `respond`), then `event: token` frames arriving one
   piece at a time, then one `event: answer` carrying the answer with `citations`, then `event: done`.
   The `-N` matters: without it curl buffers and you see everything at the end.

   Three things that look like failures and are not: a `sql` route streams no tokens at all (the
   answer is built from rows, so `progress` goes straight to `answer`); a very short answer may arrive
   in one or two tokens; and if the tokens say one thing while `answer.answer` says "I couldn't find
   this in your documents.", the verifier rejected the draft, which is the design, and
   `replaced: true` says so. If no `token` frame ever arrives on a `retrieve` or `chat` route, the
   installed `langgraph` is older than the streaming API this was built against: the pins in
   `rag-src/requirements.txt` are `langgraph==1.2.25` and `langchain-core==1.7.7`.

6. **The same turn without streaming** proves the JSON endpoint against the same conversation:
   `POST http://127.0.0.1:8000/conversations/$CID/messages` with `{"content":"..."}` returns one
   object with `answer`, `route`, `tokens_in`, `tokens_out`, `citations`, `message_id`.

7. **The reset flow**, only with `DEBUG=true`: `POST /auth/forgot-password` with
   `{"email":"you@example.com"}` answers 200 with `reset_url` in the body, and the same link appears
   in the uvicorn output. Opening it needs a `reset-password.html` page in the frontend; if that page
   is not there yet, take the token from the link and post it yourself:
   `POST /auth/reset-password` with `{"token":"...","password":"newpassword1"}`. Every session on
   that account ends, including the `$TOKEN` above.

## 7. First-run costs, plainly

- **The embedding model.** The first upload downloads `BAAI/bge-m3` from Hugging Face: about 2.2 GB,
  once, into `~/.cache/huggingface`. After that it loads from disk, which still takes the first
  several seconds of each new process.
- **The index rebuild.** Every upload rebuilds that user's whole index: every chunk of every file is
  embedded again. The same happens on the first question after a rename or a delete, because both drop
  the cached index. Three small files stay quick; a 200-page PDF is minutes.
- **The Groq quota.** One question is several model calls (route, and rewrite when there is history,
  then grade, generate and verify), each with its own token budget. The free daily quota is what ran
  out on Dec 5. When it runs out, the graph catches the failure and the answer becomes
  "I'm having trouble answering right now. Try again in a moment.": a 200 with that text, not a 500,
  and on the stream an `answer` frame with that text, not an `error` frame.
- **The question limit.** 3 questions per 60 seconds per user by default. The fourth is a 429 with a
  `Retry-After` header, and the stream answers 429 as plain JSON before its first frame.
- **Disk.** About 2.5 GB of wheels, 2.3 GB of model, then the uploads and the Chroma store under
  `DATA_DIR` (`~/.local/share/chatdata` by default).

## 8. What I could not verify

- **The real Groq call.** No key here, so the model was a stand-in: the graph, the streaming path and
  every endpoint were exercised, but never against `qwen/qwen3.8-27b` on Groq.
- **The real bge-m3 index.** The model was never downloaded or run here, so `status: "ingested"`,
  the rebuild cost and the retrieval quality are untested end to end. The upload path was exercised
  with the package stubbed, which is why `failed` and `ingested` were never produced by real
  embedding.
- **A real SMTP send.** `EMAIL_SENDER=smtp` was never pointed at a server; only `console` was run.
- **The browser side of the stream.** No browser here. The frames were read with `curl -N` and with a
  test client, never through the frontend's own reader, so a browser buffering or CORS surprise is
  still possible.

The endpoints themselves, the migrations, paging, rename, delete, the reset flow and every stream
frame were checked against a real PostgreSQL 16, and the stream was checked against a real
`langgraph` 1.2.25 graph. The first run on your machine is the first run of the whole thing.
