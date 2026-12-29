"""What other apps send this app: files, folders and text.

On iOS an app shows up in another app's Share Sheet, and in Files' Share and
Open In, for the document types its ``Info.plist`` declares
(``CFBundleDocumentTypes``). iOS then opens the app with the item's file URL.
Text has no file, so the Share Sheet offers it only to apps with a share
extension; its Copy action, then Paste, covers text instead.

Toga's iOS scene delegate passes those URLs to the main window's
``uikit_scene_openURLContexts`` hook, or, when they launch the app, to the
connection options of ``uikit_scene_willConnectToSession_options``. The main
window that :mod:`togax_jkingok.scene_window` registers hands each one here:
a file or folder is copied into the app's cache (it may be another app's, open
only for a moment), then given to the handler set with :func:`on_receive`.

On Android an app shows up in the share sheet for the types its main activity's
intent filters declare, and is sent files and text, never folders. An app that
wants them calls :func:`prepare` before its ``toga.App`` is made, and declares
the types it can open in its Briefcase configuration (see the README). One that
doesn't do both receives nothing.

What arrives before a handler is set (the app was launched to open it) is
kept, and delivered as soon as one is. On other platforms nothing arrives yet.

What isn't opened in place iOS copies into the app's own ``Documents/Inbox``,
which is the app's to empty. While an earlier copy is still there, the next
of the same name is numbered (``tool-2.zip``). So a copy is deleted once it is
read (:func:`empty_inbox`), and beside a leftover one gets its own name back
(:func:`inbox_name`): sharing something again always gives the same name.
"""

from __future__ import annotations

import logging
import re
import shutil
import sys
import tempfile
from collections.abc import Callable, Collection, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .clipboard import File, Text

log = logging.getLogger(__name__)

INBOX = "Inbox"  # in the app's Documents: where iOS puts copies for the app
# A name iOS numbered because the Inbox had it already: tool-2.zip
NUMBERED = re.compile(r"(?P<stem>.+)-\d+(?P<suffix>\.[^.]+)?")


@dataclass(frozen=True)
class Folder:
    """A folder sent to the app, copied to `path`."""

    path: Path


# Text arrives only on Android; an app can also pass what Paste reads through
# the same handling
Received = Text | File | Folder
Handler = Callable[[Received], object]

_handler: Handler | None = None
_pending: list[Received] = []
_arriving = 0  # shares still being copied in, on Android


def prepare() -> bool:
    """Have Android pass on what's shared to the app. Before the app is made.

    Returns whether it registered (False elsewhere: iOS needs no preparing).
    An app run inside another, which has its own App, isn't affected.
    """
    if sys.platform != "android":
        return False
    from . import _android_app, _android_incoming

    _android_app.register()
    _android_incoming.wanted = True
    return True


def on_receive(handler: Handler | None) -> None:
    """Call `handler` with each item sent to the app (None: keep them instead).

    Anything kept until now is handed to it at once, oldest first. The
    handler is called on the event loop's thread and should return quickly:
    start a task for anything that waits on the user.
    """
    global _handler
    _handler = handler
    while _handler is not None and _pending:
        _handler(_pending.pop(0))


def snapshot() -> Callable[[], None]:
    """Note the handler set now; call what's returned to put it back.

    For an app that runs others inside it, which share this module: an app it
    runs may set a handler of its own, and get what's shared while it runs, and
    this gives the outer app its handler back afterwards.
    """
    saved = _handler

    def restore() -> None:
        if _handler != saved:
            on_receive(saved)

    return restore


def has_pending() -> bool:
    """Whether items are waiting for a handler (the app was launched to open one).

    Also true while one is still being copied in, which Android does in the
    background: it may have to be downloaded first.
    """
    return bool(_pending) or _arriving > 0


@contextmanager
def arriving() -> Iterator[None]:
    """Count something as on its way, for :func:`has_pending`, until this ends."""
    global _arriving
    _arriving += 1
    try:
        yield
    finally:
        _arriving -= 1


def receive(item: Received) -> None:
    """Hand `item` to the handler, or keep it until there is one."""
    log.debug("Received %s", item)
    if _handler is None:
        _pending.append(item)
    else:
        _handler(item)


def path_from_url(url: str) -> Path | None:
    """The local path of a ``file:`` URL, or None for any other URL."""
    parts = urlsplit(url)
    if parts.scheme != "file":
        return None
    return Path(unquote(parts.path))


def in_inbox(path: Path, documents: Path) -> bool:
    """Whether `path` is directly in the Inbox of `documents`, the app's own.

    Another app's Inbox isn't: a file there is that app's, opened in place.
    """
    # Resolved, as iOS gives both /var/mobile and /private/var/mobile
    return path.parent.resolve() == (documents / INBOX).resolve()


def inbox_name(path: Path, together: Collection[Path] = ()) -> str:
    """The name the item copied to `path`, in the Inbox, was sent with.

    ``tool-2.zip`` is ``tool.zip`` if the Inbox still has a ``tool.zip``, which
    is why iOS numbered it. Otherwise the number is the item's own, as it is
    when that ``tool.zip`` is one of `together`, the items sent with this one.
    """
    match = NUMBERED.fullmatch(path.name)
    if match is None:
        return path.name
    original = path.with_name(match["stem"] + (match["suffix"] or ""))
    if original in together or not original.exists():
        return path.name
    return original.name


def empty_inbox(path: Path) -> None:
    """Delete the item at `path`, in the Inbox, now that it has been copied in."""
    try:
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    except OSError:
        log.warning("Couldn't delete %s from the Inbox", path.name, exc_info=True)


def copy_in(source: Path, into: Path, name: str | None = None) -> File | Folder:
    """Copy the file or folder `source` into a new folder in `into`.

    Each item gets a folder of its own, so two sent together can share a
    name. The copy keeps the item's name, unless `name` gives another.
    Raises OSError if it can't be read.
    """
    into.mkdir(parents=True, exist_ok=True)
    holder = Path(tempfile.mkdtemp(dir=into))
    target = holder / (name or source.name)
    if source.is_dir():
        shutil.copytree(source, target)
        return Folder(target)
    shutil.copy2(source, target)
    return File(target)


def item_for_url(
    url: str,
    into: Path,
    documents: Path | None = None,
    together: Collection[Path] = (),
) -> Received | None:
    """What `url` sends: a copy of its file or folder, or None if not a file URL.

    With `documents`, the app's own Documents folder, an item in its Inbox is
    copied under the name it was sent with, then deleted from there. Leave it
    out for an item opened in place, which stays where it is. `together` is the
    paths of everything sent at once (see :func:`inbox_name`).
    """
    path = path_from_url(url)
    if path is None:
        return None
    if documents is None or not in_inbox(path, documents):
        return copy_in(path, into)
    item = copy_in(path, into, inbox_name(path, together))
    empty_inbox(path)
    return item
