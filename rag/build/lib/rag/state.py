"""The state the graph carries, and the two pieces of plumbing every node uses."""
import functools
import time
from typing import Annotated, Callable, Optional, TypedDict

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage
from langgraph.graph.message import add_messages

from .constants import KEEP_LAST_USER_MESSAGES


class RAGState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    summary: str
    question: str
    lang: str
    has_history: bool
    context: str
    user_id: str
    document_ids: Optional[list[str]]
    route: str
    route_reason: str
    standalone: str
    rewrite_kind: str
    retrieved: list[Document]
    graded: list[dict]
    verdicts: list[float]
    answer: str
    citations: list[dict]
    cited_indices: list[int]
    confidence: Optional[float]
    confidence_label: str
    verified: bool
    verify_note: str
    llm_failed: bool
    sql: str
    sql_cols: list[str]
    sql_rows: list
    sql_error: Optional[str]
    empty_input: bool
    errors: list[str]
    trace: list[dict]


def build_context(messages: list, summary: str = "", drop_last_human: bool = False) -> str:
    """Each of his messages with the answer it produced, newest last. For a rewrite we drop the
    message being asked about, otherwise the history would contain the question itself."""
    msgs = list(messages)
    if drop_last_human and msgs and isinstance(msgs[-1], HumanMessage):
        msgs = msgs[:-1]
    turns = []
    for i, m in enumerate(msgs):
        if isinstance(m, HumanMessage):
            answer = next((later.content for later in msgs[i + 1:] if isinstance(later, AIMessage)), "")
            turns.append((m.content, answer))
    parts = []
    if summary:
        parts.append("summary of earlier conversation: " + summary)
    for question, answer in turns[-KEEP_LAST_USER_MESSAGES:]:
        parts.append(f"- user: {question}")
        if answer:
            parts.append(f"  assistant: {answer}")
    return "\n".join(parts) or "(no earlier messages)"


def traced(name: str) -> Callable[[Callable], Callable]:
    """Time a node and append it to the turn's trace. A node that resets the trace (prepare) wins,
    otherwise a checkpointed thread would accumulate one trace across every turn. Every argument after
    the state is passed through untouched, so a node can take the runtime it was built with."""
    def deco(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def inner(state: dict, *args, **kwargs) -> dict:
            t0 = time.perf_counter()
            out = fn(state, *args, **kwargs) or {}
            base = out["trace"] if "trace" in out else (state.get("trace") or [])
            out["trace"] = base + [{"node": name, "ms": round((time.perf_counter() - t0) * 1000)}]
            return out
        return inner
    return deco


def add_errors(state: dict, where: str, exc: Exception) -> list[str]:
    """Keep a node's failure in state, never in the user's answer."""
    return (state.get("errors") or []) + [f"{where}: {type(exc).__name__}: {exc}"]
