"""togax-jkingok: reusable Toga widgets, made for phones first.

It began inside MyPyStub and must stand
alone: only the standard library, Toga and its backends, and the libraries those
backends use (Rubicon, Chaquopy's ``java``, PyGObject's ``gi`` and pythonnet's
``System``) may be imported, never ``mypystub`` (``tests/test_togax_standalone.py``
checks this). Platform code goes inside ``sys.platform`` checks.

Platform support:

- **Primary: iOS and Android.** Every widget does its whole job there.
- **Desktop (macOS, GTK, Windows): working.** Everything has a desktop
  fallback: widgets work, more plainly where a phone-only feature doesn't
  apply (SafeArea is then a plain Box), and services use the desktop's own
  (the clipboard reads and writes the system clipboard; sharing uses macOS's
  share menu, or shows the file in the file manager).
- **Web and Textual: limited or none,** but never broken on import.

Whatever the platform, ``import togax_jkingok`` (and each public module in it)
must succeed, even with no backend's native libraries installed
(``tests/test_togax_platforms.py`` imports it as each platform). A private
module (``_android_insets``, ``_ios_clipboard``, …) holds one platform's native
code, and is imported only on that platform, when it's needed.

Besides widgets, the package wraps platform services an app reaches through
its UI: :mod:`togax_jkingok.clipboard` reads and writes the clipboard, and
:mod:`togax_jkingok.share` hands a file to the share sheet (or, on a desktop
without one, the file manager), :mod:`togax_jkingok.incoming` receives
files, folders and text other apps send (iOS's Share Sheet and Open In).
:mod:`togax_jkingok.back` takes Back the way each
platform has it: Android's system Back, and on iOS a Back button in the
navigation bar.

:mod:`togax_jkingok.detailed_list` makes Toga's DetailedList consistent
across platforms (row actions that don't select, icons tinted like the text,
no stale selection on iOS), and :mod:`togax_jkingok.tabs` keeps iOS tabs laid
out at their size. Each registers its backend class only when asked
(:func:`use_detailed_list`, :func:`use_sized_tabs`).

On iOS, importing the package registers a MainWindow implementation with Toga
that makes the window for the app's scene, so its safe area is right in every
orientation (:mod:`togax_jkingok.scene_window`).
"""

from . import back, clipboard, detailed_list, incoming, share, tabs
from .collapsible import Collapsible
from .detailed_list import use_detailed_list
from .editable_list import EditableList
from .labelled import LabelledActivity, LabelledProgress, LabelledSelection
from .layout import refresh_on_new_width, relayout, relayout_on_resize
from .orientation import OrientationBox
from .safe_area import Insets, SafeArea, SafeColumn
from .scene_window import use_scene_window
from .tabs import use_sized_tabs

# iOS: main windows made from here on are made for the app's scene, so their
# safe area turns with the device (see scene_window)
use_scene_window()

__all__ = [
    "Collapsible",
    "EditableList",
    "Insets",
    "LabelledActivity",
    "LabelledProgress",
    "LabelledSelection",
    "OrientationBox",
    "SafeArea",
    "SafeColumn",
    "back",
    "clipboard",
    "detailed_list",
    "incoming",
    "refresh_on_new_width",
    "relayout",
    "relayout_on_resize",
    "share",
    "tabs",
    "use_detailed_list",
    "use_scene_window",
    "use_sized_tabs",
]
