import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

# The role the API connects as. Created NOBYPASSRLS by db/migrate.py.
APP_ROLE = "bma_app"


def _required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"{name} is not set. Copy backend/.env.example to backend/.env and fill it in.")
    return value


class Settings:
    """Read on access rather than at import.

    Lazy on purpose. The migration runner must never touch the unprivileged
    connection string, and eager construction would have made every setting a
    precondition of every entry point, so running migrations would have demanded
    a value it has no business reading.
    """

    @property
    def admin_database_url(self) -> str:
        """Privileged. Migrations and seeding only, never a request path."""
        return _required("ADMIN_DATABASE_URL")

    @property
    def app_database_url(self) -> str:
        """Unprivileged. Everything the agent can reach."""
        return _required("APP_DATABASE_URL")

    @property
    def app_db_password(self) -> str:
        return _required("APP_DB_PASSWORD")

    @property
    def jwt_secret(self) -> str:
        return _required("JWT_SECRET")

    @property
    def jwt_issuer(self) -> str:
        return os.environ.get("JWT_ISSUER", "breakmyagent")

    @property
    def token_ttl_seconds(self) -> int:
        return int(os.environ.get("TOKEN_TTL_SECONDS", "3600"))

    @property
    def vertex_api_key(self) -> str | None:
        """Optional. Its absence selects the local encoder, which is a decision
        made explicitly in the embeddings module rather than by failing over."""
        return os.environ.get("VERTEX_API_KEY") or os.environ.get("GOOGLE_API_KEY")

    @property
    def azure_openai_endpoint(self) -> str | None:
        return (os.environ.get("AZURE_OPENAI_ENDPOINT") or "").strip().rstrip("/") or None

    @property
    def azure_openai_api_key(self) -> str | None:
        """Optional, and only useful together with the endpoint above."""
        return os.environ.get("AZURE_OPENAI_API_KEY") or None

    @property
    def cors_origins(self) -> list[str]:
        """Allowed browser origins, comma separated.

        Both spellings of the development server are allowed by default, because
        a browser treats http://localhost:3000 and http://127.0.0.1:3000 as
        different origins and Vite prints both. Allowing only one produces a
        page full of CORS failures against a backend that is working perfectly,
        which costs more time to diagnose than it has any right to.

        Deployment sets this explicitly and the default never applies there.
        """
        raw = os.environ.get("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
        return [origin.strip() for origin in raw.split(",") if origin.strip()]


settings = Settings()
