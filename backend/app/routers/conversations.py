"""Conversations and their turns, answered by the rag package."""
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .. import rag_service, streaming
from ..config import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, settings
from ..deps import get_db, current_user
from ..models import Conversation, Message, User
from ..ratelimit import retry_after
from ..schemas import (AnswerOut, AskRequest, ConversationDetail, ConversationOut,
                       ConversationPatch, ConversationRequest, ConversationSummary, MessageOut,
                       Page)

router = APIRouter(prefix="/conversations", tags=["conversations"])


def _owned(db: Session, user: User, conversation_id: uuid.UUID) -> Conversation:
    """The conversation, if it belongs to this user; 404 otherwise."""
    row = db.get(Conversation, conversation_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="no such conversation")
    return row


def _history(db: Session, conversation: Conversation) -> list:
    """Every turn of this conversation, oldest first, as the graph reads it."""
    return [{"role": row.role, "content": row.content}
            for row in db.execute(select(Message)
                                  .where(Message.conversation_id == conversation.id)
                                  .order_by(Message.created_at)).scalars().all()]


def _rows_for_page(db: Session, user: User, limit: int, offset: int) -> Page[ConversationSummary]:
    """One page of conversations, each with its turn count, last turn and last cited source.

    Two extra queries for the whole page, not one per row: the counts in one grouped query, and the
    newest cited turn per conversation in one DISTINCT ON.
    """
    mine = Conversation.user_id == user.id
    total = db.execute(select(func.count()).select_from(Conversation).where(mine)).scalar_one()
    rows = db.execute(select(Conversation).where(mine)
                      .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
                      .limit(limit).offset(offset)).scalars().all()
    counts: dict = {}
    sources: dict = {}
    ids = [row.id for row in rows]
    if ids:
        for conversation_id, count, newest in db.execute(
                select(Message.conversation_id, func.count(Message.id), func.max(Message.created_at))
                .where(Message.conversation_id.in_(ids))
                .group_by(Message.conversation_id)):
            counts[conversation_id] = (count, newest)
        for conversation_id, citations in db.execute(
                select(Message.conversation_id, Message.citations)
                .where(Message.conversation_id.in_(ids), Message.citations.is_not(None))
                .order_by(Message.conversation_id, Message.created_at.desc())
                .distinct(Message.conversation_id)):
            first = citations[0] if isinstance(citations, list) and citations else None
            if isinstance(first, dict) and isinstance(first.get("document"), str):
                sources[conversation_id] = rag_service.display_name(first["document"])
    items = []
    for row in rows:
        count, newest = counts.get(row.id, (0, None))
        items.append(ConversationSummary(
            id=row.id, title=row.title, created_at=row.created_at, updated_at=row.updated_at,
            message_count=count, last_message_at=newest, last_source=sources.get(row.id)))
    return Page[ConversationSummary](items=items, total=total, limit=limit, offset=offset,
                                     has_more=offset + len(items) < total)


def _question_limit(user: User) -> None:
    """429 with Retry-After when this user has asked too often inside the window."""
    wait = retry_after(str(user.id), settings.ask_rate_limit, settings.ask_rate_window_seconds)
    if wait:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail=f"too many questions: {settings.ask_rate_limit} per "
                                   f"{settings.ask_rate_window_seconds} seconds. "
                                   f"Try again in {wait} s.",
                            headers={"Retry-After": str(wait)})


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ConversationOut)
def create(body: ConversationRequest, user: User = Depends(current_user),
           db: Session = Depends(get_db)) -> ConversationOut:
    """Start an empty conversation."""
    row = Conversation(user_id=user.id, title=body.title)
    db.add(row)
    db.commit()
    return ConversationOut.model_validate(row)


@router.get("", response_model=Page[ConversationSummary],
            description="One page of this user's conversations, most recently updated first, each "
                        "with its turn count, its newest turn and the source that turn cited. "
                        "`limit` is 1 to " + str(MAX_PAGE_SIZE) + " (default "
                        + str(DEFAULT_PAGE_SIZE) + "), `offset` counts from 0.")
def list_conversations(limit: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
                       offset: int = Query(default=0, ge=0),
                       user: User = Depends(current_user),
                       db: Session = Depends(get_db)) -> Page[ConversationSummary]:
    """One page of this user's conversations, with the numbers the History screen shows."""
    return _rows_for_page(db, user, limit, offset)


@router.get("/{conversation_id}", response_model=ConversationDetail)
def detail(conversation_id: uuid.UUID, user: User = Depends(current_user),
           db: Session = Depends(get_db)) -> ConversationDetail:
    """One conversation and every turn in it, oldest first."""
    conversation = _owned(db, user, conversation_id)
    rows = db.execute(select(Message).where(Message.conversation_id == conversation.id)
                      .order_by(Message.created_at)).scalars().all()
    messages = []
    for row in rows:
        item = MessageOut.model_validate(row)
        item.citations = streaming.clean_citations(row.citations) or None
        messages.append(item)
    return ConversationDetail(conversation=ConversationOut.model_validate(conversation),
                              messages=messages)


