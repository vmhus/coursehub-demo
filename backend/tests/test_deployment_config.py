"""Unit tests for cloud database configuration and CORS origin parsing."""

import pytest

from backend.app.database import build_database_config
from backend.app.main import build_cors_origins


def test_build_database_config_normalizes_postgres_url():
    url, connect_args = build_database_config(
        {
            "DATABASE_URL": "postgres://user:pass@aws-0.pooler.supabase.com:5432/postgres",
            "DB_SSLMODE": "require",
        }
    )
    assert url == "postgresql+psycopg://user:pass@aws-0.pooler.supabase.com:5432/postgres"
    assert connect_args == {"sslmode": "require"}


def test_build_database_config_normalizes_postgresql_url_with_root_cert():
    url, connect_args = build_database_config(
        {
            "DATABASE_URL": "postgresql://user:pass@db.example.invalid:5432/postgres",
            "DB_SSLMODE": "verify-full",
            "DB_SSLROOTCERT": "database/prod-ca-2021.crt",
        }
    )
    assert url == "postgresql+psycopg://user:pass@db.example.invalid:5432/postgres"
    assert connect_args == {
        "sslmode": "verify-full",
        "sslrootcert": "database/prod-ca-2021.crt",
    }


def test_build_database_config_falls_back_to_individual_vars():
    url, connect_args = build_database_config(
        {
            "DB_HOST": "127.0.0.1",
            "DB_PORT": "5432",
            "DB_NAME": "coursehub",
            "DB_USER": "demo",
            "DB_PASSWORD": "secret",
        }
    )
    assert url.drivername == "postgresql+psycopg"
    assert url.host == "127.0.0.1"
    assert url.port == 5432
    assert url.database == "coursehub"
    assert connect_args == {}


def test_build_database_config_raises_when_vars_missing():
    with pytest.raises(RuntimeError, match="Thieu bien moi truong"):
        build_database_config({"DB_HOST": "127.0.0.1"})


def test_build_cors_origins_parses_comma_separated_and_rejects_wildcard():
    origins = build_cors_origins(
        " https://vmhus.github.io/ , *, https://demo.example.invalid , https://vmhus.github.io "
    )
    assert "http://localhost:5173" in origins
    assert "http://127.0.0.1:5173" in origins
    assert "https://vmhus.github.io" in origins
    assert "https://demo.example.invalid" in origins
    assert "*" not in origins
    assert origins.count("https://vmhus.github.io") == 1
