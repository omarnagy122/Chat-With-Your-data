"""The objects a built graph needs at call time, and the retriever cache that hangs off them."""
from dataclasses import dataclass, field
from typing import Any, Optional

from langchain_core.retrievers import BaseRetriever

from .config import Config
from .corpus import Corpus
from .index import Index
from .prompts import Chains
from .retrieval import build_retriever


@dataclass
class Runtime:
    """Everything the nodes read: the corpus, the index, the chains, the database, and the config."""
    config: Config
    corpus: Corpus
    index: Index
    chains: Chains
    db: Any
    schema: str
    _retrievers: dict = field(default_factory=dict, repr=False)

    def retriever(self, user_id: str, document_ids: Optional[list[str]] = None) -> BaseRetriever:
        """The cached fusion retriever for one user and one document filter."""
        key = (user_id, tuple(sorted(document_ids or [])))
        if key not in self._retrievers:
            self._retrievers[key] = build_retriever(self.index.store, self.corpus.chunks,
                                                    self.config, user_id, document_ids)
        return self._retrievers[key]