@router.patch("/{conversation_id}", response_model=ConversationOut,
              description="Rename a conversation. `{\"title\": \"...\"}` sets it, `{\"title\": null}` "
                          "clears it back to unnamed. The updated time is left alone, so renaming "
                          "does not move the conversation to the top of the list.")
def rename(conversation_id: uuid.UUID, body: ConversationPatch,
           user: User = Depends(current_user),
           db: Session = Depends(get_db)) -> ConversationOut:
    """Set or clear one conversation's title, without touching when it was last used."""
    conversation = _owned(db, user, conversation_id)
    if "title" not in body.model_fields_set:  # nothing to change
        return ConversationOut.model_validate(conversation)
    title: Optional[str] = body.title.strip() if isinstance(body.title, str) else None
    if isinstance(body.title, str) and not title:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail="a title cannot be empty; send null to clear it")
    db.execute(update(Conversation).where(Conversation.id == conversation.id)
               .values(title=title, updated_at=Conversation.updated_at))
    db.commit()
    db.refresh(conversation)
    return ConversationOut.model_validate(conversation)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT,
               responses={204: {"description": "deleted, with every turn in it"}},
               description="Delete one conversation and every turn in it.")
def delete(conversation_id: uuid.UUID, user: User = Depends(current_user),
           db: Session = Depends(get_db)) -> Response:
    """Delete one conversation; the database drops its turns with it."""
    conversation = _owned(db, user, conversation_id)
    db.delete(conversation)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{conversation_id}/messages", response_model=AnswerOut)
def ask(conversation_id: uuid.UUID, body: AskRequest, user: User = Depends(current_user),
        db: Session = Depends(get_db)) -> AnswerOut:
    """One question through the existing graph, with both turns stored, as one JSON answer."""
    conversation = _owned(db, user, conversation_id)
    _question_limit(user)
    history = _history(db, conversation)
    db.add(Message(conversation_id=conversation.id, role="user", content=body.content))
    db.commit()
    # The history goes to the graph on every turn, so the checkpointer thread is used once and the
    # turn is named after the conversation it belongs to.
    thread_id = f"{conversation.id}:{uuid.uuid4()}"
    try:
        out = rag_service.answer(str(user.id), body.content, thread_id, history)
    except rag_service.RagUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail=str(exc)) from exc
    # Stored as the graph reported them; the hash prefix the index uses is stripped on the way out,
    # in one place, so a stored name is never cleaned twice.
    row = Message(conversation_id=conversation.id, role="assistant", content=out["answer"],
                  route=out["route"], tokens_in=out["tokens_in"], tokens_out=out["tokens_out"],
                  citations=out.get("citations") or None)
    db.add(row)
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return AnswerOut(answer=out["answer"], route=out["route"], tokens_in=out["tokens_in"],
                     tokens_out=out["tokens_out"],
                     citations=streaming.clean_citations(out.get("citations")),
                     message_id=row.id, created_at=row.created_at)


@router.post("/{conversation_id}/messages/stream",
             responses={200: {"content": {"text/event-stream": {}},
                              "description": "the frames described in app/streaming.py"},
                        429: {"description": "too many questions, with Retry-After"},
                        503: {"description": "the assistant is not available at all"}},
             description="The same turn as POST /{id}/messages, as server-sent events: `progress` "
                         "for each graph node that finishes, `token` for each piece of the answer "
                         "while it is written, then one `answer` frame with the stored turn, which "
                         "is authoritative because verify can replace the answer. The rate limit "
                         "and the missing-package and missing-key checks happen before the first "
                         "frame, so they are ordinary JSON errors (429, 503).")
def ask_stream(conversation_id: uuid.UUID, body: AskRequest, user: User = Depends(current_user),
               db: Session = Depends(get_db)) -> StreamingResponse:
    """One question as a stream of events, with both turns stored."""
    conversation = _owned(db, user, conversation_id)
    _question_limit(user)
    try:
        rag_service.ensure_available()  # a turn that cannot work is a 503, not a broken stream
    except rag_service.RagUnavailable as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail=str(exc)) from exc
    history = _history(db, conversation)
    question = Message(conversation_id=conversation.id, role="user", content=body.content)
    db.add(question)
    db.commit()
    db.refresh(question)
    thread_id = f"{conversation.id}:{uuid.uuid4()}"
    return StreamingResponse(
        streaming.turn(conversation.id, str(user.id), body.content, thread_id, history, question.id),
        media_type="text/event-stream", headers=streaming.HEADERS)
