"""Tabs that are laid out whenever iOS gives them a new size.

Toga's iOS OptionContainer lays a tab out when it's selected, but doesn't hear
when UIKit sizes the tab's view afterwards. With iPadOS 26's floating tab bar,
a tab that wasn't on screen at launch is still 0 by 0 then, so it shows blank
until something else (a rotation) lays it out.

:func:`use_sized_tabs` registers an iOS OptionContainer with Toga
(``toga.register_impl``) that does what Toga's window does for its own
content: it refreshes a tab on a change of size. When a tab first has a size,
``on_select`` is sent again, so whatever was done on selecting it (such as
scrolling a log to its end) is done again now that it can be seen.

Toga makes the tab bar opaque, and UIKit keeps a tab's view clear of an opaque
bar. On iPad it also takes the bar's height off the bottom, although the bar
is at the top, which leaves a gap as tall as the bar under every tab. A tab
whose content is a :class:`~togax_jkingok.SafeArea` keeps clear of the bars
itself, from its safe area, so its view is let under them
(``extendedLayoutIncludesOpaqueBars``) and fills the window. Other content
keeps Toga's layout.

Call it before the app makes its first OptionContainer. Off iOS it does
nothing.
"""

from __future__ import annotations

import sys

_registered = False


def use_sized_tabs() -> bool:
    """Register the iOS OptionContainer, if it can be; False off iOS.

    If Toga has already made an OptionContainer, or toga_iOS doesn't look the
    way this expects, it says so in the log and Toga's own is used.
    """
    global _registered
    if sys.platform != "ios":
        return False
    if not _registered:  # asked again in the same process: already in place
        from . import _ios_tabs, _register

        _registered = _register.register(
            "OptionContainer",
            _ios_tabs.define,
            "Tabs first shown at 0 by 0 stay blank",
        )
    return _registered
