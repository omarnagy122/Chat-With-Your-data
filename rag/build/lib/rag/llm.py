"""The model layer: the key a caller supplies, the shape each call may return, and the client itself."""
from dataclasses import dataclass
from typing import Any, Callable, Literal, Union

from langchain_groq import ChatGroq
from pydantic import BaseModel, Field

from .config import Config
from .constants import MAX_TOKENS, MODEL_MAX_RETRIES, MODEL_TEMPERATURE

KEY_ERROR = ("GROQ_API_KEY is not set. Put it in .env next to this notebook as GROQ_API_KEY=your_key, "
             "or export GROQ_API_KEY, or add it to Colab Secrets as GROQ_API_KEY, then run this cell again.")


class RouteDecision(BaseModel):
    """The router's answer: one route, and why it chose it."""

    route: Literal["retrieve", "sql", "chat"]
    reason: str = ""


class RewriteResult(BaseModel):
    """The rewrite's answer: one standalone question, and whether the turn is small talk or a data question."""

    standalone_question: str
    kind: Literal["chat", "data"] = "data"  # "chat" only for a greeting or a question about the assistant


class GradeItem(BaseModel):
    """One chunk's relevance, 0.0 to 1.0, keyed by its position in the list it was shown."""

    index: int
    score: float


class GradeScores(BaseModel):
    """The grader's answer: one score per chunk."""

    scores: list[GradeItem] = Field(default_factory=list)


class VerifyResult(BaseModel):
    """The verifier's answer: whether every claim in the draft is supported by the chunks."""

    supported: bool
    unsupported_claims: list[str] = Field(default_factory=list)
    reason: str = ""


class SQLQuery(BaseModel):
    """The SQL writer's answer: one read-only query."""

    sql: str


def resolve_key(key_or_resolver: Union[str, Callable[[], str], None]) -> str:
    """The API key, taken from what the caller passed: a key, or a callable that returns one.

    The package never reads an environment variable or a secret store itself, so the host decides where
    the key comes from. An empty result raises the message the user reads.
    """
    key = key_or_resolver() if callable(key_or_resolver) else (key_or_resolver or "")
    key = (key or "").strip()
    if not key:
        raise RuntimeError(KEY_ERROR)
    return key


@dataclass(frozen=True)
class LLM:
    """The chat model, per step, with that step's output cap and the shared retry budget."""
    key: str
    config: Config

    def model(self, step: str) -> ChatGroq:
        """A chat model for one step."""
        return ChatGroq(model=self.config.model_id, api_key=self.key, temperature=MODEL_TEMPERATURE,
                        max_tokens=MAX_TOKENS[step], max_retries=MODEL_MAX_RETRIES)

    def structured(self, schema: type[BaseModel], step: str) -> Any:
        """The same model, forced to answer in the shape of `schema` through json_mode."""
        return self.model(step).with_structured_output(schema, method="json_mode")
