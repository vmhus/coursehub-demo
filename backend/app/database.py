from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")

REQUIRED_DB_ENV = [
    "DB_HOST",
    "DB_PORT",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD",
]


def _normalize_database_url(raw_url: str) -> str:
    if raw_url.startswith("postgres://"):
        return "postgresql+psycopg://" + raw_url.removeprefix("postgres://")
    if raw_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + raw_url.removeprefix("postgresql://")
    return raw_url


def build_database_config(
    env: Mapping[str, str] | None = None,
) -> tuple[str | URL, dict[str, object]]:
    """Build SQLAlchemy URL and TLS connect_args for local or cloud PostgreSQL."""
    source = os.environ if env is None else env

    raw_url = (source.get("DATABASE_URL") or "").strip()
    if raw_url:
        db_url: str | URL = _normalize_database_url(raw_url)
    else:
        missing = [name for name in REQUIRED_DB_ENV if not source.get(name)]
        if missing:
            missing_text = ", ".join(missing)
            raise RuntimeError(f"Thieu bien moi truong: {missing_text}")

        db_url = URL.create(
            drivername="postgresql+psycopg",
            username=source["DB_USER"],
            password=source["DB_PASSWORD"],
            host=source["DB_HOST"],
            port=int(source["DB_PORT"]),
            database=source["DB_NAME"],
        )

    connect_args: dict[str, object] = {}
    sslmode = (source.get("DB_SSLMODE") or "").strip()
    if sslmode:
        connect_args["sslmode"] = sslmode

    sslrootcert = (source.get("DB_SSLROOTCERT") or "").strip()
    if sslrootcert:
        connect_args["sslrootcert"] = sslrootcert

    return db_url, connect_args


database_url, connect_args = build_database_config()
engine = create_engine(
    database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
)
