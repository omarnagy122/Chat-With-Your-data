"""The facade: build a corpus, an index and a graph from configuration, then run turns on it."""
from dataclasses import dataclass
from typing import Any, Callable, Optional, Union

from langchain_core.messages import HumanMessage

from .config import Config
from .corpus import Corpus
from .graph import build_graph
from .index import Index, build_index
from .llm import LLM, resolve_key
from .prompts import Chains, build_chains
from .runtime import Runtime
from .sql import build_db, schema_text


@dataclass
class RAG:
    """A built assistant: the runtime it reads from and the compiled graph it runs."""
    runtime: Runtime
    graph: Any

    @classmethod
    def build(cls, corpus: Corpus, config: Config,
              key_or_resolver: Union[str, Callable[[], str], None] = None, *,
              index: Optional[Index] = None, embeddings: Any = None, store: Any = None,
              chains: Optional[Chains] = None, db: Any = None) -> "RAG":
        """Build the index, the chains and the database, then compile the graph.

        embeddings, store, chains and db are dependency seams: a test passes its own, a deployment
        passes nothing and gets the production objects. The key is only read when the chains are built
        here, so a deployment that injects chains never needs one.
        """
        index = build_index(corpus, config, embeddings=embeddings, store=store) if index is None else index
        chains = build_chains(LLM(key=resolve_key(key_or_resolver), config=config)) if chains is None else chains
        db = build_db(corpus) if db is None else db
        runtime = Runtime(config=config, corpus=corpus, index=index, chains=chains, db=db,
                          schema=schema_text(corpus))
        return cls(runtime=runtime, graph=build_graph(runtime))

    def invoke(self, question: str, thread_id: str = "conv-1",
               user_id: Optional[str] = None) -> dict:
        """One turn on one thread, and the state it produced."""
        config = {"configurable": {"thread_id": thread_id}}
        return self.graph.invoke({"messages": [HumanMessage(content=question)],
                                  "user_id": user_id or self.runtime.config.user_id}, config)

    def state(self, thread_id: str = "conv-1") -> dict:
        """The checkpointed state of one thread."""
        return self.graph.get_state({"configurable": {"thread_id": thread_id}}).values
