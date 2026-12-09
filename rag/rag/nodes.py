"""The graph's nodes. Each one is a function of the state and the runtime it was built with, and each
one is complete on its own: what it reads, what it writes, and what it does when its model call fails.
"""
import re

from langchain_core.messages import AIMessage, HumanMessage, RemoveMessage

from .constants import (CONFIDENCE_CITATION_WEIGHT, CONFIDENCE_HIGH, CONFIDENCE_MEDIUM,
                        CONFIDENCE_RELEVANCE_WEIGHT, FUSE_N, RELEVANCE_MIN, SNIPPET_CHARS,
                        SUMMARY_TRIGGER)
from .runtime import Runtime
from .sql import exec_sql, guard_sql
from .state import add_errors, build_context, traced
from .text import msg, question_language


@traced("prepare")
def prepare(state: dict, rt: Runtime) -> dict:
    """Read the incoming message, build the context window, and reset every per-turn field.
    A blank message (empty, or whitespace only) ends the turn here with no model call. Anything else,
    including a two-character message, goes down the normal path."""
    msgs = state.get("messages", [])
    question = (msgs[-1].content if msgs else "").strip()
    lang = question_language(question)
    earlier = [m for m in msgs[:-1] if isinstance(m, (HumanMessage, AIMessage))]
    has_history = bool(earlier or (state.get("summary") or "").strip())
    try:
        context, errors = build_context(msgs, state.get("summary", ""), drop_last_human=True), []
    except Exception as exc:
        context, errors = "(no earlier messages)", [f"prepare: {type(exc).__name__}: {exc}"]
    base = {"question": question, "lang": lang, "has_history": has_history, "context": context,
            "route": "", "route_reason": "", "standalone": "", "rewrite_kind": "", "retrieved": [], "graded": [],
            "verdicts": [], "answer": "", "citations": [], "cited_indices": [], "confidence": None,
            "confidence_label": "", "verified": False, "verify_note": "", "llm_failed": False,
            "sql": "", "sql_cols": [], "sql_rows": None, "sql_error": None, "empty_input": False,
            "errors": errors, "trace": []}
    if not question:
        message = msg("empty", lang)
        base.update({"empty_input": True, "document_ids": None, "answer": message,
                     "messages": [AIMessage(content=message)]})
    return base


@traced("rewrite")
def rewrite(state: dict, rt: Runtime) -> dict:
    """Resolve the turn into one standalone question using the history. Falls back to the raw question."""
    question = state.get("question", "")
    try:
        out = rt.chains.rewrite.invoke({"context": state.get("context") or "(no earlier messages)",
                                        "question": question})
        standalone = (out.standalone_question or "").strip()
        return {"standalone": standalone or question, "rewrite_kind": out.kind}
    except Exception as exc:
        return {"standalone": question, "errors": add_errors(state, "rewrite", exc)}


@traced("route")
def route(state: dict, rt: Runtime) -> dict:
    """Send the turn to retrieve, sql or chat. Falls back to retrieve, the route that answers from a source."""
    try:
        decision = rt.chains.route.invoke({"docs": rt.corpus.catalog, "sample": rt.corpus.sample_text,
                                           "context": state.get("context", ""),
                                           "question": state.get("standalone") or state["question"]})
        return {"route": decision.route, "route_reason": decision.reason}
    except Exception as exc:
        return {"route": "retrieve", "route_reason": "router failed, searching the documents",
                "errors": add_errors(state, "route", exc)}


@traced("retrieve")
def retrieve(state: dict, rt: Runtime) -> dict:
    """Hybrid search on the resolved question. A failure returns no chunks and is recorded."""
    query = state.get("standalone") or state["question"]
    try:
        retriever = rt.retriever(state["user_id"], state.get("document_ids"))
        return {"retrieved": retriever.invoke(query)}
    except Exception as exc:
        return {"retrieved": [], "errors": add_errors(state, "retrieve", exc)}


@traced("grade")
def grade(state: dict, rt: Runtime) -> dict:
    """Score each candidate and keep the ones at or above RELEVANCE_MIN. A failure keeps every
    candidate unscored, so the turn can still answer from what was retrieved."""
    docs = state.get("retrieved") or []
    if not docs:
        return {"graded": [], "verdicts": []}
    blocks = "\n\n".join(
        f"[{i}] ({d.metadata['document_name']}, {d.metadata['location_kind']} {d.metadata['location']})\n"
        f"{d.page_content}" for i, d in enumerate(docs, 1))
    try:
        out = rt.chains.grade.invoke({"question": state.get("standalone") or state["question"],
                                      "passages": blocks})
        scores = {s.index: s.score for s in out.scores}
        graded = [{"document": d, "score": scores.get(i, 0.0)}
                  for i, d in enumerate(docs, 1) if scores.get(i, 0.0) >= RELEVANCE_MIN]
        return {"graded": graded, "verdicts": [scores.get(i, 0.0) for i in range(1, len(docs) + 1)]}
    except Exception as exc:
        return {"graded": [{"document": d, "score": 0.0} for d in docs],
                "verdicts": [0.0] * len(docs), "errors": add_errors(state, "grade", exc)}


