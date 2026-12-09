"""Deployment configuration: the four values a deployment chooses, and nothing else.

A caller builds one of these and passes it in. The package never reads an environment variable, a
secret store, or a hardcoded path on its own.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    """Whose data it is, where the index lives, and which two models answer."""
    user_id: str            # the value every chunk is tagged with and every search is filtered by
    chroma_dir: str         # directory the vector store persists to
    model_id: str           # chat model the graph calls
    embed_model: str        # embedding model the index is built with
