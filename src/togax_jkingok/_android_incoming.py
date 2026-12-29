"""What Android's share sheet sends the app: files and text (Android only).

Android starts the app's activity with an intent (``ACTION_SEND``,
``ACTION_SEND_MULTIPLE``, or ``ACTION_VIEW`` for Open with). If the activity is
already open, and its ``launchMode`` is ``singleTask``, it's given the intent
instead. Toga has no hook for that (``onNewIntent``), but AndroidX passes it to
the listeners added with ``addOnNewIntentListener``, so neither Toga nor
Briefcase's template has to change.

A file arrives as a ``content://`` URI, readable only for a while, so it's
copied into the app's cache. That is done off the main thread, as the sending
app may have to download it first. ``java`` is imported inside each function,
so this module imports anywhere.
"""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

from . import incoming
from .clipboard import File, Text

log = logging.getLogger(__name__)

SEND = "android.intent.action.SEND"
SEND_MULTIPLE = "android.intent.action.SEND_MULTIPLE"
VIEW = "android.intent.action.VIEW"
EXTRA_STREAM = "android.intent.extra.STREAM"
EXTRA_TEXT = "android.intent.extra.TEXT"
# Where the sending app may put a name for its text, best first
NAME_EXTRAS = ("android.intent.extra.SUBJECT", "android.intent.extra.TITLE")
FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY = 0x00100000
DISPLAY_NAME = "_display_name"  # OpenableColumns.DISPLAY_NAME
STATE_KEY = "togax_jkingok.incoming"
FALLBACK_NAME = "shared"

wanted = False  # set by incoming.prepare()
_tasks: set[asyncio.Task[None]] = set()  # kept, as the loop only holds weak refs


def attach(impl: Any) -> None:
    """Receive what's sent to the new Activity of `impl`, Toga's Android App.

    That is the intent that started it, if it's a share, and any it's given
    while it's open.
    """
    if not wanted:
        return
    from java import (  # type: ignore[import-not-found]  # Chaquopy
        dynamic_proxy,
        jclass,
    )

    class Listener(dynamic_proxy(jclass("androidx.core.util.Consumer"))):  # type: ignore[misc]
        """AndroidX's listener for the activity's onNewIntent."""

        def accept(self, intent: Any) -> None:
            take(impl, intent)

    activity = impl.native
    activity.addOnNewIntentListener(Listener())
    # Both are needed: noting the state is what the next Activity checks
    restored = was_restored(activity)
    intent = activity.getIntent()
    if intent is not None and not restored and not from_history(intent):
        take(impl, intent)


def was_restored(activity: Any) -> bool:
    """Whether `activity` replaces one Android destroyed, and note that this ran.

    Android gives the replacement (after a change to dark mode, say, or when
    the system reclaimed the app's memory) the same intent, whose share has
    been received already.
    """
    from java import (  # type: ignore[import-not-found]  # Chaquopy
        dynamic_proxy,
        jclass,
    )

    interface = jclass("androidx.savedstate.SavedStateRegistry$SavedStateProvider")

    class Provider(dynamic_proxy(interface)):  # type: ignore[misc]
        """Saves an empty state: that there is one is all that's needed."""

        def saveState(self) -> Any:
            return jclass("android.os.Bundle")()

    registry = activity.getSavedStateRegistry()
    restored = registry.consumeRestoredStateForKey(STATE_KEY) is not None
    registry.registerSavedStateProvider(STATE_KEY, Provider())
    return restored


def from_history(intent: Any) -> bool:
    """Whether the user reopened the app from Recents, which repeats `intent`."""
    return bool(intent.getFlags() & FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY)


