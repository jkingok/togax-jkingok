# Change fragments

Every pull request with a change a user of the package would notice adds one
small file here, named `<PR number>.<type>.md`:

- `123.feature.md`: something new.
- `123.bugfix.md`: something fixed.
- `123.removal.md`: something removed or changed incompatibly.
- `123.misc.md`: nothing a user would see; deleted at release time.

Write one or two plain sentences for someone using the package. At release
time they are folded into `CHANGELOG.md` under the new version, and deleted.
One file per change means branches never edit the same lines.
