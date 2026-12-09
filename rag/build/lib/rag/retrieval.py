"""Retrieval: the user filter, the two retrievers, and the fusion that combines them."""
from typing import Any, Callable, Optional

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from .config import Config
from .constants import (BM25_K, BM25_WEIGHT, FUSE_N, GUARANTEE_TOP1, RRF_C, VECTOR_K, VECTOR_WEIGHT)
from .text import tokens


def user_filter(user_id: str, document_ids: Optional[list[str]] = None) -> Callable[[Document], bool]:
    """The Python-side filter: this user's chunks, narrowed to document_ids when one is given."""
    def ok(doc: Document) -> bool:
        m = doc.metadata
        return m.get("user_id") == user_id and (not document_ids or m.get("document_id") in document_ids)
    return ok


def vector_retriever(store: Any, config: Config, user_id: str,
                     document_ids: Optional[list[str]] = None) -> BaseRetriever:
    """Dense search over the user's chunks. A Chroma store filters inside the store; any other store
    takes the same filter as a Python predicate, because the filter is the store's own API shape."""
    where = {"user_id": user_id}
    if document_ids:
        where = {"$and": [{"user_id": user_id}, {"document_id": {"$in": list(document_ids)}}]}
    try:
        from langchain_chroma import Chroma
        if isinstance(store, Chroma):
            return store.as_retriever(search_kwargs={"k": VECTOR_K, "filter": where})
    except ImportError:  # the vector store package is absent, so the store cannot be Chroma
        pass
    return store.as_retriever(search_kwargs={"k": VECTOR_K,
                                             "filter": user_filter(user_id, document_ids)})


class EmptyRetriever(BaseRetriever):
    """A retriever that finds nothing, for when the user has no chunks to search."""

    def _get_relevant_documents(self, query: str, *, run_manager: Any = None) -> list[Document]:
        """Always empty."""
        return []


class BM25MatchRetriever:
    """Keyword retriever that returns only real matches.

    rank_bm25 floors a negative IDF at zero, so a chunk that shares no term with the query scores
    exactly 0.0. The stock BM25Retriever still hands back its top k, which is how an unrelated chunk
    used to reach the fusion list and hold the GUARANTEE_TOP1 slot. Here a score of 0 or less is not
    a match: it is dropped, and a query that tokenizes to nothing returns an empty list.
    """

    def __init__(self, docs: list[Document], k: int = BM25_K):
        from rank_bm25 import BM25Okapi
        self.docs = docs
        self.k = k
        self.corpus = [tokens(d.page_content) for d in docs]
        self.bm25 = BM25Okapi(self.corpus) if self.corpus else None

    def invoke(self, query: str, config: Any = None, **kwargs: Any) -> list[Document]:
        """The matching chunks, best first, at most k of them. No match returns an empty list."""
        q = tokens(query or "")
        if not q or self.bm25 is None:
            return []
        scores = self.bm25.get_scores(q)
        order = sorted(range(len(self.docs)), key=lambda i: scores[i], reverse=True)
        return [self.docs[i] for i in order if scores[i] > 0][: self.k]


def bm25_retriever(chunks: list[Document], user_id: str,
                   document_ids: Optional[list[str]] = None) -> BaseRetriever:
    """Keyword search over the user's chunks; EmptyRetriever when the user has none."""
    keep = user_filter(user_id, document_ids)
    docs = [c for c in chunks if keep(c)]
    if not docs:
        return EmptyRetriever()
    return BM25MatchRetriever(docs)


class RRFFusionRetriever(BaseRetriever):
    """Reciprocal-rank fusion of the two lists, with each retriever's own first result guaranteed a slot."""

    retrievers: list          # vector retriever and BM25MatchRetriever; only .invoke is used
    weights: list[float]
    n: int = FUSE_N
    c: int = RRF_C

    def _get_relevant_documents(self, query: str, *, run_manager: Any = None) -> list[Document]:
        """The fused list, at most n chunks, each carrying its rrf_score."""
        fused: dict[str, Document] = {}
        score: dict[str, float] = {}
        firsts: list[Document] = []
        for retriever, weight in zip(self.retrievers, self.weights):
            found = retriever.invoke(query)
            for rank, doc in enumerate(found, start=1):
                cid = doc.metadata["chunk_id"]
                fused[cid] = doc
                score[cid] = score.get(cid, 0.0) + weight / (self.c + rank)
            # A retriever that matched nothing has no first result, so it holds no reserved slot.
            if found and GUARANTEE_TOP1:
                firsts.append(found[0])
        ordered: list[Document] = []
        seen: set[str] = set()
        for doc in firsts:
            cid = doc.metadata["chunk_id"]
            if cid not in seen:
                seen.add(cid)
                ordered.append(doc)
        for doc in sorted(fused.values(), key=lambda d: score[d.metadata["chunk_id"]], reverse=True):
            if len(ordered) >= self.n:
                break
            cid = doc.metadata["chunk_id"]
            if cid not in seen:
                seen.add(cid)
                ordered.append(doc)
        ordered = ordered[:self.n]
        for doc in ordered:
            doc.metadata["rrf_score"] = round(score[doc.metadata["chunk_id"]], 5)
        return ordered


def build_retriever(store: Any, chunks: list[Document], config: Config, user_id: str,
                    document_ids: Optional[list[str]] = None) -> BaseRetriever:
    """The fusion retriever for one user and one document filter."""
    return RRFFusionRetriever(
        retrievers=[vector_retriever(store, config, user_id, document_ids),
                    bm25_retriever(chunks, user_id, document_ids)],
        weights=[VECTOR_WEIGHT, BM25_WEIGHT])
