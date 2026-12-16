"""DetailedList made consistent: right-click, icon tinting, iOS deselection.

The Objective-C classes need Cocoa, so they are checked on a Mac; these tests
cover what decides the menu, the marking, the registration rules, and the
platform choices, with stand-ins for the native objects.
"""

from __future__ import annotations

import sys
import types
from types import SimpleNamespace
from typing import Any, ClassVar

import pytest
import toga

from tests.support_impls import Factory, factory_fixture  # noqa: F401 (fixture)
from togax_jkingok import _cocoa_detailedlist, detailed_list


@pytest.fixture(autouse=True)
def no_marks(monkeypatch: pytest.MonkeyPatch) -> None:
    """Start each test with nothing marked.

    Marks are addresses, and a stand-in freed by an earlier test can leave its
    address to a new one, which would then look marked.
    """
    monkeypatch.setattr(_cocoa_detailedlist, "_marked", set())


def impl(primary: bool, secondary: bool) -> Any:
    interface = SimpleNamespace(_primary_action="Info", _secondary_action="Setup")
    return SimpleNamespace(
        interface=interface,
        primary_action_enabled=primary,
        secondary_action_enabled=secondary,
    )


def test_the_menu_has_the_enabled_actions_in_order() -> None:
    assert _cocoa_detailedlist.menu_titles(impl(True, True)) == [
        ("Info", "primaryActionOnRow:"),
        ("Setup", "secondaryActionOnRow:"),
    ]
    assert _cocoa_detailedlist.menu_titles(impl(False, True)) == [
        ("Setup", "secondaryActionOnRow:")
    ]
    assert _cocoa_detailedlist.menu_titles(impl(False, False)) == []


def cocoa_module(responds: bool) -> Any:
    """A stand-in ``toga_cocoa.widgets.detailedlist``."""
    return SimpleNamespace(
        TogaList=SimpleNamespace(instancesRespondToSelector=lambda selector: responds),
        NSMenu=object(),
    )


def test_an_unexpected_toga_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without Toga's action selectors the menu couldn't work, so no class."""
    monkeypatch.setitem(
        sys.modules,
        "rubicon.objc",
        SimpleNamespace(SEL=lambda name: name, objc_method=lambda f: f),
    )
    with pytest.raises(AttributeError, match="primaryActionOnRow:"):
        _cocoa_detailedlist.make_list_class(cocoa_module(responds=False))
    module = cocoa_module(responds=True)
    del module.NSMenu
    with pytest.raises(AttributeError):
        _cocoa_detailedlist.make_list_class(module)


def native_image() -> Any:
    """A stand-in NSImage, with the address rubicon gives it."""
    image = SimpleNamespace()
    image.ptr = SimpleNamespace(value=id(image))
    return image


def toga_image() -> Any:
    """A toga.Image, as far as tint_icon looks at it."""
    return SimpleNamespace(_impl=SimpleNamespace(native=native_image()))


@pytest.fixture
def macos(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(detailed_list, "_registered", False)


@pytest.mark.usefixtures("macos")
def test_a_tinted_icon_is_marked_on_macos() -> None:
    image = toga_image()
    assert detailed_list.tint_icon(image) is image
    assert _cocoa_detailedlist.marked(image._impl.native)


def test_other_icons_and_none_are_not_marked() -> None:
    assert not _cocoa_detailedlist.marked(native_image())
    assert not _cocoa_detailedlist.marked(None)


@pytest.mark.parametrize("platform", ["linux", "win32", "emscripten"])
def test_tint_icon_leaves_other_platforms_alone(
    monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    monkeypatch.setattr(sys, "platform", platform)
    image = toga_image()
    native = image._impl.native
    assert detailed_list.tint_icon(image) is image
    assert image._impl.native is native and not _cocoa_detailedlist.marked(native)


def test_tint_icon_on_ios_tints_a_copy_with_the_label_colour(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class UIColor:
        labelColor = "label"
        declared: ClassVar[list[str]] = []

        @classmethod
        def declare_class_property(cls, name: str) -> None:
            cls.declared.append(name)

    libs = types.ModuleType("toga_iOS.libs")
    libs.UIColor = UIColor  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "toga_iOS", types.ModuleType("toga_iOS"))
    monkeypatch.setitem(sys.modules, "toga_iOS.libs", libs)
    monkeypatch.setattr(sys, "platform", "ios")
    native = SimpleNamespace(
        imageWithTintColor=lambda color, renderingMode: ("tinted", color, renderingMode)
    )
    image = SimpleNamespace(_impl=SimpleNamespace(native=native))
    detailed_list.tint_icon(image)  # type: ignore[arg-type]
    assert image._impl.native == ("tinted", "label", 1)
    assert UIColor.declared == ["labelColor"]


def test_tint_icon_on_android_uses_the_activity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from togax_jkingok import _android_tint

    tinted: list[tuple[Any, Any]] = []
    monkeypatch.setattr(sys, "platform", "android")
    monkeypatch.setattr(detailed_list, "_activity", lambda: "activity")
    monkeypatch.setattr(
        _android_tint, "tint_image", lambda image, a: tinted.append((image, a))
    )
    image = toga_image()
    detailed_list.tint_icon(image)
    assert tinted == [(image, "activity")]


@pytest.mark.usefixtures("macos")
def test_the_list_is_registered_with_toga(
    monkeypatch: pytest.MonkeyPatch, factory: Factory
) -> None:
    class ActionsDetailedList:
        pass

    monkeypatch.setattr(
        _cocoa_detailedlist,
        "define",
        lambda: toga.register_impl("DetailedList")(ActionsDetailedList),
    )
    assert detailed_list.use_detailed_list()
    assert factory.registered == {"DetailedList": ActionsDetailedList}


@pytest.mark.usefixtures("macos")
def test_not_once_toga_has_loaded_its_own(
    monkeypatch: pytest.MonkeyPatch, factory: Factory
) -> None:
    """Registering late would only reach later lists, with Toga's warning."""
    monkeypatch.setattr(_cocoa_detailedlist, "define", lambda: pytest.fail())
    factory.DetailedList = object  # type: ignore[attr-defined]
    assert not detailed_list.use_detailed_list()
    assert factory.registered == {}


