# togax-jkingok

Toga widgets and platform services that Toga is missing, made for phones first.

It is pure Python: the standard library, Toga, and the libraries Toga's
backends already use (Rubicon on iOS and macOS, Chaquopy's `java` on Android).
It began inside [MyPyStub](https://github.com/jkingok/mypystub) and is used by
it, but any Toga app can use it.

## Platforms

- **Primary: iOS and Android.** Everything does its whole job there.
- **Desktop (macOS, GTK, Windows): working**, more plainly where a phone-only
  feature doesn't apply (SafeArea is then a plain Box).
- **Web and Textual: limited or none**, but `import togax_jkingok` and every
  module in it always succeed.

Requires Toga 0.6.0 or newer.

## What's in it

| Name | What it does |
| --- | --- |
| `SafeArea`, `SafeColumn`, `Insets` | Keep content clear of the notch, home indicator and keyboard |
| `OrientationBox` | Two children: stacked in portrait, side by side in landscape |
| `Collapsible` | A section whose heading is a switch that shows or hides it |
| `EditableList` | A DetailedList with a toolbar to add, edit, delete and reorder |
| `LabelledProgress`, `LabelledActivity`, `LabelledSelection` | A control with a label beside it |
| `relayout`, `relayout_on_resize`, `refresh_on_new_width` | Lay content out again when Toga doesn't |
| `detailed_list` | DetailedList made consistent: a macOS right-click that doesn't select (`use_detailed_list`), icons tinted like the row's text (`tint_icon`), no stale iOS selection (`clear_selection`) |
| `tabs` | iOS tabs laid out again whenever UIKit resizes them, so iPad tabs aren't blank (`use_sized_tabs`) |
| `back` | Back, the way each platform has it: Android's system Back, an iOS bar button |
| `clipboard` | Read and write text and files on the system clipboard |
| `share` | Hand a file to the share sheet, or the nearest thing on a desktop |
| `incoming` | Files, folders and text other apps send this app |

On iOS, importing the package also makes the main window for the app's scene,
so its safe area is right in every orientation (`use_scene_window`).

## Installing

Until there's a PyPI release, depend on a release tag from git, in
`pyproject.toml` (Briefcase `requires`, or `dependencies`):

```toml
"togax-jkingok @ git+https://github.com/jkingok/togax-jkingok@v0.1.0",
```

Releases follow semantic versioning. While the version is 0.x a minor release
may break things, so pin a tag.

### Android

An app receives what other apps share only if it asks to; using the rest of the
package doesn't put it in the share sheet. To ask, call `incoming.prepare()`
before making the `toga.App`, and declare what the app can open in the Android
section of the Briefcase configuration. For an app that opens pictures:

```toml
android_manifest_activity_attrs_extra_content = 'android:launchMode="singleTask"'
android_manifest_activity_extra_content = """
<intent-filter>
    <action android:name="android.intent.action.SEND" />
    <action android:name="android.intent.action.SEND_MULTIPLE" />
    <category android:name="android.intent.category.DEFAULT" />
    <data android:mimeType="image/*" />
</intent-filter>
"""
```

Declare only the types the app can use, as Android offers it for every one of
them: `text/plain` for text, or `*/*` for an app that really takes anything.

`singleTask` gives a share to the app if it's already open. Without it, Android
may start a second copy of the app's activity inside the sharing app.

Sharing a file needs the app to have a documents provider that grants access to
it. The package can't add Java classes to an app by itself, so the app supplies
one (MyPyStub's `AppDocumentsProvider` is an example).

## Apps that run other apps

A launcher and the apps it runs in its own process share this package's state.
Take `back.snapshot()` and `incoming.snapshot()` before running one, and call
what each returns when it ends, so a handler it left behind doesn't keep taking
the launcher's Back or shares.

## Developing

```sh
uv sync
uv run pre-commit install
uv run pytest
```

`uv run ruff check .`, `uv run ruff format --check .` and `uv run pyright` run
the same checks as CI.

## Licence

BSD-3-Clause. See [LICENSE](LICENSE).