@traced("generate")
def generate(state: dict, rt: Runtime) -> dict:
    """Answer from the kept passages only. Nothing kept means NOT_FOUND with no model call; a failed
    call returns a short busy message in the question's language."""
    lang = state.get("lang") or question_language(state.get("question", ""))
    not_found = msg("not_found", lang)
    graded = (state.get("graded") or [])[:FUSE_N]
    if not graded:
        return {"answer": not_found}
    blocks = "\n\n".join(
        f"[{i}] ({g['document'].metadata['document_name']}, {g['document'].metadata['location_kind']} "
        f"{g['document'].metadata['location']})\n{g['document'].page_content}"
        for i, g in enumerate(graded, 1))
    try:
        answer = rt.chains.generate.invoke({"passages": blocks,
                                            "question": state.get("standalone") or state["question"]}).strip()
    except Exception as exc:
        return {"answer": msg("busy", lang), "llm_failed": True, "errors": add_errors(state, "generate", exc)}
    if answer.upper().replace("_", " ").strip().rstrip(".") == "NO ANSWER":
        answer = not_found
    return {"answer": answer, "graded": graded}


@traced("verify")
def verify(state: dict, rt: Runtime) -> dict:
    """Check every cited claim against its passage. An uncited answer becomes NOT_FOUND; a failed
    check keeps the answer and marks it unverified."""
    lang = state.get("lang") or question_language(state.get("question", ""))
    not_found = msg("not_found", lang)
    answer = state.get("answer", "")
    graded = state.get("graded") or []
    if state.get("llm_failed"):
        return {"verified": False, "verify_note": "generation failed, the busy message is kept"}
    if not answer or answer == not_found:
        return {"verified": False, "verify_note": "nothing relevant retrieved"}
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer) if 1 <= int(n) <= len(graded)})
    if not cited:
        return {"answer": not_found, "citations": [], "verified": False,
                "verify_note": "answer had no citation, so it is ungrounded"}
    blocks = "\n\n".join(f"[{i}] {graded[i - 1]['document'].page_content}" for i in cited)
    try:
        out = rt.chains.verify.invoke({"passages": blocks, "answer": answer})
    except Exception as exc:
        return {"verified": False, "cited_indices": cited,
                "verify_note": f"checker unavailable ({type(exc).__name__}); answer kept as generated",
                "errors": add_errors(state, "verify", exc)}
    if not out.supported:
        return {"answer": not_found, "citations": [], "verified": False,
                "verify_note": out.reason or "an unsupported claim"}
    return {"verified": True, "cited_indices": cited, "verify_note": out.reason}


@traced("respond")
def respond(state: dict, rt: Runtime) -> dict:
    """Turn the answer into citations and a confidence, append the assistant message, and clear the
    per-request document filter before the turn is checkpointed. Confidence is filled on the retrieve
    branch only; a sql or chat turn leaves it empty, because nothing about those answers was scored."""
    lang = state.get("lang") or question_language(state.get("question", ""))
    not_found = msg("not_found", lang)
    out = {"document_ids": None}
    if state.get("route") == "retrieve":
        graded = state.get("graded") or []
        cited = state.get("cited_indices", [])
        kept = graded[:FUSE_N]
        mean_rel = (sum(g.get("score", 0.0) for g in kept) / len(kept)) if kept else 0.0
        citations = []
        if state.get("answer") != not_found:
            for i in cited:
                meta = graded[i - 1]["document"].metadata
                citations.append({"index": i, "document": meta["document_name"],
                                  "location": f"{meta['location_kind']} {meta['location']}",
                                  "relevance": round(graded[i - 1].get("score", 0.0), 2),
                                  "snippet": " ".join(graded[i - 1]["document"].page_content.split())[:SNIPPET_CHARS]})
        if citations:
            sentences = len(re.findall(r"[.!?]\s", state["answer"])) + 1
            conf = round(CONFIDENCE_RELEVANCE_WEIGHT * mean_rel
                         + CONFIDENCE_CITATION_WEIGHT * min(1.0, len(cited) / sentences), 2)
            out.update({"citations": citations, "confidence": conf,
                        "confidence_label": ("high" if conf >= CONFIDENCE_HIGH
                                             else "medium" if conf >= CONFIDENCE_MEDIUM else "low")})
        else:
            out.update({"citations": [], "confidence": 0.0, "confidence_label": "none"})
    elif state.get("route") == "chat":
        out.update({"citations": []})  # a chat answer has no confidence: nothing was measured
    out["messages"] = [AIMessage(content=state.get("answer") or not_found)]
    return out


