"""The bridge to the rag package: one index per user, one chat turn per request."""
import re
from pathlib import Path
from typing import Any, Iterator, Optional

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, HumanMessage

from .config import settings


# Turns of history handed to the graph. The graph folds older turns into a summary once a thread
# holds more than SUMMARY_TRIGGER (4) of the user's messages, and that summary would be thrown away
# with the thread, so the window stops one turn short of it: three earlier turns plus this one.
HISTORY_USER_TURNS = 3

# The nodes whose text is the answer the user reads. Every other model call in the graph answers in
# JSON for the graph's own use (route, rewrite, grade, verify, sql), so its tokens are not streamed.
ANSWER_NODES = ("generate", "chat")

NO_KEY_MESSAGE = ("GROQ_API_KEY is not set; the answer needs it. Put it in the environment and "
                  "restart the server.")

# A file is stored as <first 12 hex digits of its sha256>-<name>, so two uploads of the same name stay
# apart. The index names every chunk after the file on disk, and a citation has to read like the file
# the user uploaded, so the prefix is dropped on the way out.
STORED_PREFIX = re.compile(r"^[0-9a-f]{12}-")


class RagUnavailable(Exception):
    """No answer can be produced: the rag package or the key it needs is missing."""


class Usage(BaseCallbackHandler):
    """Token counts for one turn, from the model's own usage metadata."""

    def __init__(self) -> None:
        """Start both counters at zero."""
        self.tokens_in = 0
        self.tokens_out = 0

    def on_llm_end(self, response: Any, **kwargs: Any) -> None:
        """Add the usage of every generation that reported it."""
        for generation in response.generations:
            for item in generation:
                usage = getattr(getattr(item, "message", None), "usage_metadata", None)
                if usage:
                    self.tokens_in += int(usage.get("input_tokens", 0))
                    self.tokens_out += int(usage.get("output_tokens", 0))


def display_name(stored: str) -> str:
    """The name a file was uploaded with, without the hash prefix it is stored under."""
    return STORED_PREFIX.sub("", stored or "")


def documents_dir(user_id: str) -> Path:
    """Where one user's uploaded files live; created on first use."""
    path = Path(settings.data_dir) / "users" / user_id / "documents"
    path.mkdir(parents=True, exist_ok=True)
    return path


def store_dir(user_id: str) -> Path:
    """Where one user's vector store persists; created on first use."""
    path = Path(settings.data_dir) / "users" / user_id / "chroma"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _rag() -> Any:
    """The rag package, imported lazily so the rest of the API runs without it."""
    try:
        import rag
    except ImportError as exc:  # it is a separate deployment artifact
        raise RagUnavailable("the rag package is not installed") from exc
    return rag


def ensure_available() -> None:
    """Raise RagUnavailable when this turn could not be answered at all: no package, or no key.

    A streaming request checks this before the first frame, so a turn that cannot work at all is a
    plain 503 with a JSON body instead of an event stream that fails one frame in.
    """
    _rag()
    if not settings.groq_api_key.strip():
        raise RagUnavailable(NO_KEY_MESSAGE)


def _config(rag: Any, user_id: str) -> Any:
    """The rag Config for one user: their directory, their store, the two models."""
    return rag.Config(user_id=user_id, chroma_dir=str(store_dir(user_id)),
                      model_id=settings.chat_model_id, embed_model=settings.embed_model)


_apps: dict = {}


def app_for(user_id: str) -> Any:
    """The built RAG app for one user, cached for the life of the process."""
    if user_id not in _apps:
        rag = _rag()
        corpus = rag.ingest_corpus(str(documents_dir(user_id)), _config(rag, user_id))
        _apps[user_id] = rag.RAG.build(corpus, _config(rag, user_id), settings.groq_api_key)
    return _apps[user_id]


def forget(user_id: str) -> None:
    """Drop the cached app so the next turn rebuilds the index after an upload, rename or delete."""
    _apps.pop(user_id, None)


def ingest(user_id: str) -> None:
    """Rebuild one user's index from the files on disk."""
    forget(user_id)
    app_for(user_id)


def history_window(rows: list) -> list:
    """The last few turns, oldest first, as messages the graph reads as its conversation history."""
    kept: list = []
    seen = 0
    for row in reversed(rows):
        kept.append(row)
        if row["role"] == "user":
            seen += 1
            if seen >= HISTORY_USER_TURNS:
                break
    return [HumanMessage(content=row["content"]) if row["role"] == "user"
            else AIMessage(content=row["content"]) for row in reversed(kept)]


def _turn_input(question: str, history: Optional[list]) -> dict:
    """The graph's input: the history the database holds, then this question."""
    messages = history_window(history or [])
    messages.append(HumanMessage(content=question))
    return {"messages": messages}


def answer(user_id: str, question: str, thread_id: str, history: Optional[list] = None) -> dict:
    """One turn through the existing graph, over the history the database holds, with its tokens."""
    ensure_available()
    usage = Usage()
    graph_out = app_for(user_id).graph.invoke(
        dict(_turn_input(question, history), user_id=user_id),
        {"configurable": {"thread_id": thread_id}, "callbacks": [usage]},
    )
    return {"answer": graph_out.get("answer") or "", "route": graph_out.get("route"),
            "tokens_in": usage.tokens_in, "tokens_out": usage.tokens_out,
            "citations": graph_out.get("citations") or [],
            "confidence": graph_out.get("confidence"),
            "confidence_label": graph_out.get("confidence_label")}


def stream_answer(user_id: str, question: str, thread_id: str,
                  history: Optional[list] = None) -> Iterator[tuple]:
    """One turn as it happens, as (kind, payload) pairs.

    `node` names each node that finished, in order, so a client can say what is going on; `token` is a
    piece of the answer while generate or chat writes it; `final` is the turn's state once the graph
    ends, and it is authoritative: verify runs after generate and can replace the answer with the
    not-found message, so the text a client streamed is a draft until `final` lands.
    """
    ensure_available()
    usage = Usage()
    graph = app_for(user_id).graph
    config = {"configurable": {"thread_id": thread_id}, "callbacks": [usage]}
    for item in graph.stream(dict(_turn_input(question, history), user_id=user_id), config,
                             stream_mode=["messages", "updates"]):
        mode, payload = item if isinstance(item, tuple) else ("updates", item)
        if mode == "messages":
            chunk, metadata = payload
            text = getattr(chunk, "content", "")
            if (metadata or {}).get("langgraph_node") in ANSWER_NODES and isinstance(text, str) \
                    and text:
                yield "token", text
        elif mode == "updates":
            for node in (payload or {}):
                yield "node", node
    final = graph.get_state(config).values
    yield "final", {"answer": final.get("answer") or "", "route": final.get("route"),
                    "tokens_in": usage.tokens_in, "tokens_out": usage.tokens_out,
                    "citations": final.get("citations") or [],
                    "confidence": final.get("confidence"),
                    "confidence_label": final.get("confidence_label")}
