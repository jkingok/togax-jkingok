"""togax_jkingok.incoming and the Inbox iOS copies items into.

Sharing something again must give the name it was sent with, not the number
iOS adds while an earlier copy is still in the Inbox.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tests.test_togax_scene_window import FakeScene, hooked, ios  # noqa: F401
from tests.test_togax_scene_window_urls import (  # noqa: F401 (fixture)
    FakeSet,
    FakeURL,
    received,
)
from togax_jkingok import incoming


@pytest.fixture
def inbox(tmp_path: Path) -> Path:
    """The Inbox in the app's Documents."""
    folder = tmp_path / "Documents" / "Inbox"
    folder.mkdir(parents=True)
    return folder


def add(folder: Path, name: str, text: str = "") -> Path:
    path = folder / name
    path.write_text(text or name)
    return path


def send(tmp_path: Path, path: Path, *together: Path) -> Path:
    """Receive `path`; return where it was copied."""
    item = incoming.item_for_url(
        path.as_uri(), tmp_path / "received", tmp_path / "Documents", together
    )
    assert isinstance(item, incoming.File | incoming.Folder)
    return item.path


def test_a_copy_in_the_inbox_is_deleted_once_read(tmp_path: Path, inbox: Path) -> None:
    source = add(inbox, "tool.zip", "one")
    assert send(tmp_path, source).read_text() == "one"
    assert list(inbox.iterdir()) == []


def test_a_folder_in_the_inbox_is_deleted_once_read(
    tmp_path: Path, inbox: Path
) -> None:
    folder = inbox / "project"
    folder.mkdir()
    add(folder, "main.py")
    assert (send(tmp_path, folder) / "main.py").is_file()
    assert list(inbox.iterdir()) == []


@pytest.mark.parametrize(
    ("left", "numbered"),
    [
        ("tool.zip", "tool-2.zip"),
        ("tool.zip", "tool-13.zip"),
        ("tool.py", "tool-2.py"),
        ("tool-2.zip", "tool-2-2.zip"),
        ("tool.tar.gz", "tool.tar-2.gz"),
        ("project", "project-2"),
    ],
)
def test_beside_a_leftover_the_number_is_dropped(
    tmp_path: Path, inbox: Path, left: str, numbered: str
) -> None:
    """Versions before this left their copies behind; those are kept."""
    leftover = add(inbox, left)
    copy = send(tmp_path, add(inbox, numbered))
    assert copy.name == left
    assert copy.read_text() == numbered
    assert list(inbox.iterdir()) == [leftover]


def test_a_number_of_its_own_is_kept(tmp_path: Path, inbox: Path) -> None:
    assert send(tmp_path, add(inbox, "report-2.zip")).name == "report-2.zip"


def test_a_number_is_kept_when_both_were_sent_together(
    tmp_path: Path, inbox: Path
) -> None:
    one, two = add(inbox, "tool.zip"), add(inbox, "tool-2.zip")
    assert send(tmp_path, two, one, two).name == "tool-2.zip"


def test_another_apps_inbox_is_left_alone(tmp_path: Path, inbox: Path) -> None:
    theirs = tmp_path / "Other" / "Documents" / "Inbox"
    theirs.mkdir(parents=True)
    add(theirs, "tool.zip")
    source = add(theirs, "tool-2.zip")
    assert send(tmp_path, source).name == "tool-2.zip"
    assert source.exists()


def test_a_copy_that_cant_be_deleted_still_arrives(
    tmp_path: Path, inbox: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = add(inbox, "tool.zip")

    def refuse(self: Path) -> None:
        raise PermissionError(self)

    monkeypatch.setattr(Path, "unlink", refuse)
    assert send(tmp_path, source).name == "tool.zip"


def test_the_window_empties_the_inbox(
    hooked: Any,  # noqa: F811
    received: list[incoming.Received],  # noqa: F811
    inbox: Path,
) -> None:
    source = add(inbox, "tool.zip")
    impl = hooked.NotedMainWindow()
    urls = FakeSet(FakeURL(source.as_uri()), in_place=False)
    impl.uikit_scene_openURLContexts(FakeScene(), urls)
    assert len(received) == 1
    assert not source.exists()


def test_a_file_opened_in_place_is_never_deleted(
    hooked: Any,  # noqa: F811
    received: list[incoming.Received],  # noqa: F811
    inbox: Path,
) -> None:
    """Even one in the Inbox, shared again from the Files app."""
    source = add(inbox, "tool.zip")
    impl = hooked.NotedMainWindow()
    impl.uikit_scene_openURLContexts(FakeScene(), FakeSet(FakeURL(source.as_uri())))
    assert len(received) == 1
    assert source.exists()
