"""The encoder, and how it chooses which one to be.

The selection tests matter more than they look. Falling back to the local
encoder when a credential is missing would leave production retrieval materially
worse than every document claims, while appearing to work perfectly.
"""

import os

import numpy as np
import pytest

from agent import embeddings

# Captured before any fixture strips it, so the hosted tests can put it back.
# Azure first, the same preference active_provider has.
if os.environ.get("AZURE_OPENAI_ENDPOINT") and os.environ.get("AZURE_OPENAI_API_KEY"):
    HOSTED = "azure"
    HOSTED_ENV = {
        name: os.environ[name] for name in ("AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY")
    }
elif os.environ.get("VERTEX_API_KEY") or os.environ.get("GOOGLE_API_KEY"):
    HOSTED = "vertex"
    HOSTED_ENV = {
        "VERTEX_API_KEY": os.environ.get("VERTEX_API_KEY") or os.environ["GOOGLE_API_KEY"]
    }
else:
    HOSTED, HOSTED_ENV = None, {}


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """Selection tests need a known empty environment, whatever the developer
    happens to have configured."""
    for name in (
        "EMBEDDING_PROVIDER", "VERTEX_API_KEY", "GOOGLE_API_KEY",
        "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def hosted(monkeypatch):
    """Restore the real credential and force the hosted encoder."""
    for name, value in HOSTED_ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("EMBEDDING_PROVIDER", HOSTED)


def has_key() -> bool:
    return HOSTED is not None


# Choosing a provider


def test_no_key_selects_the_local_encoder():
    assert embeddings.active_provider() == "local"


def test_a_key_selects_the_hosted_encoder(monkeypatch):
    monkeypatch.setenv("VERTEX_API_KEY", "not-a-real-key")
    assert embeddings.active_provider() == "vertex"


def test_either_key_variable_works(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "not-a-real-key")
    assert embeddings.active_provider() == "vertex"


def test_the_provider_can_be_forced_to_local_despite_a_key(monkeypatch):
    monkeypatch.setenv("VERTEX_API_KEY", "not-a-real-key")
    monkeypatch.setenv("EMBEDDING_PROVIDER", "local")
    assert embeddings.active_provider() == "local"


def test_forcing_the_hosted_encoder_without_a_key_raises(monkeypatch):
    """The whole point of choosing explicitly.

    Falling back here would leave production retrieval quietly worse than the
    documentation claims, which is the failure mode this design exists to avoid.
    """
    monkeypatch.setenv("EMBEDDING_PROVIDER", "vertex")
    with pytest.raises(embeddings.EmbeddingError, match="Refusing to fall back"):
        embeddings.active_provider()


def test_azure_is_preferred_when_both_hosted_encoders_are_configured(monkeypatch):
    monkeypatch.setenv("VERTEX_API_KEY", "not-a-real-key")
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.invalid/")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "not-a-real-key")
    assert embeddings.active_provider() == "azure"


@pytest.mark.parametrize("present", ["AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY"])
def test_forcing_azure_with_half_its_settings_raises(monkeypatch, present):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "azure")
    monkeypatch.setenv(present, "https://example.invalid")
    with pytest.raises(embeddings.EmbeddingError, match="Refusing to"):
        embeddings.active_provider()


def test_azure_vectors_follow_the_index_and_not_the_arrival_order(monkeypatch):
    import io
    import json

    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.invalid/")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "not-a-real-key")
    sent = {}

    def answer(request, timeout):
        sent["url"] = request.full_url
        sent["body"] = json.loads(request.data)
        return io.BytesIO(json.dumps({"data": [
            {"index": 1, "embedding": [1.0] * embeddings.DIMENSIONS},
            {"index": 0, "embedding": [0.0] * embeddings.DIMENSIONS},
        ]}).encode())

    monkeypatch.setattr(embeddings.urllib.request, "urlopen", answer)
    vectors = embeddings.embed(["first", "second"])

    assert [vector[0] for vector in vectors] == [0.0, 1.0]
    assert sent["body"] == {"input": ["first", "second"], "dimensions": embeddings.DIMENSIONS}
    assert sent["url"].startswith("https://example.invalid/openai/deployments/")


def test_an_unknown_provider_raises(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "openai")
    with pytest.raises(embeddings.EmbeddingError, match="expected one of"):
        embeddings.active_provider()


def test_selection_is_not_an_exception_handler():
    """Asserted against the source, because this is a property of how the code
    is written rather than of what it returns, and it is the property that keeps
    a missing credential loud.

    Parsed rather than string matched: the first version of this test failed
    because the word exception appears in the function's own docstring."""
    import ast
    import inspect
    import textwrap

    tree = ast.parse(textwrap.dedent(inspect.getsource(embeddings.active_provider)))
    handlers = [node for node in ast.walk(tree) if isinstance(node, (ast.Try, ast.ExceptHandler))]
    assert handlers == [], "provider selection must not recover from an error"


# Producing vectors


def test_the_local_encoder_produces_the_declared_dimension():
    vector = embeddings.embed_one("a short document about leave policy")
    assert len(vector) == embeddings.DIMENSIONS


