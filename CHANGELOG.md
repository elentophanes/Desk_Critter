# Changelog

All notable changes to Desk Critter. Versions are `major.minor`, and the minor number can go past 9
(3.9, 3.10, 3.11). Releases from v3.2 on are signed: see [Verify your copy](README.md#verify-your-copy) and
[RELEASING.md](RELEASING.md).

## Unreleased

Nothing yet.

## v3.4 (2026-12-26)

### Changed
- Signals are now tracked per source (Claude, scripts). Switching to Claude clears only Claude's own signals; an
  alert or green eyes from a script stay until you hover over the critter or click it.
- An alert from a Claude Code session clears by itself when that session goes on, finishes or closes.
- Working dots: one per source, always in the same place and bigger than before. Claude is on the left (blue), scripts in
  the middle (purple), and the right one is reserved for a 3D printer. Places that aren't busy show a small grey dot.
- An alert now gives every critter red eyes (before, only the ESP32 board).
- An alert stops bouncing after about 30 seconds. The red eyes and alert colours stay until you have seen it.
- A new alert plays its sound again if it comes from another source than the one already showing.
- Contributors now sign the Contributor License Agreement by posting a sentence on their pull request, instead of
  through CLA Assistant. `CLA.md` is now v1.1: only the part on how to sign has changed. The README badge is gone.

### Fixed
- **Check for updates** could fail with "No connection to GitHub" although the connection was fine: an expired certificate
  in the Windows certificate store got in the way. Expired ones are now ignored; GitHub's certificate is still fully
  checked. If that check fails, the message now says so.
- Something that finished during an alert was forgotten. Its green eyes now appear once the alert is cleared.
- An alert no longer wipes green eyes you hadn't seen yet.
- `tools/release.py` (maintainer): after a wrong minisign password, `--reuse-tag` now carries on. It accepts the files of
  the earlier run only if they are exactly what the signed tag gives. It also runs every test in `diag/` first.
- `MAC_TESTING.md` and the README described some older behaviour (three blue dots, a log that keeps growing).

### Added
- Hovering over the critter shows a small bubble with who has finished or needs you, the message and the time.
- Right-click → **What did I miss?**: the last ten messages. Kept in memory only.
- If Claude waves or alerts with the Claude Desktop tool and then finishes, that now counts as one message.
- `critter_signals.py` and `critter_panel.py` (the code for this), `diag/test_signals.py`, `diag/test_core.py`,
  `diag/test_update.py` and `diag/test_release.py`.

## v3.3 (2026-12-26)

### Security
- `tools/critter_run.py`: on Windows, a bare program name such as `git` is now found only on `PATH`, never in
  the current folder, so a `git.bat` inside a downloaded project can't run in place of the real `git`.
  Explicit paths such as `.\build.bat` still work.
- `tools/critter_run.py`: a batch file's path is always quoted, and so are arguments containing brackets, so
  `&`, `(` and `)` there are plain text to `cmd.exe`. Batch file paths containing `%` or `!` are refused.

### Added
- `tools/critter_scad.py`: render OpenSCAD models from the command line: several files or a whole folder,
  several formats, `-D` values, or every parameter set saved in the Customizer. Working dots while it renders,
  then green eyes, or an alert with OpenSCAD's first error. Warnings are counted (`--strict` makes them failures).
- `tools/critter_watch.py`: watches folders and waves when an exported file (STL, 3MF, G-code ...) has been
  written; alerts if it is empty.
- `diag/test_scad.py`: tests for both, no OpenSCAD needed.
- `RELEASING.md`: how releases are made and signed, and how anyone can rebuild a release ZIP from its signed
  tag and compare it.
- `CHANGELOG.md`: this file.
- `.claude/CLAUDE.md`: a note for AI coding sessions opened in this repository: contributors work in their
  own fork.

### Changed
- Release ZIPs hold the repository's exact files, line endings included, whichever computer builds them, so
  a rebuild from the tag matches.
- `tools/release.py` only runs in a clone of the official repository.
- `CONTRIBUTING.md`: explains that development happens in a private repository, how a pull request reaches
  a release, and how contributors are credited.
- README: CLA Assistant badge; links to `RELEASING.md` and `CHANGELOG.md`.

### Fixed
- Only one critter runs at a time. Starting it by hand while the start-with-Windows shortcut was still on its
  way (e.g. on a slow start) gave two, one on top of the other.
- README "Verify your copy" (Windows): the checksum check reported "OK" when a file was missing. It now says
  `NOT OK` unless both checksums exist and match.

## v3.2 (2026-11-04)

### Security
- `~/.desk-critter` is private to you (it holds project names and Claude's messages).
- `desk_critter.log` rotates at 256 KB, keeping one older file, `desk_critter.log.1`.
- Notification databases are always opened read-only, even with `#` or `%` in the path.
- A double-click only starts the Start-menu app named exactly "Claude".
- `critter_run` refuses risky arguments to batch files.
- The update check reads at most 1 MB.
- The log no longer records other programs' window titles; only Claude's taskbar flashes are logged in detail.

### Added
- **Signed releases:** tags are signed, and each release ZIP is listed in `SHA256SUMS`, signed with minisign.
- `tools/install.py` checks the tag's signature before installing, and refuses unsigned tags or tags signed
  by any other key (`--allow-unsigned` installs v3.1 and older).
- `tools/release.py` for the maintainer: checks, signed tag, ZIP, signed `SHA256SUMS`.
- `.github/allowed_signers` and `.github/minisign.pub`: the public keys.
- README "Verify your copy", `SECURITY.md` (private reporting of vulnerabilities and fake copies) and
  `PRIVACY.md` (everything the critter reads, watches, writes, starts and connects to).
- `diag/test_security.py`: tests for the security fixes.

### Changed
- `diag/check.py` also checks the main program files, and that only the Python standard library is used.

## v3.1 (2026-11-03)

### Added
- Right-click → **About Desk Critter…**: version, installed tag, critter, Python / Tk, folder, copyright and
  licence.
- **Check for updates…** (only when you click it) and **Mute sounds**.

### Changed
- The tests are grouped in a **Test ▸** submenu.

## v3.0 (2026-11-03)

- Published as **Desk_Critter**: renamed from an earlier private project, with general-purpose events and the
  PolyForm Noncommercial licence.

## Before v3.0

Developed in a private repository; these tags are not in this repository.

- **v2.9** `tools/critter_run.py`: run any command with working dots, then green eyes (success) or an alert (failure).
- **v2.8** `tools/critter_mcp.py`: Claude Desktop tools so Claude waves after every chat reply.
- **v2.7** `tools/critter_event.py`: wave or alert on demand.
- **v2.6** Every critter has its own alert sound and a quiet "done" sound.
- **v2.5** Critters can have their own alert sound; the cat meows.
- **v2.4** Working dots while a Claude Code session is busy; tested on macOS.
- **v2.3** Claude Code hooks: reacts even while Claude is in front.
- **v2.2** Windows and macOS code separated into `platforms/`; experimental macOS support (released with v2.3).
- **v2.1** Robot and ESP32 board show "done" more clearly.
- **v2.0** Several critters to choose from; one main program for all critters.
- **v1.6** Green eyes when Claude has finished and doesn't need help.
- **v1.5** Remembers where you dragged it.
- **v1.4** Alerts on Claude's Windows notifications.
- **v1.3** Attention alert on taskbar flash.
- **v1.0–v1.2** (not committed) Baseline; front legs wave in front of the body; double-click opens Claude.