@traced("sql")
def sql(state: dict, rt: Runtime) -> dict:
    """Write one query and run it, retrying once with the database's own error. A failure keeps the
    raw error in state (sql_error and errors) and never puts it in the answer."""
    question = state.get("standalone") or state["question"]
    try:
        out = rt.chains.sql.invoke({"schema": rt.schema, "question": question})
    except Exception as exc:
        return {"sql": "", "sql_error": f"model failed ({type(exc).__name__})", "sql_rows": None,
                "errors": add_errors(state, "sql", exc)}
    query = out.sql
    try:
        cols, rows = exec_sql(rt.db, query)
    except Exception as exc:
        try:
            retry = rt.chains.sql.invoke({"schema": rt.schema + f"\nYour previous query failed: {exc}",
                                          "question": question})
            query = retry.sql
            cols, rows = exec_sql(rt.db, query)
        except Exception as exc2:
            return {"sql": query, "sql_error": str(exc2), "sql_rows": None,
                    "errors": add_errors(state, "sql", exc2)}
    return {"sql": guard_sql(query), "sql_cols": cols, "sql_rows": rows, "sql_error": None}


@traced("sql_answer")
def sql_answer(state: dict, rt: Runtime) -> dict:
    """Format the rows. No rows, or a failed query, gives a generic message in the question's language;
    the raw error stays in state."""
    lang = state.get("lang") or question_language(state.get("question", ""))
    if not state.get("sql_rows"):
        error = state.get("sql_error")
        answer = msg("sql_error", lang) if error else msg("sql_empty", lang, name=rt.corpus.table_source)
        return {"answer": answer, "citations": [], "verified": False,
                "verify_note": f"query returned no rows ({error or 'empty'})"}
    cols, rows = state["sql_cols"], state["sql_rows"]
    body = "\n".join([" | ".join(cols), " | ".join("---" for _ in cols)]
                     + [" | ".join(str(v) for v in row) for row in rows])
    header = msg("sql_header", lang, name=rt.corpus.table_source, sheet=rt.corpus.table_sheet,
                 rows=rt.corpus.table_rows)
    return {"answer": f"{header}\n\n{body}",
            "citations": [{"index": 1, "document": rt.corpus.table_source,
                           "location": f"sheet {rt.corpus.table_sheet}, {rt.corpus.table_rows} rows",
                           "relevance": 1.0, "snippet": state["sql"]}],
            "verified": True, "verify_note": "computed by the database, not by the model"}


@traced("chat")
def chat(state: dict, rt: Runtime) -> dict:
    """One or two sentences for a greeting. A failed call returns the busy message."""
    lang = state.get("lang") or question_language(state.get("question", ""))
    try:
        return {"answer": rt.chains.chat.invoke({"question": state["question"]}).strip(),
                "citations": [], "verified": True, "verify_note": "no documents needed"}
    except Exception as exc:
        return {"answer": msg("busy", lang), "llm_failed": True, "citations": [], "verified": False,
                "verify_note": "chat failed", "errors": add_errors(state, "chat", exc)}


@traced("summarize")
def summarize(state: dict, rt: Runtime) -> dict:
    """Once the thread holds more than SUMMARY_TRIGGER of his messages, fold the oldest into the
    summary and drop them from state. A failure leaves the window as it is."""
    msgs = state.get("messages", [])
    user_positions = [i for i, m in enumerate(msgs) if isinstance(m, HumanMessage)]
    if len(user_positions) <= SUMMARY_TRIGGER:
        return {}
    older = msgs[:user_positions[len(user_positions) - SUMMARY_TRIGGER]]
    if not older:
        return {}
    rendered = "\n".join(
        f"{'user' if isinstance(m, HumanMessage) else 'assistant'}: {m.content}" for m in older)
    try:
        summary = rt.chains.summarize.invoke({"summary": state.get("summary") or "(none)",
                                              "messages": rendered})
    except Exception as exc:
        return {"errors": (state.get("errors") or []) + [f"summarize: {type(exc).__name__}: {exc}"]}
    return {"summary": summary.strip(), "messages": [RemoveMessage(id=m.id) for m in older]}
