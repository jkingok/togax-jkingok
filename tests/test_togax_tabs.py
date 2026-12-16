"""iOS tabs are laid out again when UIKit sizes them (iPadOS 26).

The OptionContainer subclass needs toga_iOS, so a stand-in for it is used here.
SafeArea tabs also fill the window, under Toga's opaque tab bar: UIKit keeps a
tab's view clear of an opaque bar, and on iPad also took the bar's height off
the bottom. A SafeArea pads for the bars itself; other content keeps Toga's
layout.
"""

from __future__ import annotations

import sys
import types
from types import SimpleNamespace
from typing import Any

import pytest
import toga

from tests.support_impls import Factory, factory_fixture  # noqa: F401 (fixture)
from togax_jkingok import SafeArea, SafeColumn, tabs
from togax_jkingok._ios_tabs import keeps_clear_itself, resized


class Content:
    """A tab's root widget impl, counting the refreshes asked of it."""

    def __init__(self) -> None:
        self.refreshes = 0
        self.interface = self

    def refresh(self) -> None:
        self.refreshes += 1


def container(width: float, height: float) -> Any:
    """A tab's container: its size, its content, and its view controller."""
    return SimpleNamespace(
        width=width,
        height=height,
        content=Content(),
        controller=SimpleNamespace(extendedLayoutIncludesOpaqueBars=False),
    )


@pytest.fixture(name="toga_ios")
def toga_ios_fixture(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    """A stand-in toga_iOS OptionContainer, adding a container per tab."""

    class OptionContainer:
        def __init__(self) -> None:
            self.sub_containers: list[Any] = []
            self.interface = SimpleNamespace(selected=0)
            self.interface.on_select = lambda: setattr(
                self.interface, "selected", self.interface.selected + 1
            )

        def add_option(self, index: int, text: str, widget: Any, icon: Any) -> None:
            tab = container(0, 0)
            if widget is not None:  # a real tab's content; else a counting one
                tab.content = widget
            self.sub_containers.insert(index, tab)

    module = types.ModuleType("toga_iOS.widgets.optioncontainer")
    module.OptionContainer = OptionContainer  # type: ignore[attr-defined]
    widgets = types.ModuleType("toga_iOS.widgets")
    widgets.optioncontainer = module  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "toga_iOS", types.ModuleType("toga_iOS"))
    monkeypatch.setitem(sys.modules, "toga_iOS.widgets", widgets)
    monkeypatch.setitem(sys.modules, "toga_iOS.widgets.optioncontainer", module)
    monkeypatch.setattr(sys, "platform", "ios")
    monkeypatch.setattr(tabs, "_registered", False)
    return module


def test_a_new_size_refreshes_the_tab() -> None:
    tab = container(820, 1030)
    resized(tab, None)
    assert tab.content.refreshes == 1


def test_the_same_size_again_does_nothing() -> None:
    """UIKit lays the view out often; only a change of size is worth a layout."""
    tab = container(820, 1030)
    resized(tab, None)
    resized(tab, None)
    assert tab.content.refreshes == 1
    tab.width, tab.height = 1180, 670  # rotated
    resized(tab, None)
    assert tab.content.refreshes == 2


def test_on_shown_is_called_when_the_tab_first_has_a_size() -> None:
    """A tab selected at 0 by 0 is shown once it has a size, and only then."""
    shown: list[bool] = []
    tab = container(0, 0)
    resized(tab, lambda: shown.append(True))
    assert shown == []
    tab.width, tab.height = 820, 1030
    resized(tab, lambda: shown.append(True))
    assert shown == [True]
    tab.width, tab.height = 1180, 670  # a rotation isn't a first showing
    resized(tab, lambda: shown.append(True))
    assert shown == [True]


def test_a_tab_without_content_is_left_alone() -> None:
    tab = SimpleNamespace(width=820, height=1030, content=None)
    resized(tab, lambda: pytest.fail("not shown"))


def test_each_tab_follows_its_own_size(
    toga_ios: types.ModuleType, factory: Factory
) -> None:
    assert tabs.use_sized_tabs()
    impl = factory.registered["OptionContainer"]()
    impl.add_option(0, "List", None, None)
    impl.add_option(1, "Logs", None, None)
    first, second = impl.sub_containers
    first.width, first.height = 820, 1030
    first.on_native_layout(first)
    assert first.content.refreshes == 1 and second.content.refreshes == 0
    assert impl.interface.selected == 1  # shown: selected again


def test_not_once_toga_has_loaded_its_own(
    toga_ios: types.ModuleType, factory: Factory
) -> None:
    factory.OptionContainer = object  # type: ignore[attr-defined]
    assert not tabs.use_sized_tabs()
    assert factory.registered == {}


@pytest.mark.parametrize("platform", ["android", "darwin", "linux", "win32"])
def test_only_on_ios(
    monkeypatch: pytest.MonkeyPatch, factory: Factory, platform: str
) -> None:
    monkeypatch.setattr(sys, "platform", platform)
    assert not tabs.use_sized_tabs()
    assert factory.registered == {}


def test_without_toga_ios_it_says_so(
    toga_ios: types.ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    factory: Factory,
) -> None:
    monkeypatch.setitem(sys.modules, "toga_iOS.widgets", None)  # import fails
    assert not tabs.use_sized_tabs()
    assert "stay blank" in caplog.text and factory.registered == {}


def impl_of(widget: toga.Widget) -> SimpleNamespace:
    """A tab content's impl, as Toga's OptionContainer is given it."""
    return SimpleNamespace(interface=widget, refresh=lambda: None)


def test_a_safe_area_tab_goes_under_the_bars(
    toga_ios: types.ModuleType, factory: Factory
) -> None:
    assert tabs.use_sized_tabs()
    impl = factory.registered["OptionContainer"]()
    # Not built: with the platform made iOS, building one would reach for UIKit
    impl.add_option(0, "List", impl_of(SafeArea.__new__(SafeArea)), None)
    (tab,) = impl.sub_containers
    assert tab.controller.extendedLayoutIncludesOpaqueBars is True


def test_other_content_keeps_toga_layout(
    toga_ios: types.ModuleType, factory: Factory
) -> None:
    """A script's own tabs may not keep clear of the bars, so they stay clear."""
    assert tabs.use_sized_tabs()
    impl = factory.registered["OptionContainer"]()
    impl.add_option(0, "Plain", impl_of(toga.Box()), None)
    impl.add_option(1, "None", None, None)
    assert [
        tab.controller.extendedLayoutIncludesOpaqueBars for tab in impl.sub_containers
    ] == [False, False]


def test_keeps_clear_itself_only_for_a_safe_area() -> None:
    assert keeps_clear_itself(impl_of(SafeColumn()))
    assert not keeps_clear_itself(impl_of(toga.Box()))
    assert not keeps_clear_itself(None)
