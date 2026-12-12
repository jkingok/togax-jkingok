# AGENTS.md

Guidance for coding agents working in this repository. Keep this file short and
current, and agent-agnostic: tool-specific files (such as CLAUDE.md) only point here.

## Project

togax-jkingok (imported as `togax_jkingok`) is a pure-Python Toga extension:
widgets and platform services that Toga is missing, made for phones first. It
began in MyPyStub, which depends on it.

- Primary platforms are iOS and Android; desktop works; web and Textual are
  limited. `import togax_jkingok` and every module must import on every platform
  (`tests/test_togax_platforms.py`).
- Toga 0.6.0 is the minimum. Development uses the fork
  `jkingok/beeware-toga@claude/project-thread-uixfl1` (see `pyproject.toml`).
- **Stay upstreamable to Toga.** Code here may be offered to Toga later, so keep it
  BSD-3-Clause like Toga, and never copy in code under another licence.
- Only general-purpose things related to UI belong here. Nothing may import
  `mypystub` or anything only MyPyStub bundles (`tests/test_togax_standalone.py`).

## Rules

- **Never commit to `main`.** Work on a feature branch and leave merging to the user.
- **This is the private `-internal` repository.** `main` and its release tags are
  mirrored to the public `jkingok/togax-jkingok`, so keep `main` public-safe, and
  never push to the public repository.
- **`main` depends only on public repositories** (`scripts/check_public_deps.py`).
- **No references to private repositories or their issues**, in code, docs or
  commit messages: everything here becomes public. Name MyPyStub, never
  `mypystub-internal`, and don't cite its issue numbers.
- **Versioning:** semantic versioning, bumped by hand in a release PR (`version` in
  `pyproject.toml`, and `CHANGELOG.md`). Tag releases `vX.Y.Z` on `main`.
- **Toga backends:** change one with a subclass decorated
  `@toga.register_impl("Name")`, never by patching `toga_*` modules.
- **Platform code** goes in private `_ios_*`, `_android_*`, `_cocoa_*`, `_gtk_*`,
  `_winforms_*` modules, imported lazily inside `sys.platform` checks. Import
  Objective-C classes from `toga_iOS.libs`; a class it lacks is looked up once,
  in a private module (`tests/test_togax_objc_classes.py`).
- **Only widgets with iOS backends.** Check Toga's iOS backend before using a widget.
- **Log, don't print**, with `logging.getLogger(__name__)`.
- An agent identifies itself in every commit message and PR, with the attribution
  lines its current session provides.

## Standards

- ruff (line length 88), pyright, pytest on Toga's dummy backend. CI runs them on
  Python 3.13 and 3.15 (`.github/workflows/ci.yml`); pre-commit runs them locally.
- Type hints on all functions; docstrings on public modules, classes and functions.
- Add tests before changing logic. A new feature's tests go in a new file.
- Keep files under 1,000 lines.
- A change a user would notice adds a fragment in `changes/` (see its README).

## Commands

- `uv sync`, then `uv run pre-commit install` once per clone (and each cloud session).
- `uv run pytest`, `uv run ruff check .`, `uv run ruff format .`, `uv run pyright`.
- `uv build` makes the sdist and wheel (setuptools backend). Never commit with `--no-verify`.
