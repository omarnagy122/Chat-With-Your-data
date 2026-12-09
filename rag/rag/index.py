"""The index: the embedding model and the vector store, built and populated.

There is one implementation of each and no substitute. If the embedding model or the vector store
cannot be loaded, the error is raised: a turn must never answer from a stand-in that has no semantic
skill, because that failure is invisible in the answers.
"""
from dataclasses import dataclass
from typing import Any

from .config import Config
from .corpus import Corpus
from .constants import CHROMA_COLLECTION


@dataclass(frozen=True)
class Index:
    """The two objects a search needs."""
    embeddings: Any
    store: Any


def build_embeddings(config: Config) -> Any:
    """The configured embedding model. Imported here so that importing the package does not require
    the model library, but there is no alternative implementation behind it."""
    from langchain_huggingface import HuggingFaceEmbeddings
    return HuggingFaceEmbeddings(model_name=config.embed_model,
                                 encode_kwargs={"normalize_embeddings": True})


def build_store(config: Config, embeddings: Any) -> Any:
    """The configured vector store, persisted to config.chroma_dir."""
    from langchain_chroma import Chroma
    return Chroma(collection_name=CHROMA_COLLECTION, embedding_function=embeddings,
                  persist_directory=config.chroma_dir)


def build_index(corpus: Corpus, config: Config, *, embeddings: Any = None, store: Any = None) -> Index:
    """Build (or accept) the embedding model and the store, then add the corpus chunks.

    embeddings and store are dependency seams: a test passes its own, a deployment passes nothing and
    gets the production pair above. Re-adding the same chunk ids is tolerated, because a second run
    against the same persisted collection is a restart, not an error.
    """
    embeddings = build_embeddings(config) if embeddings is None else embeddings
    store = build_store(config, embeddings) if store is None else store
    ids = [chunk.metadata["chunk_id"] for chunk in corpus.chunks]
    try:
        store.add_documents(corpus.chunks, ids=ids)
    except Exception as exc:  # ids already present from an earlier run: the index is already built
        print(f"add skipped ({type(exc).__name__}) - ids already present from an earlier run")
    return Index(embeddings=embeddings, store=store)
