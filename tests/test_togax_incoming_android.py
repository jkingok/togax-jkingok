"""What Android's share sheet sends the app, with Android's classes faked."""

from __future__ import annotations

import asyncio
import sys
import types
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from tests.support_impls import Factory, factory_fixture  # noqa: F401
from togax_jkingok import _android_incoming, back, clipboard, incoming


@pytest.fixture(autouse=True)
def clean() -> Iterator[None]:
    """Each test starts with no handler, nothing waiting, and not prepared."""

    def reset() -> None:
        incoming.on_receive(None)
        incoming._pending.clear()
        _android_incoming.wanted = False

    reset()
    yield
    reset()


class Uri:
    """An android.net.Uri, naming a real file here."""

    def __init__(self, path: Path, scheme: str = "content") -> None:
        self.path = path
        self.scheme = scheme

    def getScheme(self) -> str:
        return self.scheme

    def getLastPathSegment(self) -> str:
        return self.path.name


class ArrayList(list[Any]):
    def size(self) -> int:
        return len(self)

    def get(self, index: int) -> Any:
        return self[index]


class Intent:
    """An android.content.Intent."""

    def __init__(
        self, action: str, data: Uri | None = None, flags: int = 0, **extras: Any
    ) -> None:
        self.action, self.data, self.flags = action, data, flags
        self.extras = {f"android.intent.extra.{k}": v for k, v in extras.items()}

    def getAction(self) -> str:
        return self.action

    def getData(self) -> Uri | None:
        return self.data

    def getFlags(self) -> int:
        return self.flags

    def extra(self, name: str) -> Any:
        return self.extras.get(name)

    getParcelableExtra = getParcelableArrayListExtra = getCharSequenceExtra = extra


class Cursor:
    def __init__(self, name: str | None) -> None:
        self.name = name

    def getColumnIndex(self, column: str) -> int:
        return -1 if self.name is None else 0

    def moveToFirst(self) -> bool:
        return True

    def getString(self, column: int) -> str | None:
        return self.name

    def close(self) -> None:
        pass


class Descriptor:
    """A ParcelFileDescriptor for a real file."""

    def __init__(self, path: Path, error: Exception | None) -> None:
        self.file = path.open("rb")
        self.error = error

    def getFd(self) -> int:
        return self.file.fileno()

    def checkError(self) -> None:
        if self.error is not None:
            raise self.error

    def close(self) -> None:
        self.file.close()


class Resolver:
    """A ContentResolver; `names` gives display names that aren't the file's."""

    def __init__(self) -> None:
        self.names: dict[Path, str | None] = {}
        self.error: Exception | None = None

    def query(self, uri: Uri, *args: Any) -> Cursor:
        return Cursor(self.names.get(uri.path, uri.path.name))

    def openFileDescriptor(self, uri: Uri, mode: str) -> Descriptor:
        return Descriptor(uri.path, self.error)


class Registry:
    """An activity's SavedStateRegistry."""

    def __init__(self, restored: dict[str, Any]) -> None:
        self.restored = restored
        self.providers: dict[str, Any] = {}

    def consumeRestoredStateForKey(self, key: str) -> Any:
        return self.restored.pop(key, None)

    def registerSavedStateProvider(self, key: str, provider: Any) -> None:
        self.providers[key] = provider


class Activity:
    """The app's MainActivity."""

    def __init__(self, intent: Intent, restored: dict[str, Any] | None = None) -> None:
        self.intent = intent
        self.registry = Registry(restored or {})
        self.resolver = Resolver()
        self.listeners: list[Any] = []

    def getIntent(self) -> Intent:
        return self.intent

    def getSavedStateRegistry(self) -> Registry:
        return self.registry

    def getContentResolver(self) -> Resolver:
        return self.resolver

    def addOnNewIntentListener(self, listener: Any) -> None:
        self.listeners.append(listener)

    def new_intent(self, intent: Intent) -> None:
        """The app is shared to while it's open."""
        for listener in self.listeners:
            listener.accept(intent)

    def recreated(self) -> Activity:
        """The Activity Android replaces this one with, given the same intent."""
        saved = {k: p.saveState() for k, p in self.registry.providers.items()}
        return Activity(self.intent, saved)


