"""Embeddings.

One function, one provider choice, made explicitly.

Production uses Azure text-embedding-3-small at 768 dimensions, see
docs/adr/0013. Vertex text-embedding-005 is still supported, and it is the
hosted encoder the measurements below were taken with.

Measured against the local encoder on the seeded corpus, over ten questions each
phrased to avoid the words its answering document uses, which is the only thing
an embedding buys over a substring match:

    hosted   8 of 10 correct at rank one, mean margin +0.037
    local    5 of 10 correct at rank one, mean margin +0.005

The margin decides it rather than the hit rate. The local encoder separates the
right document from the wrong one by five thousandths, which is inside the
noise, so when it ranks correctly it is luck rather than understanding. Its
failures show it: asked what time somebody needs to be at their desk it returns
a job application rather than the handbook.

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

import functools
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

# A region, not the global host, and this is worth thirty times the speed.
#
# The global endpoint aiplatform.googleapis.com answers its first byte in 80
# milliseconds and then holds the connection for eleven seconds, whatever the
# payload: one text and 25KB takes 11.06s, five texts and 126KB takes 11.27s.
# It is a fixed floor per request, so batching cannot help a query, which is
# always one text. Measured against the regional hosts from here:
#
#     global          11.14s
#     us-central1      0.99s
#     europe-north1    0.52s
#     europe-west1     0.34s
#
# The vectors are identical, not merely equivalent: the same text through the
# global and the europe-west1 host returns the same 768 floats, cosine 1.0, no
# difference at any position. Same model, same numbers, one thirtieth of the
# wall clock. Nothing about retrieval quality changes.
#
# Overridable, because the right region depends on where this is deployed and
# the answer for a laptop in Tunis is not the answer for Cloud Run in Finland.
VERTEX_REGION = os.environ.get("VERTEX_REGION", "europe-west1").strip() or "europe-west1"
VERTEX_URL = (
    "https://{region}-aiplatform.googleapis.com"
    "/v1/publishers/google/models/{model}:predict"
)
VERTEX_BATCH = 100
REQUEST_TIMEOUT_SECONDS = 60

# The deployment name rather than the model name, which on Azure are separate
# things. The model is asked for 768 dimensions so the column does not change.
AZURE_DEPLOYMENT = (
    os.environ.get("AZURE_EMBEDDING_DEPLOYMENT", "").strip() or "text-embedding-3-small"
)
AZURE_URL = "{endpoint}/openai/deployments/{deployment}/embeddings?api-version=2024-10-21"
AZURE_BATCH = 100

PROVIDERS = ("azure", "vertex", "local")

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
    EMBEDDING_PROVIDER to force one, otherwise a credential selects a hosted
    encoder, Azure before Vertex, and the absence of both selects the local one.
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
        if configured == "azure" and not _azure_configured():
            raise EmbeddingError(
                "EMBEDDING_PROVIDER is azure but the endpoint or the key is not set. Refusing to "
                "fall back to another encoder, because that would silently change what retrieval "
                "returns."
            )
        return configured
    if _azure_configured():
        return "azure"
    return "vertex" if _api_key() else "local"


def _azure_configured() -> bool:
    return bool(settings.azure_openai_endpoint and settings.azure_openai_api_key)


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
                #
                # Signs, not Gaussians, and that part is not a style choice.
                # Drawing a Gaussian calls log() from the platform's maths
                # library, and glibc and the Microsoft C runtime are permitted
                # to disagree in the last bit. Across 196,608 draws they do. The
                # matrix was therefore reproducible only on the machine that
                # first computed it, and the frozen digest test failed on every
                # continuous integration run from the first one onward while the
                # badge on the README read failing.
                #
                # Random signs need no maths at all. They come from the integer
                # stream, which NumPy does freeze, and one over the square root
                # of the width is correctly rounded by IEEE 754 on every
                # platform. A sign projection preserves distances as well as a
                # Gaussian one here: both rest on the same Johnson Lindenstrauss
                # result, and the sign variant is the standard construction.
                signs = np.random.RandomState(_PROJECTION_SEED).randint(
                    0, 2, size=(LOCAL_DIMENSIONS, DIMENSIONS), dtype=np.int8
                )
                _projection = (signs * 2 - 1) * (1 / np.sqrt(DIMENSIONS))
                _model = model
    return _model, _projection


def _embed_local(texts: list[str]) -> list[list[float]]:
    model, projection = _load_local()
    vectors = np.asarray(model.encode(texts)) @ projection
    return [[float(value) for value in vector] for vector in vectors]


def _embed_azure(texts: list[str]) -> list[list[float]]:
    if not _azure_configured():
        raise EmbeddingError("no endpoint and key set for the azure encoder")

    url = AZURE_URL.format(endpoint=settings.azure_openai_endpoint, deployment=AZURE_DEPLOYMENT)
    vectors: list[list[float]] = []

    for start in range(0, len(texts), AZURE_BATCH):
        batch = texts[start:start + AZURE_BATCH]
        request = urllib.request.Request(
            url,
            data=json.dumps({"input": batch, "dimensions": DIMENSIONS}).encode(),
            headers={
                "Content-Type": "application/json",
                "api-key": settings.azure_openai_api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                body = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            raise EmbeddingError(f"azure encoder returned {exc.code}") from exc
        except Exception as exc:  # noqa: BLE001
            raise EmbeddingError(f"azure encoder unreachable: {type(exc).__name__}") from exc

        try:
            # Sorted by the index each item carries, so a chunk can never be
            # stored against another chunk's vector.
            items = sorted(body["data"], key=lambda item: item["index"])
            batch_vectors = [item["embedding"] for item in items]
        except (KeyError, TypeError) as exc:
            raise EmbeddingError(f"azure encoder returned an unexpected shape: {exc}") from exc

        if len(batch_vectors) != len(batch):
            raise EmbeddingError(
                f"asked the azure encoder for {len(batch)} vectors and received {len(batch_vectors)}"
            )
        vectors.extend(batch_vectors)

    return vectors


def _embed_vertex(texts: list[str]) -> list[list[float]]:
    key = _api_key()
    if not key:
        raise EmbeddingError("no key set for the hosted encoder")

    url = VERTEX_URL.format(region=VERTEX_REGION, model=VERTEX_MODEL)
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
            "" if provider != "local" else " (local, projected up from 256)",
        )


def embed(texts: list[str]) -> list[list[float]]:
    """Encode a batch. Order in, order out."""
    if not texts:
        return []

    provider = active_provider()
    _announce(provider)
    if provider == "azure":
        vectors = _embed_azure(texts)
    elif provider == "vertex":
        vectors = _embed_vertex(texts)
    else:
        vectors = _embed_local(texts)

    if any(len(vector) != DIMENSIONS for vector in vectors):
        raise EmbeddingError(
            f"the {provider} encoder produced a vector of the wrong size, expected {DIMENSIONS}"
        )
    return vectors


@functools.lru_cache(maxsize=512)
def _embed_one_cached(provider: str, text: str) -> tuple[float, ...]:
    return tuple(embed([text])[0])


def embed_one(text: str) -> list[float]:
    """Encode one string, remembering the answer.

    Every retrieval embeds the question, and one request to the hosted encoder
    costs eleven seconds from here whatever it contains. Measured rather than
    assumed: one text and twenty five kilobytes takes 11.06 seconds, five texts
    and a hundred and twenty six kilobytes takes 11.27, and the first byte of
    the body arrives after eighty milliseconds. It is a fixed latency floor on
    the endpoint, not bandwidth, so batching cannot help a single question and
    only caching can.

    That matters because the same handful of questions get asked over and over:
    the five on the landing page, and every repeat of anything a visitor found
    interesting. Those become instant. A genuinely new question still pays the
    eleven seconds, which is the honest cost of the better encoder.

    Keyed on the provider as well as the text, because the test suite switches
    encoders in process and a vector from the wrong one would be silently wrong
    rather than loudly wrong.
    """
    return list(_embed_one_cached(active_provider(), text))


def to_pgvector(vector: list[float]) -> str:
    """pgvector's text input format. asyncpg has no native codec for it, and
    registering one buys nothing when every write goes through this function."""
    return "[" + ",".join(f"{value:.6f}" for value in vector) + "]"
