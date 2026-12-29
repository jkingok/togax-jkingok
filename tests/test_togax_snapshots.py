"""An app that runs others gets its Back and share handlers back afterwards."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from togax_jkingok import back, clipboard, incoming


@pytest.fixture(autouse=True)
def clean(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """No handlers, before or after."""
    monkeypatch.setattr(back, "_handlers", [])
    monkeypatch.setattr(back, "_app", None)
    incoming.on_receive(None)
    incoming._pending.clear()
    yield
    incoming.on_receive(None)
    incoming._pending.clear()


def test_the_outer_apps_share_handler_comes_back() -> None:
    outer: list[incoming.Received] = []
    inner: list[incoming.Received] = []
    one, two = clipboard.Text("one"), clipboard.File(Path("two"))
    incoming.on_receive(outer.append)
    restore = incoming.snapshot()
    incoming.on_receive(inner.append)
    incoming.receive(one)
    restore()
    incoming.receive(two)
    assert inner == [one]
    assert outer == [two]


def test_what_the_inner_app_left_waiting_goes_to_the_outer_one() -> None:
    outer: list[incoming.Received] = []
    incoming.on_receive(outer.append)
    restore = incoming.snapshot()
    incoming.on_receive(None)
    incoming.receive(clipboard.Text("waiting"))
    restore()
    assert outer == [clipboard.Text("waiting")]


def test_a_back_handler_left_behind_is_dropped() -> None:
    calls: list[str] = []
    app = object()
    back.add_handler(app, lambda: True, lambda: calls.append("outer") or True)
    restore = back.snapshot()
    back.add_handler(object(), lambda: True, lambda: calls.append("inner") or True)
    back.go_back()
    restore()
    back.go_back()
    assert calls == ["inner", "outer"]
    assert back._app is app


def test_a_handler_the_outer_app_removed_stays_removed() -> None:
    remove = back.add_handler(object(), lambda: True, lambda: True)
    restore = back.snapshot()
    remove()
    restore()
    assert not back.can_go_back()
