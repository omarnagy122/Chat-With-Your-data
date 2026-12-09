"""Settings read from the environment, and the policy constants the backend runs on."""
import os
from dataclasses import dataclass

# Seconds an access token stays valid.
ACCESS_TOKEN_TTL_SECONDS = 900
# Seconds a refresh token stays valid.
REFRESH_TOKEN_TTL_SECONDS = 60 * 60 * 24 * 30
# Seconds a password reset link stays valid.
PASSWORD_RESET_TTL_SECONDS = 60 * 60
# Largest upload the documents endpoint accepts, in bytes.
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
# File name suffixes the documents endpoint accepts, lowercase. Keep in sync with CORPUS_SUFFIXES
# in the rag package (rag/corpus.py): a type missing there would be stored but never indexed.
ACCEPTED_UPLOAD_SUFFIXES = (".pdf", ".xlsx", ".xls")

# Paging: what a list endpoint returns when the caller asks for nothing, and the most it will return
# in one call. A page carries the total, so a client can show "20 of 63" without a second call.
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100

# Used when DATABASE_URL is absent, so a local Postgres works with no setup.
DEFAULT_DATABASE_URL = "postgresql+psycopg2://postgres:postgres@localhost:5432/chatdata"
# Used when SECRET_KEY is absent; a deployment must set its own.
DEFAULT_SECRET_KEY = "dev-only-change-me"
# Questions one user may ask inside one window, and the window in seconds. Kept small because each
# question costs several model calls.
DEFAULT_ASK_RATE_LIMIT = 3
DEFAULT_ASK_RATE_WINDOW_SECONDS = 60

# Directory holding uploaded files and the per-user vector stores. It sits outside the project so
# deleting and re-extracting the project folder does not take the uploads and indexes with it.
DEFAULT_DATA_DIR = os.path.expanduser("~/.local/share/chatdata")

# Where the frontend is served from, used to build the link in a password reset mail. The frontend is
# mounted at /app by its own instructions, so the default points there.
DEFAULT_APP_BASE_URL = "http://127.0.0.1:8000/app"
# Who sends a password reset mail. `console` writes the link to the log, which is the default because
# the project has no mail account; `smtp` sends it through the standard library.
DEFAULT_EMAIL_SENDER = "console"


def _flag(name: str) -> bool:
    """A boolean setting: 1, true, yes or on (in any case) is true, anything else is false."""
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    """Runtime settings, built from environment variables."""

    database_url: str
    secret_key: str
    data_dir: str
    groq_api_key: str
    chat_model_id: str
    embed_model: str
    ask_rate_limit: int
    ask_rate_window_seconds: int
    email_sender: str
    app_base_url: str
    debug: bool
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    mail_from: str

    @classmethod
    def from_env(cls) -> "Settings":
        """Read every setting from the environment, with a local default for each."""
        return cls(
            database_url=os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL),
            secret_key=os.environ.get("SECRET_KEY", DEFAULT_SECRET_KEY),
            data_dir=os.environ.get("DATA_DIR", DEFAULT_DATA_DIR),
            groq_api_key=os.environ.get("GROQ_API_KEY", ""),
            chat_model_id=os.environ.get("CHAT_MODEL_ID", "qwen/qwen3.8-27b"),
            embed_model=os.environ.get("EMBED_MODEL", "BAAI/bge-m3"),
            ask_rate_limit=int(os.environ.get("ASK_RATE_LIMIT", DEFAULT_ASK_RATE_LIMIT)),
            ask_rate_window_seconds=int(os.environ.get(
                "ASK_RATE_WINDOW_SECONDS", DEFAULT_ASK_RATE_WINDOW_SECONDS)),
            email_sender=os.environ.get("EMAIL_SENDER", DEFAULT_EMAIL_SENDER).strip().lower(),
            app_base_url=os.environ.get("APP_BASE_URL", DEFAULT_APP_BASE_URL),
            debug=_flag("DEBUG"),
            smtp_host=os.environ.get("SMTP_HOST", ""),
            smtp_port=int(os.environ.get("SMTP_PORT", "587")),
            smtp_user=os.environ.get("SMTP_USER", ""),
            smtp_password=os.environ.get("SMTP_PASSWORD", ""),
            mail_from=os.environ.get("MAIL_FROM", "no-reply@localhost"),
        )


settings = Settings.from_env()