@pytest.mark.usefixtures("macos")
def test_an_unexpected_toga_is_left_alone(
    monkeypatch: pytest.MonkeyPatch,
    factory: Factory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def missing() -> type:
        raise AttributeError("no TogaDetailedCell")

    monkeypatch.setattr(_cocoa_detailedlist, "define", missing)
    assert not detailed_list.use_detailed_list()
    assert "List icons not tinted" in caplog.text


@pytest.mark.parametrize("platform", ["ios", "android", "linux", "win32"])
def test_only_on_macos(
    monkeypatch: pytest.MonkeyPatch, factory: Factory, platform: str
) -> None:
    monkeypatch.setattr(sys, "platform", platform)
    assert not detailed_list.use_detailed_list()
    assert factory.registered == {}


@pytest.mark.usefixtures("macos")
def test_asking_again_keeps_the_registration(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Registered once per process; asking again doesn't warn."""
    monkeypatch.setattr(detailed_list, "_registered", True)
    assert detailed_list.use_detailed_list()
    assert "not tinted" not in caplog.text


class Table:
    """A UITableView, as far as clear_selection uses it."""

    def __init__(self, selected: Any) -> None:
        self.indexPathForSelectedRow = selected
        self.deselected: list[Any] = []

    def deselectRowAtIndexPath(self, path: Any, animated: bool) -> None:
        self.deselected.append((path, animated))


def a_list(table: Table) -> Any:
    return SimpleNamespace(_impl=SimpleNamespace(native=table))


def test_ios_deselects_the_selected_row(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "ios")
    table = Table(selected="row 3")
    detailed_list.clear_selection(a_list(table))
    assert table.deselected == [("row 3", True)]
    table = Table(selected=None)
    detailed_list.clear_selection(a_list(table))
    assert table.deselected == []


@pytest.mark.parametrize("platform", ["android", "darwin", "linux", "win32"])
def test_other_platforms_keep_their_selection(
    monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    monkeypatch.setattr(sys, "platform", platform)
    table = Table(selected="row 3")
    detailed_list.clear_selection(a_list(table))
    assert table.deselected == []
