"""This package's Android App for Toga: Back, and what other apps share.

An app has one App implementation, so the services that need Toga's Activity
hooks share this subclass of it: :mod:`togax_jkingok.back` and
:mod:`togax_jkingok.incoming`. ``toga_android`` is imported inside
:func:`register`, so this module imports anywhere.
"""

from __future__ import annotations

import toga


def register() -> None:
    """Register the App with Toga, unless it already is.

    Call it before the app is made, so that Toga makes this class.
    """
    from toga.platform import get_factory

    if getattr(vars(get_factory()).get("App"), "HANDLES_BACK", False):
        return  # the other service that needs it got here first

    from toga_android.app import (  # pyright: ignore[reportMissingImports]
        App as AndroidApp,
    )

    @toga.register_impl("App")
    class PhoneApp(AndroidApp):  # type: ignore[misc, valid-type]
        """Toga's Android App, with this package's services in its hooks."""

        HANDLES_BACK = True  # _android_back.enable() may enable back_callback

        def android_onCreate(self) -> None:
            """A new Activity: the first, or one that replaces it later."""
            super().android_onCreate()
            from . import _android_incoming

            _android_incoming.attach(self)

        def android_handleOnBackPressed(self) -> None:
            """Back was pressed while the app said it would take it."""
            from . import _android_back, back

            _android_back.answer(self, back.go_back)
