"""macOS: Toga's DetailedList, its right-click not selecting, icons tinted.

See :mod:`togax_jkingok.detailed_list`. Toga's Cocoa ``DetailedList`` answers a
right-click by selecting the row under the pointer and then showing the row's
actions as a menu, so ``on_select`` runs too. And the menu items remember the
row's number: once the list's data changes (a folder opens), an action could
reach whatever row now has that number. :func:`make_list_class` makes a
subclass of Toga's table view whose context menu is the same one, without the
selection. That is how macOS lists usually behave (the right-clicked row is
outlined, not selected), and how Toga's own Android (since beeware/toga#4967)
and iOS lists show a row's actions: the row isn't selected, ``on_select``
isn't called, and nothing is shown when no action is enabled.

Toga's cell draws each row's icon itself (``drawInRect`` in its
``TogaDetailedCell``), as it is, so black line-art icons stay black in dark
mode and on a selected row. The cell here draws an icon :func:`mark`-ed in the
colour Toga uses for the row's text: the text colour, or the selected-text
colour on a selected row in the key window. Any other icon keeps its colours.
The cell then draws exactly as Toga's does.

Annotations are not postponed here: rubicon reads them as Objective-C types.
"""

import logging
from typing import Any

import toga

log = logging.getLogger(__name__)

# Addresses of the NSImages to draw in the row's text colour
_marked: set[int] = set()


def pointer(native: Any) -> int:
    """A native object's address, or 0 if it has none."""
    ptr = getattr(native, "ptr", None)
    return int(getattr(ptr, "value", None) or 0)


def mark(native: Any) -> None:
    """Draw `native`, an NSImage, in the row's text colour in a list."""
    _marked.add(pointer(native))


def marked(native: Any) -> bool:
    """Whether `native` is drawn in the row's text colour (see :func:`mark`)."""
    return native is not None and pointer(native) in _marked


def menu_titles(impl: Any) -> list[tuple[str, str]]:
    """The enabled actions as (title, selector) pairs, in Toga's order."""
    items = []
    if impl.primary_action_enabled:
        items.append((impl.interface._primary_action, "primaryActionOnRow:"))
    if impl.secondary_action_enabled:
        items.append((impl.interface._secondary_action, "secondaryActionOnRow:"))
    return items


def make_list_class(module: Any) -> Any:
    """A subclass of Toga's ``TogaList`` whose context menu doesn't select.

    `module` is ``toga_cocoa.widgets.detailedlist``. AttributeError if Toga's
    list doesn't have what this menu needs.
    """
    from rubicon.objc import SEL, objc_method  # pyright: ignore[reportMissingImports]

    module.NSMenu  # noqa: B018 (the menu is made from it)
    for selector in ("primaryActionOnRow:", "secondaryActionOnRow:"):
        if not module.TogaList.instancesRespondToSelector(SEL(selector)):
            raise AttributeError(f"TogaList has no {selector}")

    class TogaListNoSelect(module.TogaList):  # type: ignore[misc, valid-type, name-defined]
        """Toga's list, with a context menu that leaves the selection alone."""

        # No annotations: rubicon reads them as Objective-C types (an object in,
        # an object out, as Toga's own method has)
        @objc_method
        def menuForEvent_(self, event):
            items = menu_titles(self.impl)
            point = self.convertPoint(event.locationInWindow, fromView=None)
            row = self.rowAtPoint(point)
            popup = None
            if items and row >= 0:
                popup = module.NSMenu.alloc().initWithTitle("popup")
                for title, selector in items:
                    item = popup.addItemWithTitle(
                        title, action=SEL(selector), keyEquivalent=""
                    )
                    item.tag = row
            self.impl._popup = popup  # as Toga keeps it
            return popup

    return TogaListNoSelect


def define() -> type:
    """Define, and so register, Toga's Cocoa DetailedList (see the module)."""
    from rubicon.objc import objc_method, send_super  # pyright: ignore
    from rubicon.objc.runtime import objc_id  # pyright: ignore
    from toga_cocoa.libs import (  # pyright: ignore[reportMissingImports]
        NSBezierPath,
        NSColor,
        NSCompositingOperationSourceAtop,
        NSGraphicsContext,
        NSPoint,
        NSRect,
    )
    from toga_cocoa.widgets import detailedlist  # pyright: ignore

    def row_text_color(cell: Any) -> Any:
        """The colour Toga's cell gives the row's text (see its drawing)."""
        view = cell.controlView
        if (
            view
            and view.window
            and view.window.firstResponder == view
            and view.window.isKeyWindow()
            and cell.isHighlighted()
        ):
            return NSColor.alternateSelectedControlTextColor
        return NSColor.textColor

    def tinted(image: Any, color: Any) -> Any:
        """A copy of `image`, filled with `color` where it is opaque."""
        copy = image.copy()
        copy.lockFocus()
        color.set()
        NSGraphicsContext.currentContext.compositingOperation = (
            NSCompositingOperationSourceAtop
        )
        NSBezierPath.fillRect(NSRect(NSPoint(0, 0), copy.size))
        copy.unlockFocus()
        return copy

    class TintingDetailedCell(detailedlist.TogaDetailedCell):  # type: ignore[misc, valid-type, name-defined]
        """Toga's cell, drawing a marked icon in the row's text colour."""

        # Annotated as Toga's own method is: rubicon reads them as ObjC types,
        # which is also why this module doesn't postpone annotations
        @objc_method
        def drawInteriorWithFrame_inView_(self, cellFrame: NSRect, view) -> None:  # type: ignore[valid-type]
            attrs = self.objectValue.attrs
            icon = attrs["icon"]
            if marked(icon):
                try:
                    attrs["icon"] = tinted(icon, row_text_color(self))
                except Exception as error:  # noqa: BLE001  (drawn untinted instead)
                    log.warning(f"Couldn't tint a list icon: {error}")
            try:
                send_super(
                    __class__,
                    self,
                    "drawInteriorWithFrame:inView:",
                    cellFrame,
                    view,
                    argtypes=[NSRect, objc_id],
                )
            finally:
                attrs["icon"] = icon

    list_class = make_list_class(detailedlist)

    @toga.register_impl("DetailedList")
    class ActionsDetailedList(detailedlist.DetailedList):  # type: ignore[misc, valid-type, name-defined]
        """Toga's DetailedList, with this module's table view and cell."""

        def create(self) -> None:
            """Toga's own ``create``, with this module's two classes in it."""
            native = list_class.alloc().init()
            self.native_detailedlist = native
            native.interface = self.interface
            native.impl = self
            native.columnAutoresizingStyle = (
                detailedlist.NSTableViewColumnAutoresizingStyle.Uniform
            )
            native.focusRingType = detailedlist.NSFocusRingType.None_
            native.allowsMultipleSelection = False

            # Disable all actions by default.
            self.primary_action_enabled = False
            self.secondary_action_enabled = False

            self.native = detailedlist.RefreshableScrollView.alloc().initWithDocument(
                native
            )
            self.native.interface = self.interface
            self.native.impl = self

            column = detailedlist.NSTableColumn.alloc().initWithIdentifier("data")
            native.addTableColumn(column)
            self.columns = [column]
            column.dataCell = TintingDetailedCell.alloc().init()

            native.headerView = None
            native.delegate = native
            native.dataSource = native

            self.add_constraints()

    return ActionsDetailedList