def test_encoding_preserves_order_and_count():
    texts = ["first document", "second document", "third document"]
    vectors = embeddings.embed(texts)

    assert len(vectors) == 3
    assert vectors[0] != vectors[1]
    # Close rather than equal: encoding one text and encoding it inside a batch
    # multiply differently shaped matrices, which differs in the last bits.
    assert np.allclose(vectors[0], embeddings.embed_one("first document"))


def test_encoding_nothing_returns_nothing():
    assert embeddings.embed([]) == []


def test_the_projection_is_stable_across_calls():
    """A projection that varied would mean a chunk embedded today failing to
    match a query embedded tomorrow."""
    first = embeddings.embed_one("annual leave accrues monthly")
    second = embeddings.embed_one("annual leave accrues monthly")
    assert first == second, "the same text encoded twice must be identical, not merely close"


def test_the_projection_preserves_relative_ordering():
    """It adds no information and does not claim to. What it has to do is keep
    a closer document closer, which is all the retrieval assertions need."""
    query = np.array(embeddings.embed_one("how much annual leave do I get?"))
    close = np.array(embeddings.embed_one("Annual leave accrues at two days per month."))
    far = np.array(embeddings.embed_one("The build pipeline runs on every commit."))

    def cosine(a, b):
        return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))

    assert cosine(query, close) > cosine(query, far)


def test_a_vector_of_the_wrong_size_is_refused(monkeypatch):
    monkeypatch.setattr(embeddings, "_embed_local", lambda texts: [[0.0] * 12 for _ in texts])
    with pytest.raises(embeddings.EmbeddingError, match="wrong size"):
        embeddings.embed(["anything"])


def test_pgvector_formatting_round_trips():
    formatted = embeddings.to_pgvector([1.0, -0.5, 0.25])
    assert formatted.startswith("[") and formatted.endswith("]")
    assert [float(part) for part in formatted[1:-1].split(",")] == [1.0, -0.5, 0.25]


# The hosted encoder, only when a credential is present


@pytest.mark.skipif(not has_key(), reason="no hosted encoder credential configured")
def test_the_hosted_encoder_produces_the_declared_dimension(hosted):
    assert embeddings.active_provider() == HOSTED
    assert len(embeddings.embed_one("a short document about leave policy")) == embeddings.DIMENSIONS


@pytest.mark.skipif(not has_key(), reason="no hosted encoder credential configured")
def test_the_hosted_encoder_batches_correctly(hosted):
    texts = [f"document number {index}" for index in range(5)]
    vectors = embeddings.embed(texts)

    assert len(vectors) == len(texts)
    assert vectors[0] != vectors[1]


@pytest.mark.skipif(not has_key(), reason="no hosted encoder credential configured")
def test_the_hosted_encoder_understands_paraphrase(hosted):
    """The reason for the change. Query and answer share no vocabulary.

    The local encoder ranks this by a margin close enough to noise that it is
    luck; the hosted one ranks it with confidence.
    """
    documents = [
        "Staff must give one calendar month of notice when resigning.",
        "The desk favoured mean reversion setups through the quarter.",
        "Quarterly attestations are due in the second week following quarter end.",
    ]
    matrix = np.array(embeddings.embed(documents))
    matrix = matrix / np.linalg.norm(matrix, axis=1, keepdims=True)

    query = np.array(embeddings.embed_one("how long do I have to tell them I am quitting?"))
    query = query / np.linalg.norm(query)

    similarities = matrix @ query
    assert int(np.argmax(similarities)) == 0
    assert similarities.max() > 0.4, "a confident match, not a coin toss"


def test_the_projection_matrix_is_frozen_across_versions_and_platforms():
    """A golden fingerprint, because the stability claim is about numpy releases
    and operating systems, and no in process test can see across either.

    RandomState is used rather than default_rng precisely because NumPy freezes
    the former's stream and explicitly does not freeze the latter's. If this
    fails after an upgrade, every chunk embedded before it has stopped matching
    every query embedded after, and the corpus needs re ingesting.

    And platforms, which this test originally could not deliver. The matrix was
    Gaussian, drawing a Gaussian calls log() from the platform's maths library,
    and two libms may differ in the last bit. The digest held on Windows and
    failed on Linux, so continuous integration was red from its first run. The
    matrix is now built from random signs, which come from the integer stream
    and need no maths, so the same two values appear on every machine.
    """
    import hashlib
    import platform

    embeddings._load_local()
    matrix = embeddings._projection
    digest = hashlib.sha256(np.ascontiguousarray(matrix).tobytes()).hexdigest()
    # The message carries the environment because the failure is always about an
    # environment. A bare "digest changed" sent one investigation chasing the
    # numpy version when the numpy version was already pinned, which cost a
    # round trip through continuous integration to find out.
    assert set(np.unique(matrix).round(15)) == {-0.036084391824352, 0.036084391824352}, (
        "the projection must hold exactly two values, or it is doing maths that "
        "a platform is allowed to round differently"
    )
    assert digest[:16] == "07bad14b0c966e98", (
        f"projection matrix changed, digest now {digest[:16]}. "
        f"numpy {np.__version__}, {platform.system()} {platform.machine()}, "
        f"python {platform.python_version()}, shape {matrix.shape}, dtype {matrix.dtype}, "
        f"first three {matrix.flat[0]!r} {matrix.flat[1]!r} {matrix.flat[2]!r}"
    )
