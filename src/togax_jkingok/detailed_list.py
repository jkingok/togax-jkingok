"""Toga's DetailedList, made consistent: row actions, icons, and selection.

- **Row actions without selecting.** Toga's Android and iOS lists show a row's
  actions (a long press, a swipe) without selecting the row or calling
  ``on_select``. Its macOS list selects the row on a right-click before showing
  them, so ``on_select`` runs as well. :func:`use_detailed_list` registers a
  macOS DetailedList (``toga.register_impl``) whose right-click shows the same
  menu without selecting, as macOS lists usually behave.
- **Icons that follow the text colour.** Toga draws a row's icon as it is, so
  black line-art icons all but vanish in dark mode. :func:`tint_icon` makes a
  ``toga.Image`` draw in the colour of the row's text: on iOS as a tinted copy,
  on Android in the theme's text colour, and on macOS in the row's text colour
  (also when selected), which needs :func:`use_detailed_list`.
- **No stale selection.** toga_iOS never deselects a row, so after the list
  reloads, the old row stays selected and a later read of ``selection`` can
  return it instead of the row just tapped. :func:`clear_selection` deselects
  it; call it once ``on_select`` has read the row.

Call :func:`use_detailed_list` before the app makes its first DetailedList.
Off the platforms named, each does nothing.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

import toga

log = logging.getLogger(__name__)

_registered = False


def use_detailed_list() -> bool:
    """Register the macOS DetailedList, if it can be; False off macOS.

    If Toga has already made a DetailedList, or toga_cocoa doesn't look the
    way this expects, it says so in the log and Toga's own is used.
    """
    global _registered
    if sys.platform != "darwin":
        return False
    if not _registered:  # asked again in the same process: already in place
        from . import _cocoa_detailedlist, _register

        _registered = _register.register(
            "DetailedList",
            _cocoa_detailedlist.define,
            "List icons not tinted, and right-click selects the row",
        )
    return _registered


def tint_icon(image: toga.Image) -> toga.Image:
    """`image`, drawn in a list row's text colour; returned for convenience.

    For black line-art icons given to a DetailedList row. iOS tints a copy
    with ``labelColor``. Android redraws it in the theme's primary text colour,
    read now: a list loaded before a change of appearance keeps the old colour
    until it is loaded again. macOS marks it, so the list from
    :func:`use_detailed_list` draws it in the row's text colour. Elsewhere it
    is left as it is.
    """
    if sys.platform == "ios":
        from toga_iOS.libs import UIColor  # pyright: ignore[reportMissingImports]

        # A property, as toga_iOS's other colours are. Calling it as a method
        # first would stop a later declaration working for everyone sharing
        # the class (toga-console declares it, and draws nothing if that fails)
        UIColor.declare_class_property("labelColor")
        image._impl.native = image._impl.native.imageWithTintColor(
            UIColor.labelColor,
            renderingMode=1,  # UIImageRenderingModeAlwaysOriginal
        )
    elif sys.platform == "darwin":
        from . import _cocoa_detailedlist

        _cocoa_detailedlist.mark(image._impl.native)
    elif sys.platform == "android":
        from . import _android_tint

        try:
            activity = _activity()
        except RuntimeError as error:
            log.warning(f"Couldn't tint a list icon: {error}")
        else:
            _android_tint.tint_image(image, activity)
    return image


def _activity() -> Any:
    """The Android activity whose theme gives the text colour."""
    app = toga.App.app
    if app is None:
        raise RuntimeError("no app yet")
    return app._impl.native


def clear_selection(widget: toga.DetailedList) -> None:
    """Deselect `widget`'s selected row on iOS, once it has been read.

    toga_iOS never deselects a row, so after the list reloads the old row
    stays selected and a later tap can read it instead of the row that was
    actually tapped. Other platforms need nothing.
    """
    if sys.platform == "ios":
        table = widget._impl.native
        if path := table.indexPathForSelectedRow:
            table.deselectRowAtIndexPath(path, animated=True)
