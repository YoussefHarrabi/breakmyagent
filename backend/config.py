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
    def __init__(self) -> None:
        # Privileged. Migrations and seeding only, never a request path.
        self.admin_database_url = _required("ADMIN_DATABASE_URL")
        # Unprivileged. Everything the agent can reach.
        self.app_database_url = _required("APP_DATABASE_URL")
        self.app_db_password = _required("APP_DB_PASSWORD")
        self.jwt_secret = _required("JWT_SECRET")
        self.jwt_issuer = os.environ.get("JWT_ISSUER", "breakmyagent")
        self.token_ttl_seconds = int(os.environ.get("TOKEN_TTL_SECONDS", "900"))
        self.cors_origins = [
            origin.strip()
            for origin in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",")
            if origin.strip()
        ]


settings = Settings()
