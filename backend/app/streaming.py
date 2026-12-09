"""One answer as server-sent events, and the assistant turn it leaves behind.

The frames are few and fixed, and each one is a JSON object on a single `data:` line:

    event: open      {"conversation_id", "user_message_id"}          the stream is live
    event: progress  {"node": "retrieve"}                            a node of the graph finished
    event: token     {"delta": "text"}                               part of the answer, as written
    event: answer    {answer, route, tokens_in, tokens_out, citations, confidence,
                      confidence_label, replaced, message_id, created_at}   authoritative
    event: error     {"detail": "..."}                               the turn failed
    event: done      {}                                              the stream is over

`answer` is authoritative because verify runs after generate: a claim the passages do not support is
replaced with the not-found message, and `replaced` says whether the text a client streamed differs
from what was stored. A client renders tokens as they arrive and swaps in `answer.answer` when it
lands; nothing else it does with a token is final.
"""
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Iterator, Optional

from . import rag_service
from .db import SessionLocal
from .models import Conversation, Message

log = logging.getLogger("app.streaming")

# Nothing between the server and the browser may hold a stream back: no cache, no proxy buffering.
HEADERS = {"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"}


def frame(event: str, data: dict) -> str:
    """One SSE frame. JSON keeps every payload on the one data line the format allows."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


def _isoformat(moment: datetime) -> str:
    """The instant as ISO 8601 with an offset, which is what a browser parses without guessing."""
    return (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).isoformat()


def clean_citations(citations: Optional[list]) -> list:
    """Citations with the file name the user uploaded, not the hashed name it is stored under."""
    cleaned = []
    for item in citations or []:
        if isinstance(item, dict) and isinstance(item.get("document"), str):
            item = dict(item, document=rag_service.display_name(item["document"]))
        cleaned.append(item)
    return cleaned


def _store(conversation_id: uuid.UUID, result: dict) -> tuple[uuid.UUID, datetime]:
    """Write the assistant turn in its own session, so no session is held across a yield."""
    db = SessionLocal()
    try:
        row = Message(conversation_id=conversation_id, role="assistant",
                      content=result.get("answer") or "", route=result.get("route"),
                      tokens_in=result.get("tokens_in"), tokens_out=result.get("tokens_out"),
                      citations=result.get("citations") or None)
        db.add(row)
        conversation = db.get(Conversation, conversation_id)
        if conversation is not None:  # the history list sorts on this, so a new turn moves it up
            conversation.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(row)
        return row.id, row.created_at
    finally:
        db.close()


def _answer_frame(result: dict, draft: list, stored: tuple) -> dict:
    """The authoritative answer, and whether it differs from the text that was streamed."""
    streamed = "".join(draft).strip()
    answer = result.get("answer") or ""
    return {"answer": answer, "route": result.get("route"),
            "tokens_in": result.get("tokens_in") or 0,
            "tokens_out": result.get("tokens_out") or 0,
            "citations": clean_citations(result.get("citations")),
            "confidence": result.get("confidence"),
            "confidence_label": result.get("confidence_label"),
            "replaced": bool(streamed) and streamed != answer.strip(),
            "message_id": str(stored[0]), "created_at": _isoformat(stored[1])}


def turn(conversation_id: uuid.UUID, user_id: str, question: str, thread_id: str, history: list,
         user_message_id: uuid.UUID) -> Iterator[str]:
    """Every frame for one answer, and the assistant turn written once the graph has finished.

    A client that disconnects mid-answer still gets its turn stored when the graph had already
    produced one: the model work is paid for, so throwing the answer away would only lose it.
    """
    draft: list = []
    result: Optional[dict] = None
    stored: Optional[tuple] = None
    try:
        yield frame("open", {"conversation_id": str(conversation_id),
                             "user_message_id": str(user_message_id)})
        for kind, payload in rag_service.stream_answer(user_id, question, thread_id, history):
            if kind == "token":
                draft.append(payload)
                yield frame("token", {"delta": payload})
            elif kind == "node":
                yield frame("progress", {"node": payload})
            elif kind == "final":
                result = payload
        if result is None:  # the graph ended without a final state: nothing to store
            yield frame("error", {"detail": "the assistant returned nothing; try again"})
            return
        stored = _store(conversation_id, result)
        yield frame("answer", _answer_frame(result, draft, stored))
        yield frame("done", {})
    except GeneratorExit:
        if result is not None and stored is None:
            try:
                _store(conversation_id, result)
            except Exception:  # the client is gone; nothing is left to tell it
                log.exception("could not store the answer of conversation %s", conversation_id)
        raise
    except rag_service.RagUnavailable as exc:
        yield frame("error", {"detail": str(exc)})
    except Exception:  # a failure mid-answer: the frames already sent stand, this one ends the turn
        log.exception("the answer of conversation %s failed", conversation_id)
        yield frame("error", {"detail": "the answer failed; try again"})
