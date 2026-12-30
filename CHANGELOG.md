# Changelog

All notable changes, newest first. The version follows semantic versioning:
while it is 0.x, a minor release may break things.

## 0.3.1 (2026-12-30)

- On iOS, a web address copied as a link with no text beside it is now read from
  the clipboard as text.

## 0.3.0 (2026-12-29)

- On Android, `incoming` receives files and text shared from other apps, once
  the app calls `incoming.prepare()` and declares intent filters (see the
  README). `back.snapshot()` and `incoming.snapshot()` let an app that runs
  others get its own handlers back when one ends.
- On iOS, a file shared to the app again keeps its own name. `incoming` now
  deletes the copy iOS leaves in the app's Inbox, which made the next one arrive
  as `tool-2.zip`.

## 0.2.0 (2026-12-16)

- `detailed_list` makes DetailedList consistent across platforms: a macOS
  right-click shows a row's actions without selecting it, `tint_icon` draws
  line-art icons in the row's text colour, and `clear_selection` deselects a
  read row on iOS.
- `tabs.use_sized_tabs` lays iOS tabs out whenever they're resized, so iPad
  tabs aren't blank.

## 0.1.1 (2026-12-12)

- Builds with setuptools, which is pure Python, so Briefcase can build it from
  source for iOS. 0.1.0's uv_build backend couldn't be installed there.

## 0.1.0 (2026-12-12)

- First release as a package of its own, moved from MyPyStub with its history.
