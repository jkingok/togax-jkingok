"""A link copied on iOS, with UIPasteboard faked."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from togax_jkingok import _ios_clipboard, clipboard

LINK = "https://example.com/tool.py"


def read(monkeypatch: pytest.MonkeyPatch, url: Any, text: str | None) -> Any:
    """What clipboard.read gives for a pasteboard holding `url` and `text`."""
    provider = SimpleNamespace(registeredTypeIdentifiers=["public.url"])
    board = SimpleNamespace(
        hasURLs=url is not None,
        URL=url,
        hasStrings=text is not None,
        string=text,
        itemProviders=[provider],
    )
    fake = SimpleNamespace(generalPasteboard=board)
    monkeypatch.setattr(_ios_clipboard, "UIPasteboard", fake)
    loop = asyncio.new_event_loop()  # asyncio.run() would leave none current
    try:
        return loop.run_until_complete(_ios_clipboard.read(Path(".")))
    finally:
        loop.close()


def web_url() -> Any:
    return SimpleNamespace(isFileURL=False, absoluteString=LINK)


def test_a_link_with_no_text_is_read_as_text(monkeypatch: pytest.MonkeyPatch) -> None:
    assert read(monkeypatch, web_url(), None) == clipboard.Text(LINK)


def test_text_copied_with_a_link_is_preferred(monkeypatch: pytest.MonkeyPatch) -> None:
    assert read(monkeypatch, web_url(), "words") == clipboard.Text("words")


def test_a_file_url_is_still_a_file(monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[bool] = []
    url = SimpleNamespace(
        isFileURL=True,
        path="/tmp/tool.py",
        startAccessingSecurityScopedResource=lambda: opened.append(True),
    )
    assert read(monkeypatch, url, None) == clipboard.File(Path("/tmp/tool.py"))
    assert opened == [True]
