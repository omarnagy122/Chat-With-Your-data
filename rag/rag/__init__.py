"""A document assistant: ingestion, a hybrid index, a routed graph, and the answers it produces.

The package holds the pipeline and nothing about where it runs. A host supplies a directory of files,
a Config, and a key (or a callable that returns one); everything else is built here.
"""
from .app import RAG
from .config import Config
from .corpus import Corpus, ingest_corpus
from .graph import NODES, build_graph
from .index import Index, build_index
from .llm import LLM, resolve_key
from .runtime import Runtime
from .sql import build_db, exec_sql, guard_sql

__all__ = ["RAG", "Config", "Corpus", "ingest_corpus", "NODES", "build_graph", "Index",
           "build_index", "LLM", "resolve_key", "Runtime", "build_db", "exec_sql", "guard_sql"]