@pytest.fixture(autouse=True)
def android(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pretend to be Android, with the Java classes that are used."""

    classes: dict[str, type] = {
        "android.os.Bundle": dict,
        "androidx.core.util.Consumer": type("Consumer", (), {}),
        "androidx.savedstate.SavedStateRegistry$SavedStateProvider": type(
            "SavedStateProvider", (), {}
        ),
    }
    java = types.ModuleType("java")
    java.jclass = classes.__getitem__  # type: ignore[attr-defined]
    java.dynamic_proxy = lambda interface: interface  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "java", java)
    monkeypatch.setattr(incoming.sys, "platform", "android")


@pytest.fixture
def share(tmp_path: Path) -> Callable[..., list[incoming.Received]]:
    """Open the app with an activity, share more to it, and return what arrived."""

    def run(activity: Activity, *later: Intent) -> list[incoming.Received]:
        _android_incoming.wanted = True
        got: list[incoming.Received] = []

        async def main() -> None:
            impl = types.SimpleNamespace(
                native=activity,
                loop=asyncio.get_running_loop(),
                interface=types.SimpleNamespace(
                    paths=types.SimpleNamespace(cache=tmp_path / "cache")
                ),
            )
            incoming.on_receive(got.append)
            _android_incoming.attach(impl)
            for intent in later:
                activity.new_intent(intent)
            while _android_incoming._tasks:
                await asyncio.gather(*_android_incoming._tasks)
                await asyncio.sleep(0)

        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(main())
        finally:
            loop.close()
        return got

    return run


LAUNCH = Intent("android.intent.action.MAIN")
SEND = _android_incoming.SEND


def script(folder: Path, name: str = "tool.py", text: str = "print(1)\n") -> Uri:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(text)
    return Uri(folder / name)


def test_text_that_opens_the_app_arrives_with_its_name(share: Any) -> None:
    intent = Intent(SEND, TEXT="print(1)\n", SUBJECT="Tracker")
    assert share(Activity(intent)) == [clipboard.Text("print(1)\n", "Tracker")]


@pytest.mark.parametrize("extras", [{}, {"TEXT": None}, {"TEXT": "  \n"}])
def test_a_share_of_nothing_is_ignored(share: Any, extras: dict[str, Any]) -> None:
    assert share(Activity(Intent(SEND, **extras))) == []


def test_an_ordinary_launch_sends_nothing(share: Any) -> None:
    assert share(Activity(LAUNCH)) == []
    assert not incoming.has_pending()


def test_a_file_is_copied_in_with_its_name(share: Any, tmp_path: Path) -> None:
    (item,) = share(Activity(Intent(SEND, STREAM=script(tmp_path / "other"))))
    assert isinstance(item, clipboard.File)
    assert item.path.name == "tool.py"
    assert item.path.read_text() == "print(1)\n"
    assert item.path.is_relative_to(tmp_path / "cache" / "received")


def test_a_files_caption_is_not_a_second_item(share: Any, tmp_path: Path) -> None:
    intent = Intent(SEND, STREAM=script(tmp_path / "other"), TEXT="Look at this")
    (item,) = share(Activity(intent))
    assert isinstance(item, clipboard.File)


def test_a_share_while_the_app_is_open_arrives(share: Any, tmp_path: Path) -> None:
    file = Intent(SEND, STREAM=script(tmp_path / "other"))
    text, item = share(Activity(LAUNCH), Intent(SEND, TEXT="hello"), file)
    assert text == clipboard.Text("hello")
    assert item.path.name == "tool.py"


def test_several_files_with_one_name_all_arrive(share: Any, tmp_path: Path) -> None:
    uris = ArrayList([script(tmp_path / n, text=n) for n in ("a", "b")])
    got = share(Activity(Intent(_android_incoming.SEND_MULTIPLE, STREAM=uris)))
    assert [item.path.read_text() for item in got] == ["a", "b"]


def test_open_with_sends_its_file(share: Any, tmp_path: Path) -> None:
    uri = script(tmp_path / "other")
    (item,) = share(Activity(Intent(_android_incoming.VIEW, uri)))
    assert item.path.name == "tool.py"


def test_a_path_is_refused(share: Any, tmp_path: Path) -> None:
    """It would be read as this app, which could name its own private files."""
    uri = Uri(tmp_path / "private.db", scheme="file")
    assert share(Activity(Intent(SEND, STREAM=uri))) == []


def test_a_recreated_activity_does_not_receive_it_again(share: Any) -> None:
    first = Activity(Intent(SEND, TEXT="once"))
    assert len(share(first)) == 1
    second = first.recreated()
    assert share(second) == []
    assert share(second.recreated(), Intent(SEND, TEXT="new")) == [
        clipboard.Text("new")
    ]


def test_reopening_from_recents_does_not_receive_it_again(share: Any) -> None:
    flags = _android_incoming.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY
    assert share(Activity(Intent(SEND, flags=flags, TEXT="once"))) == []


def test_a_file_that_fails_is_left_out(share: Any, tmp_path: Path) -> None:
    """A sender that breaks off doesn't leave half a file to import."""
    activity = Activity(Intent(SEND, STREAM=script(tmp_path / "other")))
    activity.resolver.error = RuntimeError("the sender died")
    assert share(activity) == []
    assert list((tmp_path / "cache" / "received").iterdir()) == []
    assert not incoming.has_pending()


@pytest.mark.parametrize(
    ("given", "name"),
    [
        ("../../files/settings.json", "settings.json"),
        ("..\\up.py", "up.py"),
        ("a\nb\0.py", "ab.py"),
        ("..", "shared"),
        ("", "shared"),
        (None, "shared"),
    ],
)
def test_a_name_cannot_be_a_path(given: str | None, name: str) -> None:
    assert _android_incoming.safe_name(given) == name


def test_the_uri_names_a_file_whose_app_does_not(share: Any, tmp_path: Path) -> None:
    uri = script(tmp_path / "other", "from_uri.py")
    activity = Activity(Intent(SEND, STREAM=uri))
    activity.resolver.names[uri.path] = None
    assert share(activity)[0].path.name == "from_uri.py"


def test_has_pending_while_a_share_is_on_its_way() -> None:
    assert not incoming.has_pending()
    with incoming.arriving():
        assert incoming.has_pending()
    assert not incoming.has_pending()


def test_unprepared_the_activity_is_left_alone() -> None:
    activity = Activity(Intent(SEND, TEXT="hello"))
    _android_incoming.attach(types.SimpleNamespace(native=activity))
    assert activity.listeners == []


def test_back_and_incoming_share_one_app(
    factory: Factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Toga makes one App, so preparing both registers one, once."""
    created: list[str] = []

    class AndroidApp:
        def android_onCreate(self) -> None:
            created.append("toga")

    module = types.ModuleType("toga_android.app")
    module.App = AndroidApp  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "toga_android", types.ModuleType("toga_android"))
    monkeypatch.setitem(sys.modules, "toga_android.app", module)
    monkeypatch.setattr(back, "PLATFORM", "android")
    assert back.prepare()
    app = factory.registered["App"]
    factory.App = app  # type: ignore[attr-defined]  # as Toga's register does
    assert incoming.prepare()
    assert factory.registered["App"] is app
    monkeypatch.setattr(
        _android_incoming, "attach", lambda impl: created.append("incoming")
    )
    app().android_onCreate()  # pyright: ignore[reportAttributeAccessIssue]
    assert created == ["toga", "incoming"]


def test_nothing_to_prepare_elsewhere(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(incoming.sys, "platform", "ios")
    assert incoming.prepare() is False
