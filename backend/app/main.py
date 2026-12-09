"""The FastAPI application: auth, documents and conversations over the six tables."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .config import settings
from .routers import auth, conversations, documents

# Bumped whenever the shape of the API changes.
API_VERSION = "0.2.0"

app = FastAPI(title="Chat with Your Data backend", version=API_VERSION)
app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(conversations.router)

# The frontend is a separate artifact (frontend-src.zip), unzipped into this directory as `frontend/`.
# When it is there it is served at /app, so the pages and the API share an origin and need no CORS.
# When it is not, nothing is mounted and the API runs on its own.
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND_DIR.is_dir():
    app.mount("/app", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")


@app.get("/health", tags=["meta"])
def health() -> dict:
    """Liveness, plus whether the key the questions need is configured."""
    return {"status": "ok", "rag_configured": bool(settings.groq_api_key)}
