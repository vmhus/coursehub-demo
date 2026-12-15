"""Unit tests for the optional demo_read_only_guard middleware."""

import asyncio
import json
from types import SimpleNamespace

from fastapi.responses import JSONResponse

from backend.app.demo_guard import demo_read_only_guard


def _make_request(method: str) -> SimpleNamespace:
    return SimpleNamespace(method=method)


def test_allows_write_when_demo_read_only_disabled(monkeypatch):
    monkeypatch.delenv("DEMO_READ_ONLY", raising=False)
    called = False

    async def call_next(request):
        nonlocal called
        called = True
        return JSONResponse(status_code=201, content={"ok": True})

    response = asyncio.run(demo_read_only_guard(_make_request("POST"), call_next))
    assert called is True
    assert response.status_code == 201

    monkeypatch.setenv("DEMO_READ_ONLY", "0")
    called = False
    response = asyncio.run(demo_read_only_guard(_make_request("POST"), call_next))
    assert called is True
    assert response.status_code == 201


def test_allows_safe_methods_when_demo_read_only_enabled(monkeypatch):
    monkeypatch.setenv("DEMO_READ_ONLY", "1")

    for method in ("GET", "HEAD", "OPTIONS"):
        called = False

        async def call_next(request):
            nonlocal called
            called = True
            return JSONResponse(status_code=200, content={"method": request.method})

        response = asyncio.run(demo_read_only_guard(_make_request(method), call_next))
        assert called is True
        assert response.status_code == 200


def test_blocks_write_methods_when_demo_read_only_enabled(monkeypatch):
    monkeypatch.setenv("DEMO_READ_ONLY", "1")

    for method in ("POST", "DELETE"):
        called = False

        async def call_next(request):
            nonlocal called
            called = True
            return JSONResponse(status_code=200, content={})

        response = asyncio.run(demo_read_only_guard(_make_request(method), call_next))
        assert called is False
        assert response.status_code == 403
        assert json.loads(response.body.decode("utf-8")) == {
            "detail": "Public demo: read-only mode"
        }
