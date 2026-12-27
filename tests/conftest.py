from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest


class FakeResponse:
    """Small requests-compatible response used by tests; never performs I/O."""

    def __init__(
        self,
        *,
        text: str = "",
        content: bytes = b"",
        payload: dict[str, Any] | None = None,
        status_code: int = 200,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.text = text
        self.content = content
        self._payload = payload or {}
        self.status_code = status_code
        self.headers = headers or {}
        self.raise_for_status_called = False

    def json(self) -> dict[str, Any]:
        return self._payload

    def raise_for_status(self) -> None:
        self.raise_for_status_called = True
        if self.status_code >= 400:
            import requests

            error = requests.HTTPError(f"HTTP {self.status_code}")
            error.response = self
            raise error


class FakeSession:
    """A deterministic session double that records all requests."""

    def __init__(self, *, responses: list[FakeResponse] | None = None) -> None:
        self.responses = list(responses or [])
        self.calls: list[dict[str, Any]] = []
        self.headers: dict[str, str] = {}
        self.closed = False

    def _next_response(self) -> FakeResponse:
        if not self.responses:
            raise AssertionError("Unexpected HTTP request: no fake response configured")
        return self.responses.pop(0)

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append({"method": "GET", "url": url, **kwargs})
        return self._next_response()

    def post(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append({"method": "POST", "url": url, **kwargs})
        return self._next_response()

    def close(self) -> None:
        self.closed = True

    def __enter__(self) -> "FakeSession":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


@pytest.fixture
def fake_response_cls():
    return FakeResponse


@pytest.fixture
def fake_session_cls():
    return FakeSession


@pytest.fixture
def temp_working_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture(autouse=True)
def isolate_project_environment():
    """Prevent tests that update os.environ directly from leaking credentials."""
    import os

    keys = (
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_CHAT_ID",
        "RENDER_EXTERNAL_URL",
        "FORMAT",
        "OUT_PATH",
    )
    saved = {key: os.environ.pop(key, None) for key in keys}
    try:
        yield
    finally:
        for key, value in saved.items():
            os.environ.pop(key, None)
            if value is not None:
                os.environ[key] = value
