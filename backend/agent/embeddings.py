"""Embeddings.

One function. The provider sits behind it so that swapping is a change here
plus a re-ingest, rather than a change everywhere.

Static local embeddings, from model2vec. The reasoning is in docs/adr/0006, and
the short version is that the chat provider has no embeddings endpoint, a hosted
encoder brings usage quotas, and a local transformer does not fit in the memory
the free tier gives you. This one is numpy and a tokeniser, it has no quota, it
needs no key, and it runs the same in tests and in continuous integration as it
does in production, so nothing here has to be stubbed.
"""

import os
import threading

DEFAULT_MODEL = "minishlab/potion-base-8M"
DIMENSIONS = 256

_model = None
_lock = threading.Lock()


def _load():
    """Loaded once, on first use.

    Import is deferred so that the migration runner, the seed loader and the
    identity tests do not pay for a model they never touch.
    """
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                from model2vec import StaticModel

                _model = StaticModel.from_pretrained(os.environ.get("EMBEDDING_MODEL", DEFAULT_MODEL))
                if _model.dim != DIMENSIONS:
                    raise RuntimeError(
                        f"embedding model produces {_model.dim} dimensions, "
                        f"but doc_chunks.embedding is vector({DIMENSIONS})"
                    )
    return _model


def embed(texts: list[str]) -> list[list[float]]:
    """Encode a batch. Order in, order out."""
    if not texts:
        return []
    vectors = _load().encode(texts)
    return [[float(value) for value in vector] for vector in vectors]


def embed_one(text: str) -> list[float]:
    return embed([text])[0]


def to_pgvector(vector: list[float]) -> str:
    """pgvector's text input format. asyncpg has no native codec for it, and
    registering one buys nothing when every write goes through this function."""
    return "[" + ",".join(f"{value:.6f}" for value in vector) + "]"