def take(impl: Any, intent: Any) -> None:
    """Receive what `intent` sends, if it's a share, in the background."""
    try:
        text, uris = contents(intent)
    except Exception:
        log.warning("Couldn't read what was sent", exc_info=True)
        return
    if text is None and not uris:
        return
    into = Path(impl.interface.paths.cache) / "received"
    # Entered here, not in the task, so has_pending() is true from now on
    arriving = incoming.arriving()
    arriving.__enter__()
    task = impl.loop.create_task(deliver(impl.native, text, uris, into))
    _tasks.add(task)

    def done(task: asyncio.Task[None]) -> None:
        _tasks.discard(task)
        arriving.__exit__(None, None, None)

    task.add_done_callback(done)


def contents(intent: Any) -> tuple[Text | None, list[Any]]:
    """The text, or the URIs of the files, that `intent` sends.

    Text sent along with a file is its caption, so only the file is received.
    """
    action = intent.getAction()
    uris: list[Any] = []
    if action == VIEW:
        uris = [intent.getData()]
    elif action == SEND:
        uris = [intent.getParcelableExtra(EXTRA_STREAM)]
    elif action == SEND_MULTIPLE:
        several = intent.getParcelableArrayListExtra(EXTRA_STREAM)
        if several is not None:
            uris = [several.get(i) for i in range(several.size())]
    # Only content:// is another app's to give. A file:// path would be read
    # with this app's own access, so it could name one of its private files
    uris = [uri for uri in uris if uri is not None and uri.getScheme() == "content"]
    if uris or action != SEND:
        return None, uris
    text = intent.getCharSequenceExtra(EXTRA_TEXT)  # may be styled, not a str
    if text is None or not str(text).strip():
        return None, []
    names = (intent.getCharSequenceExtra(extra) for extra in NAME_EXTRAS)
    name = next((str(n) for n in names if n is not None and str(n).strip()), None)
    return Text(str(text), name), []


async def deliver(
    activity: Any, text: Text | None, uris: list[Any], into: Path
) -> None:
    """Hand `text`, or a copy of each of `uris`, to :func:`incoming.receive`."""
    if text is not None:
        incoming.receive(text)
    resolver = activity.getContentResolver() if uris else None
    for uri in uris:
        try:
            item = await asyncio.to_thread(copy_in, resolver, uri, into)
        except Exception:
            log.warning("Couldn't read what was sent: %s", uri, exc_info=True)
            continue
        incoming.receive(item)


def copy_in(resolver: Any, uri: Any, into: Path) -> File:
    """Copy the file `uri` names into a new folder in `into`, keeping its name."""
    name = safe_name(display_name(resolver, uri) or uri.getLastPathSegment())
    descriptor = resolver.openFileDescriptor(uri, "r")
    if descriptor is None:
        raise OSError(f"Nothing to read at {uri}")
    into.mkdir(parents=True, exist_ok=True)
    holder = Path(tempfile.mkdtemp(dir=into))
    try:
        # A duplicate, so the original can still say if the sender failed
        with (
            os.fdopen(os.dup(descriptor.getFd()), "rb") as source,
            (holder / name).open("wb") as target,
        ):
            shutil.copyfileobj(source, target)
        descriptor.checkError()
    except BaseException:
        shutil.rmtree(holder, ignore_errors=True)
        raise
    finally:
        descriptor.close()
    return File(holder / name)


def display_name(resolver: Any, uri: Any) -> str | None:
    """The name the sending app gives the file at `uri`, if it gives one."""
    try:
        cursor = resolver.query(uri, None, None, None, None)
    except Exception:
        log.debug("No name for %s", uri, exc_info=True)
        return None
    if cursor is None:
        return None
    try:
        column = cursor.getColumnIndex(DISPLAY_NAME)
        if column < 0 or not cursor.moveToFirst():
            return None
        return cursor.getString(column)
    finally:
        cursor.close()


def safe_name(name: str | None) -> str:
    """`name` as one file name: another app chose it, so it can't name a path."""
    printable = "".join(ch for ch in name or "" if ch.isprintable())
    last = PurePosixPath(printable.replace("\\", "/")).name.strip()
    return FALLBACK_NAME if last in ("", ".", "..") else last
