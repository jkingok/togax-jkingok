"""Android's Back, through Toga's ``back_callback`` (Android only).

The App that receives it is registered by :mod:`togax_jkingok._android_app`.
The callback stays disabled until :func:`enable` says Back has somewhere to go.
"""

from __future__ import annotations

from typing import Any


def answer(impl: Any, go_back: Any) -> None:
    """Run `go_back` for Back; if it declines, Android's default runs.

    `impl` is Toga's Android App. Declining shouldn't happen, as the callback
    is only enabled when there is somewhere to go, but Back must never be
    dead: step aside, dispatch again, and leave enabling to the next update.
    """
    if not go_back():
        impl.back_callback.setEnabled(False)
        impl.native.getOnBackPressedDispatcher().onBackPressed()


def enable(app: Any, enabled: bool) -> None:
    """Enable or disable `app`'s Back callback, if its App is ours.

    An app run inside another (its App isn't :mod:`togax_jkingok._android_app`'s)
    leaves that app's Back alone.
    """
    impl = getattr(app, "_impl", None)
    callback = getattr(impl, "back_callback", None)
    if callback is not None and getattr(impl, "HANDLES_BACK", False):
        callback.setEnabled(enabled)
