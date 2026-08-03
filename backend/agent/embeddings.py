"""Embeddings.

One function, one provider choice, made explicitly.

The hosted encoder is Vertex text-embedding-005 at 768 dimensions, reached
through the express endpoint with an API key. Measured against the local
encoder on the seeded corpus it ranks 4 of 5 paraphrased questions correctly
against 3 of 5, and it does so with far more confidence: its correct answers
score between 0.55 and 0.63, where the local encoder's scrape in at 0.15, which
is close enough to noise that the ranking is luck rather than understanding.

The local encoder remains, because continuous integration has no credential and
a fork's pull request must still be able to run the whole suite. It produces 256
dimensions, so it is projected up to 768. That projection adds no information
and is not pretending to: it exists so the pipeline has the right shape without
a credential, and it approximately preserves relative distances, which is all
the ordering assertions need.

**The provider is selected explicitly, never by catching an exception.** A
missing credential in production must fail loudly rather than quietly leaving
retrieval materially worse than the documentation claims.
"""

import json
import logging
import os
import threading
import urllib.error
import urllib.request

import numpy as np

# Imported for the key and, incidentally, because importing it loads the
# environment file. Without that, anything importing this module first would see
# no key and quietly select the local encoder, which is the silent downgrade the
# explicit selection below exists to prevent.
from config import settings

DIMENSIONS = 768

LOCAL_MODEL = "minishlab/potion-base-8M"
LOCAL_DIMENSIONS = 256

VERTEX_MODEL = "text-embedding-005"
VERTEX_URL = "https://aiplatform.googleapis.com/v1/publishers/google/models/{model}:predict"
VERTEX_BATCH = 100
REQUEST_TIMEOUT_SECONDS = 60

PROVIDERS = ("vertex", "local")

# Seeded, so the projection is identical across processes and runs. Anything
# else would mean a chunk embedded today failing to match a query embedded
# tomorrow.
_PROJECTION_SEED = 20260730


class EmbeddingError(Exception):
    """The encoder was unreachable, misconfigured, or returned something unusable."""


_model = None
_projection = None
_lock = threading.Lock()


def active_provider() -> str:
    """Which encoder will be used, decided here and nowhere else.

    Explicit rather than a fallback inside an exception handler. Set
    EMBEDDING_PROVIDER to force one, otherwise a credential selects the hosted
    encoder and its absence selects the local one.
    """
    configured = (os.environ.get("EMBEDDING_PROVIDER") or "").strip().lower()
    if configured:
        if configured not in PROVIDERS:
            raise EmbeddingError(
                f"EMBEDDING_PROVIDER is {configured!r}, expected one of {', '.join(PROVIDERS)}"
            )
        if configured == "vertex" and not _api_key():
            raise EmbeddingError(
                "EMBEDDING_PROVIDER is vertex but no key is set. Refusing to fall back to the "
                "local encoder, because that would silently leave retrieval worse than documented."
            )
        return configured
    return "vertex" if _api_key() else "local"


def _api_key() -> str | None:
    return settings.vertex_api_key


def _load_local():
    global _model, _projection
    if _model is None:
        with _lock:
            if _model is None:
                from model2vec import StaticModel

                model = StaticModel.from_pretrained(
                    os.environ.get("EMBEDDING_MODEL", LOCAL_MODEL)
                )
                if model.dim != LOCAL_DIMENSIONS:
                    raise EmbeddingError(
                        f"local encoder produces {model.dim} dimensions, expected {LOCAL_DIMENSIONS}"
                    )
                # RandomState, not default_rng. NumPy guarantees RandomState's
                # stream across versions and explicitly does not guarantee
                # Generator's, so default_rng could silently produce a different
                # matrix after an upgrade, and every chunk embedded before it
                # would stop matching every query embedded after.
                _projection = np.random.RandomState(_PROJECTION_SEED).normal(
                    scale=1 / np.sqrt(DIMENSIONS), size=(LOCAL_DIMENSIONS, DIMENSIONS)
                )
                _model = model
    return _model, _projection


def _embed_local(texts: list[str]) -> list[list[float]]:
    model, projection = _load_local()
    vectors = np.asarray(model.encode(texts)) @ projection
    return [[float(value) for value in vector] for vector in vectors]


def _embed_vertex(texts: list[str]) -> list[list[float]]:
    key = _api_key()
    if not key:
        raise EmbeddingError("no key set for the hosted encoder")

    url = VERTEX_URL.format(model=VERTEX_MODEL)
    vectors: list[list[float]] = []

    for start in range(0, len(texts), VERTEX_BATCH):
        batch = texts[start:start + VERTEX_BATCH]
        request = urllib.request.Request(
            url,
            data=json.dumps({
                "instances": [{"content": text} for text in batch],
                "parameters": {"outputDimensionality": DIMENSIONS},
            }).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                body = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            raise EmbeddingError(f"hosted encoder returned {exc.code}") from exc
        except Exception as exc:  # noqa: BLE001
            raise EmbeddingError(f"hosted encoder unreachable: {type(exc).__name__}") from exc

        try:
            batch_vectors = [
                prediction["embeddings"]["values"] for prediction in body["predictions"]
            ]
        except (KeyError, TypeError) as exc:
            raise EmbeddingError(f"hosted encoder returned an unexpected shape: {exc}") from exc

        if len(batch_vectors) != len(batch):
            raise EmbeddingError(
                f"asked the hosted encoder for {len(batch)} vectors and received {len(batch_vectors)}"
            )
        vectors.extend(batch_vectors)

    return vectors


_announced = False


def _announce(provider: str) -> None:
    """Say which encoder is in use, once per process.

    The deployment notes claim the choice is stated rather than made quietly,
    and that was not true until this existed.
    """
    global _announced
    if not _announced:
        _announced = True
        logging.getLogger(__name__).info(
            "retrieval encoder: %s at %d dimensions%s",
            provider, DIMENSIONS,
            "" if provider == "vertex" else " (local, projected up from 256)",
        )


def embed(texts: list[str]) -> list[list[float]]:
    """Encode a batch. Order in, order out."""
    if not texts:
        return []

    provider = active_provider()
    _announce(provider)
    vectors = _embed_vertex(texts) if provider == "vertex" else _embed_local(texts)

    if any(len(vector) != DIMENSIONS for vector in vectors):
        raise EmbeddingError(
            f"the {provider} encoder produced a vector of the wrong size, expected {DIMENSIONS}"
        )
    return vectors


def embed_one(text: str) -> list[float]:
    return embed([text])[0]


def to_pgvector(vector: list[float]) -> str:
    """pgvector's text input format. asyncpg has no native codec for it, and
    registering one buys nothing when every write goes through this function."""
    return "[" + ",".join(f"{value:.6f}" for value in vector) + "]"
