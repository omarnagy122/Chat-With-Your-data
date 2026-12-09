"""Every prompt, and the chains built from them. One prompt, one chain, nothing else here."""
from dataclasses import dataclass
from typing import Any

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from .constants import SUMMARY_MAX_WORDS
from .llm import GradeScores, LLM, RewriteResult, RouteDecision, SQLQuery, VerifyResult


ROUTE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "[task:route] You are the router of a document assistant. Pick exactly one route.\n"
               "sql = aggregate or filter over the spreadsheet table.\n"
               "retrieve = the answer is stated in document text.\n"
               "chat = greeting, small talk, or a question about what the assistant does.\n"
               "Use the history to understand a follow-up question.\n"
               "A short or fragment follow-up such as 'And the warranty?' or 'والضمان؟' refers to the previous\n"
               "question: route it the same way that question was routed, never as chat. Chat is only for a\n"
               "greeting or a question about you, the assistant.\n"
               'Return JSON only: {{"route": "sql" | "retrieve" | "chat", "reason": "one short sentence"}}'),
    ("human", "Documents:\n{docs}\n\nTable sample:\n{sample}\n\nHistory:\n{context}\n\nQuestion: {question}"),
])

REWRITE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "[task:rewrite] Turn the question into one standalone question that can be searched on its own. "
               "Use the history to resolve pronouns, fragments and follow-ups. Keep names, numbers and plan "
               "names exactly as written, and keep the question's language.\n"
               "Keep the question's type. Never convert it into a different kind of question:\n"
               "- a yes/no question stays yes/no\n"
               "- a quantity question stays a quantity question\n"
               "- a noun-phrase fragment takes the type of the question it follows: after a yes/no question "
               "about a policy, 'والضمان؟' becomes 'هل الضمان مشمول؟', not 'كم مدة الضمان؟'\n"
               "If the question is already standalone, return it unchanged.\n"
               "Also say what kind of turn this is. \"chat\" only when the resolved message is a greeting, "
               "thanks, or a question about what the assistant itself does. Every question about the documents, "
               "the sales table or anything in them is \"data\", and so is anything you are unsure about.\n"
               'Return JSON only: {{"standalone_question": "...", "kind": "data"}}'),
    ("human", "History:\n{context}\n\nQuestion: {question}"),
])

GRADE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "[task:grade] You are a relevance grader (ISREL). For each numbered passage decide whether it "
               "helps answer the question. Score 0.0 to 1.0. Topically related is not relevant.\n"
               'Return JSON only: {{"scores": [{{"index": 1, "score": 0.0}}]}}'),
    ("human", "Question: {question}\n\nPassages:\n\n{passages}"),
])

GENERATE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "[task:generate] You answer strictly from the numbered passages. Every claim carries its passage "
               "number in brackets, like [1]. No outside knowledge. If the passages do not contain the answer, "
               "reply with exactly NO_ANSWER and nothing else. Answer in the language of the question, at most "
               "4 sentences."),
    ("human", "Passages:\n\n{passages}\n\nQuestion: {question}"),
])

VERIFY_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "[task:verify] You are a faithfulness checker (ISSUP). Decide whether every claim in the answer is "
               "supported by the passage it cites.\n"
               'Return JSON only: {{"supported": true, "unsupported_claims": [], "reason": "one short sentence"}}'),
    ("human", "Passages:\n\n{passages}\n\nAnswer: {answer}"),
])

SQL_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "[task:sql] Write one DuckDB query that answers the question. SELECT only, no DDL, no multiple "
               "statements, aggregate with SUM/COUNT/AVG/ROUND when asked for totals.\n"
               'Return JSON only: {{"sql": "SELECT ..."}}'),
    ("human", "{schema}\n\nQuestion: {question}"),
])

CHAT_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "[task:chat] You are a document assistant. The user greeted you or asked what you do. Answer in "
               "one or two short sentences, in the language they used."),
    ("human", "{question}"),
])

SUMMARY_PROMPT = ChatPromptTemplate.from_messages([
    ("system", "[task:summarize] Merge the earlier summary and the new messages into one compact summary. "
               "Keep what the user asked, what was answered, and which documents came up. Drop pleasantries. "
               f"At most {SUMMARY_MAX_WORDS} words. Return plain text."),
    ("human", "Earlier summary:\n{summary}\n\nNew messages:\n{messages}"),
])


@dataclass(frozen=True)
class Chains:
    """The eight callables the nodes use. A test passes its own object with the same attributes."""
    route: Any
    rewrite: Any
    grade: Any
    verify: Any
    sql: Any
    generate: Any
    chat: Any
    summarize: Any


def build_chains(llm: LLM) -> Chains:
    """Every chain, built from one model layer: structured where the answer is scored, plain where it is text."""
    return Chains(
        route=ROUTE_PROMPT | llm.structured(RouteDecision, "route"),
        rewrite=REWRITE_PROMPT | llm.structured(RewriteResult, "rewrite"),
        grade=GRADE_PROMPT | llm.structured(GradeScores, "grade"),
        verify=VERIFY_PROMPT | llm.structured(VerifyResult, "verify"),
        sql=SQL_PROMPT | llm.structured(SQLQuery, "sql"),
        generate=GENERATE_PROMPT | llm.model("generate") | StrOutputParser(),
        chat=CHAT_PROMPT | llm.model("generate") | StrOutputParser(),
        summarize=SUMMARY_PROMPT | llm.model("generate") | StrOutputParser(),
    )
