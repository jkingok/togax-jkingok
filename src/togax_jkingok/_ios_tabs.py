"""iOS: Toga's OptionContainer, laying a tab out again on a new size (see tabs)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import toga


def resized(container: Any, on_shown: Callable[[], Any] | None) -> None:
    """A tab container's ``on_native_layout``: refresh its content on a new size.

    `on_shown` is called when the tab first has a size.
    """
    size = (float(container.width), float(container.height))
    last: tuple[float, float] | None = getattr(container, "_tab_size", None)
    if container.content is None or last == size:
        return
    shown = size[0] > 0 and size[1] > 0 and not (last and min(last) > 0)
    container._tab_size = size
    container.content.interface.refresh()
    if shown and on_shown is not None:
        on_shown()


def keeps_clear_itself(widget: Any) -> bool:
    """Whether a tab's content (a widget impl) is a SafeArea, padded for the bars."""
    from .safe_area import SafeArea

    return isinstance(getattr(widget, "interface", None), SafeArea)


def define() -> type:
    """Define, and so register, Toga's iOS OptionContainer whose tabs follow their size."""
    from toga_iOS.widgets import optioncontainer  # pyright: ignore

    @toga.register_impl("OptionContainer")
    class SizedOptionContainer(optioncontainer.OptionContainer):  # type: ignore[misc, valid-type, name-defined]
        """Toga's OptionContainer, laying a tab out again on a new size."""

        def add_option(self, index: int, *args: Any, **kwargs: Any) -> None:
            super().add_option(index, *args, **kwargs)
            container = self.sub_containers[index]
            container.on_native_layout = self.tab_resized
            widget = args[1] if len(args) > 1 else kwargs.get("widget")
            if keeps_clear_itself(widget):
                container.controller.extendedLayoutIncludesOpaqueBars = True

        def tab_resized(self, container: Any) -> None:
            resized(container, self.interface.on_select)

    return SizedOptionContainer
