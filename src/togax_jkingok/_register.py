"""Registering this package's Toga backend classes (``toga.register_impl``).

Where a Toga widget should behave differently on one platform, the package
subclasses that backend's class and decorates it with
``@toga.register_impl("Name")``, rather than patching Toga's modules. The class
is defined, and so registered, by a function called before the app makes its
first such widget: only widgets made afterwards use it.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

log = logging.getLogger(__name__)


def register(name: str, define: Callable[[], object], what: str) -> bool:
    """Call `define`, which registers Toga's `name`; False if it can't be.

    Not once Toga has loaded its own `name` (which would only reach widgets
    made later, with Toga's warning) or something else has registered one, and
    not if `define` finds the backend isn't as it expects (it raises ImportError
    or AttributeError before decorating its class). `what` says, for the log,
    what is lost then.
    """
    from toga.platform import get_factory

    if name in vars(get_factory()):
        log.warning(f"{what}: Toga's {name} is already in use")
        return False
    try:
        define()
    except (ImportError, AttributeError) as error:
        log.warning(f"{what}: {error}")
        return False
    return True
