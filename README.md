# Desk_Critter

A little critter that sits on your taskbar (Windows) or above the Dock (macOS) and tells you, at a glance,
when something has **finished** (green eyes and a wave), **needs you** (it bounces and makes its noise),
or is **still working** (bouncing dots).

It was originally built to keep an eye on the Claude apps (Claude Code and Claude Desktop). It now also watches
[Bambu Lab 3D printers](#a-bambu-lab-3d-printer-critter_printerpy) on your own network, and works just as well for
anything else that takes a while: OpenSCAD renders, slicing, Arduino / ESP32 compiles and uploads, test runs, backups,
your own scripts. Pick your critter: **Spider**, **Robot**, **Cat**, **Owl**, **ESP32 board** or
**3D printer**.

Python standard library only: nothing to install except Python itself.

**Latest changes**

- **Choose the critter's size**: 100, 150, 200 or 300 % (v3.6)
- **Your print in its real colour**: the figure in the 3D printer critter takes the colour of the filament in use (v3.6)
- **See whether the printer is connected** in the **Sources** menu, with a quick second attempt if it doesn't answer (v3.6)
- **Watch a Bambu Lab 3D printer**: progress, finished, ready to remove, and an alert when it pauses or fails (v3.5)
- **A sixth critter, the 3D printer**: a little figure grows with your print (v3.5)
- **Choose what the critter listens to** in the **Sources** menu (v3.5)
- **Who wants you?** Hover to see who has finished or needs you; **What did I miss?** shows the last ten messages (v3.4)

All versions: [Versions](#versions). Every detail: [CHANGELOG.md](CHANGELOG.md).

**The only official source is <https://github.com/elentophanes/Desk_Critter>.** Copies anywhere else may
have been changed. From v3.2 every release is signed; see [Verify your copy](#verify-your-copy).
How releases are made, and how to rebuild one yourself: [RELEASING.md](RELEASING.md).
What the critter reads, watches and connects to is listed in [PRIVACY.md](PRIVACY.md).

The code and the documentation was created using AI native coding techniques with the assistance of 
Claude Code. Its part of my project to explore AI coding and generally get back into coding.

Feedback and contributions appreciated. 

In its current incarnation (v3.x) only the Windows version is tested, and the MacOS version is untested,
although the Mac version has been tested in v2.x.

> Desk_Critter is an independent project. It works with products from others, such as the Claude apps, Bambu Lab
> printers, OpenSCAD and Arduino tools, but is not affiliated with, endorsed by or supported by Anthropic, Bambu Lab,
> Arduino, Espressif, OpenSCAD or the maker of any other product it works with. Claude is a trademark of Anthropic.
> All other product names and trademarks belong to their owners.

## What it does

- Sits just above the taskbar clock, on top of other windows, with a transparent background
- Blinks, bobs gently and waves; waves faster when you hover over it
- **Double-click** opens the Claude desktop app (falls back to claude.ai only if the app isn't found)
- **Drag** to move it; it remembers where you put it, also after a restart
  (handy for keeping it clear of the Windows notification pop-up, which covers the corner above the clock)
- **Right-click** for a menu: Open Claude / **Critter ▸** / **Sources ▸** / **Test ▸** (Alert, Done, Working, Printing) / **Mute sounds** /
  Clear alert / Back to corner / **About Desk Critter…** / **Check for updates…** / Quit. **Back to corner** also forgets the remembered position.
  **About** shows the version (and the installed tag), the critter, Python / Tk, the folder it runs from,
  the copyright and the licence: handy when reporting a bug.
  **Mute sounds** (a tick in the menu, remembered) keeps the bounce and the wave but silences every sound.
  **Check for updates…** asks GitHub for the newest version tag and offers to open the project page if there
  is a newer one. It only goes online when you click it, and sends nothing but the request itself.
- **Choose what it listens to** from the right-click **Sources** menu; it is remembered.
  **3D printer** and **Exports** (a folder where OpenSCAD or your slicer saves files) run in the background, without a window, and
  stop when the critter stops. Your own scripts are always heard.
- **Choose your critter** from the right-click **Critter** menu. It switches straight away and is remembered.
- **Choose its size** with **Critter ▸ Size**: 100, 150, 200 or 300 %, for example to follow a 3D print from across the room.
  It changes straight away, stays standing where it was, and is remembered, also when you choose another critter.
- **Attention alert:** when something needs you, the critter gets red eyes, switches to its alert colours, bounces,
  waves fast and plays its own alert sound (meow, "whoo … whooo", beep-boop, buzzer or boing). After about 30 seconds
  it calms down: the bouncing stops, the red eyes and colours stay until you have seen it.
- **Done (green eyes):** when something has finished and doesn't need you, the critter's eyes turn green
  (the robot and ESP32 board light up green too), it gives a happy wave and plays a quiet "done" sound.
  No bounce, no colour change.
- **Working dots:** a bouncing dot above the critter for each source that is busy, always in the same place: Claude on
  the left (blue), your commands and scripts in the middle (purple). A 3D printer's is on the right (teal).
  Places that aren't busy show a small grey dot; when nothing is busy there are no dots.
- **Nothing gets lost:** Claude and your scripts are tracked separately. If something finishes during an alert, the
  green eyes wait and appear after it.
- **Who was it?** Hover over the critter: a small bubble shows who has finished or needs you, with the message and the
  time. That also clears it. Right-click → **What did I miss?** shows the last ten messages again,
  with at least the last three of each source.
- Hover over the critter or click it to clear what it shows. Switching to Claude clears Claude's own signals; a
  script's alert or green eyes stay until you hover or click.

How the critter finds out (more in the sections below):

| Signal | Alert | Done | Working dots |
|---|---|---|---|
| Any command: `py tools\critter_run.py <command>` | if it fails | if it succeeds | yes |
| OpenSCAD renders: `py tools\critter_scad.py part.scad` | if a render fails | when all are rendered | yes |
| Exports landing in a folder: `py tools\critter_watch.py <folder>` | if the file is empty | yes | – |
| A Bambu Lab 3D printer: `py tools\critter_printer.py` | if it pauses or fails | yes | yes |
| Your own scripts: `py tools\critter_event.py help` / `done` | yes | yes | – |
| Claude Code hooks | yes | yes | yes |
| Claude Desktop tool in normal chats (`tools/critter_mcp.py`) | yes | yes | – |
| Claude's Windows / macOS notifications | yes | yes, if Claude sends one (chats usually don't) | – |

## The critters

| Critter | Waves | Done (green eyes) | Alert |
|---|---|---|---|
| Spider | two front legs | green eyes, three soft taps | red-orange, yellow spots, cartoon **boing** (or a skitter of tiny feet) |
| Robot | right arm | green eyes, face screen tints green, antenna and chest lights pulse green (blue when idle), happy "bee-doo!" | red-orange, antenna light turns yellow, **beep-boop** warble |
| Cat | right paw, swishes tail | green eyes, a short **purr** | red-orange, tail swishes fast, **meows** |
| Owl | flaps both wings | green eyes, one soft "whoo" | red-orange, **"whoo ... whooo"** |
| ESP32 board | two jumper-wire arms | LED eyes pulse green with a glow, antenna trace and header pins turn green, two-tone "OK" chirp | board turns red-orange, LEDs red, piezo **bip-bip-biiip** |
| 3D printer | right arm | green eyes, three rising motor notes; the window and power light pulse green only when a print has finished | red-orange, motors sing **da-da-daaah** |

The 3D printer also shows your print, if `critter_printer.py` is [watching your printer](#a-bambu-lab-3d-printer-critter_printerpy):
the bed glows while it heats and stays orange while it is hot (from 40 °C, also after the print; grey means that it is no longer hot to touch), the figure behind the window grows with the layers, and it gets a face when the print has finished.
The figure has the colour of the filament in use, with a light edge if it would otherwise be hard to see. With several colours, all of it
takes the current one. It is purple if the printer doesn't know the colour: for example a spool without an RFID tag whose type and colour you
haven't set on the printer or in Bambu Studio.
Once you have seen that (hover or click), the window is empty until the next print.
At the bottom of the **Critter ▸** menu you choose how it prints: the bed moves down (CoreXY printers such as the P1S and X1) or the
head moves up (such as the A1).
**Test ▸ Printing** shows all of that in 15 seconds, without a printer.

Sounds: each critter plays its own alert sound instead of the Windows chime, and a quieter sound when
something has finished. Don't want the "done" sounds? Set `CRITTER_DONE_SOUNDS = False` near the top of
`desk_critter.pyw`. To change or replace a sound, see [Changing the sounds](#changing-the-sounds).

Run `py tools\preview_critters.py` to draw them all into `critters_preview.svg` (open it in a browser).

## Install

### 1. Prerequisites

- **Windows 10 or 11**
- **Python 3** from [python.org](https://www.python.org/downloads/). During setup, tick **"Add python.exe to PATH"**.
  Tkinter (used for drawing) is included by default. Check in PowerShell:
  ```powershell
  py --version
  ```
- **Claude desktop app**, with Windows notifications for Claude switched on
  (Settings → System → Notifications → Claude). The alert relies on these notifications.

No other packages are needed; the critter uses only the Python standard library.

### 2. Get the code

**Option A, with git** (recommended, makes updating easy):
```powershell
cd "$HOME\Documents"            # or wherever you keep your projects
git clone https://github.com/elentophanes/Desk_Critter.git
cd Desk_Critter
```

**Option B, without git:** download the ZIP of a release from the
[Releases page](https://github.com/elentophanes/Desk_Critter/releases), together with `SHA256SUMS` and
`SHA256SUMS.minisig`, check it (see [Verify your copy](#verify-your-copy)), then extract it to a folder of
your choice. The green **Code → Download ZIP** button gives the latest unreleased code, which isn't signed.

### 3. Run it

```powershell
pyw .\desk_critter.pyw
```

Or double-click `desk_critter.pyw` in File Explorer. `pyw` runs it without a console window.
The critter appears just above the clock.

Start with a particular critter, or list them:
```powershell
pyw .\desk_critter.pyw --critter robot      # spider, robot, cat, owl, esp32, printer
py  .\desk_critter.pyw --list
```

Check that it works: right-click the critter → **Test ▸ Alert**. It should bounce, change colour and play its alert sound.

To stop it: right-click → **Quit**.

### 4. Install it outside the repo and start it with Windows (recommended)

Running the critter straight from the repo folder means it changes whenever the repo does.
`tools\install.py` copies a tagged version to its own folder instead:

```powershell
py tools\install.py --startup
```

This installs the newest version tag into `%USERPROFILE%\Tools\Desk_Critter` and creates a
**Desk Critter** shortcut in your Startup folder, so it starts each time you sign in.
Add a tag to pick a version (`py tools\install.py v3.6`) or `--dest D:\Somewhere` for another folder.

Before copying anything, `install.py` checks that the tag is signed by the maintainer's key and refuses it
otherwise (see [Verify your copy](#verify-your-copy)). Tags before v3.2 aren't signed; to install one, add
`--allow-unsigned`, and only for a copy cloned from the official repository.

To update later: quit the critter, run `py tools\install.py`, start the critter again. Program files are
overwritten; your settings and log in that folder are kept, and nothing is deleted.
Only one critter runs at a time: if one is already running, starting another does nothing.

To stop it starting with Windows, remove the shortcut from the Startup folder (`Win+R`, `shell:startup`).

> **Keep the install folder private.** The critter runs every `.py` file in its `critters\` folder,
> and with `--startup` it does so at every sign-in. Install only into a folder that only you can
> write to (the default, in your user profile, is fine); not into a shared or network folder.

### 4b. Start it with Windows by hand (alternative)

1. Press `Win+R`, type `shell:startup`, press Enter. A folder opens.
2. In another File Explorer window, right-click `desk_critter.pyw` → **Show more options → Create shortcut**.
3. Move the new shortcut into the Startup folder.

The critter now starts each time you sign in. To stop that, remove the shortcut from the Startup folder.

### 5. Optional: connect a 3D printer

Only if you have a Bambu Lab printer and want the critter to watch it: see
[A Bambu Lab 3D printer](#a-bambu-lab-3d-printer-critter_printerpy). Without one, skip this step: everything else works the same,
and the critter doesn't look for a printer.

## Verify your copy

The only official source of Desk Critter is **<https://github.com/elentophanes/Desk_Critter>**.
Copies from anywhere else (other accounts, forks, file-sharing sites, re-uploads) may have been changed.
Desk Critter can start with Windows and run on every Claude Code event, so a tampered copy would run on
your computer all the time. Checking takes a minute.

From **v3.2** on, every release is signed twice:

| What | Signed with | Maintainer's key |
|---|---|---|
| Each version tag (`v3.2`, ...) | SSH signing key | fingerprint `SHA256:VUgJ7a7SdifPhPjMgiIiQRGQhg7NM+xTNrEQUHKVDtw` |
| `SHA256SUMS` of each release ZIP | minisign | `RWTM6pijKLU/GohkVvpcjRJVNVfF11xmboP51RVPN2KNBWw1AZHBbgOY` |

Copies of both keys are in `.github/allowed_signers` and `.github/minisign.pub`. A tampered copy could
replace those files too, so always compare with a source the tamperer can't change:

- the SSH key on GitHub: <https://api.github.com/users/elentophanes/ssh_signing_keys> must list
  `ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBM8KXtZ55oM88218W00D7X/YvrYuLh2lh/NPGNYjsAh`
- this README **on github.com**, not the one in your download

### If you cloned with git

`tools\install.py` checks the tag for you and refuses it if the signature is wrong. To check by hand
(PowerShell; on macOS the same commands work in Terminal):

```powershell
cd "$HOME\Documents\Desk_Critter"   # your repo folder
git remote -v                        # must show https://github.com/elentophanes/Desk_Critter.git
git fetch --tags
git -c gpg.ssh.allowedSignersFile=.github/allowed_signers -c gpg.ssh.program=ssh-keygen verify-tag v3.6
```

Good result (the fingerprint must be exactly the one in the table above):
```text
Good "git" signature for 14372117+elentophanes@users.noreply.github.com with ED25519 key SHA256:VUgJ7a7SdifPhPjMgiIiQRGQhg7NM+xTNrEQUHKVDtw
```

Anything else (`No principal matched`, `no signature found`, another fingerprint) means the tag is not
the maintainer's. Don't run or install it; please report it (see [SECURITY.md](SECURITY.md)).

### If you downloaded a ZIP

Download all three files for the version from the
[Releases page](https://github.com/elentophanes/Desk_Critter/releases): `Desk_Critter-v3.6.zip`,
`SHA256SUMS` and `SHA256SUMS.minisig`. Then check the signature first, then the ZIP.

**Windows** (PowerShell, in the folder with the three files). Install minisign once with
`winget install jedisct1.minisign`, then reopen PowerShell.

```powershell
# 1. Is SHA256SUMS signed by the maintainer?
minisign -Vm SHA256SUMS -P RWTM6pijKLU/GohkVvpcjRJVNVfF11xmboP51RVPN2KNBWw1AZHBbgOY

# 2. Does the ZIP match SHA256SUMS?
$want = (Get-Content SHA256SUMS -Raw).Split(' ')[0]
$have = (Get-FileHash Desk_Critter-v3.6.zip -Algorithm SHA256).Hash
if ($want -and $have -and ($have -eq $want)) { "OK: the ZIP matches" } else { "NOT OK: file missing or checksum different - don't use this ZIP" }
```

**macOS** (Terminal, in the folder with the three files). Install minisign once with `brew install minisign`.

```bash
minisign -Vm SHA256SUMS -P RWTM6pijKLU/GohkVvpcjRJVNVfF11xmboP51RVPN2KNBWw1AZHBbgOY
shasum -a 256 -c SHA256SUMS          # Linux: sha256sum -c SHA256SUMS
```

Good results: `Signature and comment signature verified` with `Trusted comment: Desk Critter v3.6 SHA256SUMS`,
then `OK: the ZIP matches` (Windows) or `Desk_Critter-v3.6.zip: OK` (macOS).
If either check fails, or a command says it can't find a file, don't unpack the ZIP; download it again from the Releases page, and if it still
fails, please report it (see [SECURITY.md](SECURITY.md)).

### Rebuild it yourself (optional)

Each release ZIP is made from its signed tag, so anyone with Git can make it again and compare, without relying on
the minisign signature: see [RELEASING.md](RELEASING.md#rebuild-a-release-zip-yourself).

### Older versions

v3.1 and earlier aren't signed, so they can't be checked this way. Use v3.2 or later; if you need an older
one, install it from a clone of the official repository with `py tools\install.py v3.1 --allow-unsigned`.

## Trigger while Claude is in front (Claude Code hooks)

Windows notifications from Claude only appear when Claude is **not** the window in front, so on
notifications alone the critter stays quiet while you are looking at Claude. Claude Code can instead
tell the critter directly, through "hooks": small commands it runs when it finishes a turn (**Stop**)
and when it needs you (**Notification**). This works whatever window is in front. It covers
Claude Code sessions (including the Code tab of the desktop app), not ordinary chats.

Add this to `%USERPROFILE%\.claude\settings.json` (merge it with what is already there; adjust the
path if the critter is installed somewhere else):

```json
"hooks": {
  "UserPromptSubmit": [
    { "hooks": [ { "type": "command", "async": true,
                   "command": "pythonw \"C:/Users/<you>/Tools/Desk_Critter/critter_hook.py\" busy" } ] }
  ],
  "PostToolUse": [
    { "hooks": [ { "type": "command", "async": true,
                   "command": "pythonw \"C:/Users/<you>/Tools/Desk_Critter/critter_hook.py\" tick" } ] }
  ],
  "Notification": [
    { "hooks": [ { "type": "command",
                   "command": "pythonw \"C:/Users/<you>/Tools/Desk_Critter/critter_hook.py\" help" } ] }
  ],
  "Stop": [
    { "hooks": [ { "type": "command",
                   "command": "pythonw \"C:/Users/<you>/Tools/Desk_Critter/critter_hook.py\" done" } ] }
  ],
  "SessionEnd": [
    { "hooks": [ { "type": "command",
                   "command": "pythonw \"C:/Users/<you>/Tools/Desk_Critter/critter_hook.py\" end" } ] }
  ]
}
```

On a Mac the file is `~/.claude/settings.json` and each command is
`python3 "/full/path/to/critter_hook.py" <kind>`; see step 6 of [MAC_TESTING.md](MAC_TESTING.md).

**Working dots:** the first, second and last entries are what show the bouncing
blue dot above the critter while a Claude Code session is busy. A prompt starts it (`busy`), each
finished tool call keeps it alive (`tick`), and it ends when the turn finishes, Claude needs you, or
the session closes. If a session dies without saying so, the dots stop after `WORKING_TIMEOUT`
(in `critter_signals.py`: 10 minutes without any event). Several sessions are tracked separately; the dots show while any of
them is working. `"async": true` makes those two hooks run in the background so they never slow
Claude down. Leave these three entries out if you only want "finished" and "needs you".

How it works: `critter_hook.py` appends one line to `%USERPROFILE%\.desk-critter\events.log`;
the critter watches that file (`WATCH_EVENTS`). The log shows `event (help|done|busy|end): ...`.
The hook prints nothing and always succeeds, so it cannot hold Claude up.

When Claude signals something while it is already in front, the critter keeps it up for
`FRONT_HOLD_SECONDS` (10 s) before clearing; hover or click clears at once. When Claude is not in
front, it stays until you switch to Claude. An alert from a Claude Code session also clears by itself when
that session goes on, finishes or closes.

To remove it, delete the entries from `settings.json`.

## Wave or alert on demand (your own scripts)

`tools/critter_event.py` tells the running critter directly. Put it at the end of a script, a batch file,
a scheduled task, or anything else that can run a command:

```
py tools\critter_event.py done                 green eyes and a happy wave
py tools\critter_event.py help                 alert: red eyes, bounce, alert colours, sound
py tools\critter_event.py done "Report ready"  with your own text (shown when you hover over the critter)
```
On a Mac use `python3 tools/critter_event.py done`. It works from the repo or from the installed copy
(`%USERPROFILE%\Tools\Desk_Critter\tools\critter_event.py`); the critter must be running.

It appends one line to `%USERPROFILE%\.desk-critter\events.log`, the same file the Claude Code hooks use;
the critter reacts within half a second and logs `event (done): <text>`.
To run a command *and* see the working dots while it runs, use `critter_run.py` (next section).

## Any long command: renders, compiles, uploads (`critter_run.py`)

Put `py tools\critter_run.py` in front of any command. The critter shows its purple working dot while the command
runs, then green eyes and a wave if it succeeded, or the alert if it failed:

```powershell
py tools\critter_run.py openscad -o part.stl part.scad      # for OpenSCAD, critter_scad.py (below) does more
py tools\critter_run.py --name "ESP32 upload" arduino-cli upload -p COM5 --fqbn esp32:esp32:esp32 sketch
```

| The command… | The critter | Its log says |
|---|---|---|
| succeeds (exit code 0) | green eyes, wave, quiet done sound | `openscad finished (2 min 13 s)` |
| fails (any other exit code) | alert | `openscad failed (exit 1, 4 s)` |
| can't be found | alert | `openscad: command not found (openscad)` |
| is stopped with Ctrl+C | dots stop, no alert | `openscad interrupted` |

- The command's output appears as usual, and `critter_run` returns the command's exit code, so it works in scripts.
- `--name "text"` names the job (default: the program's name). Use `--` before a command that itself starts with `--`.
- Long jobs are fine: it tells the critter "still working" every minute.
- It runs programs, not PowerShell commands. For those, wrap them: `py tools\critter_run.py pwsh -c "Copy-Item ..."`.
- Like PowerShell, it looks for a program by name on your PATH only, never in the current folder, so a `git.bat`
  inside a downloaded project can't stand in for the real `git`. To run a program from the current folder, say so:
  `py tools\critter_run.py .\build.bat`.
- Batch files (`.bat`, `.cmd`) are refused if an argument contains `& | < > ^ % ! "`: cmd.exe would treat
  those as commands, and they can't be quoted safely. Run such a call with `cmd /c` yourself if you mean it.
  Arguments with brackets, like `part (2).stl`, are fine: they are quoted. A batch file whose own path contains
  `%` or `!` is refused.
- From the installed copy: `py C:\Users\<you>\Tools\Desk_Critter\tools\critter_run.py ...`. On a Mac use `python3 tools/critter_run.py ...`.

## OpenSCAD: renders and exports (`critter_scad.py`, `critter_watch.py`)

Two helpers for OpenSCAD. Use either or both.

### Render from the command line: `critter_scad.py`

Like `critter_run.py`, but it knows OpenSCAD: it finds it, names the output for you, renders several files
(or every parameter set from the Customizer) in one go, and checks the result properly.

```powershell
py tools\critter_scad.py part.scad                       # part.stl next to part.scad
py tools\critter_scad.py *.scad -f 3mf                   # every .scad in the folder, as 3MF
py tools\critter_scad.py lid.scad box.scad -f stl,png    # each as STL and as a PNG picture
py tools\critter_scad.py models -o exports               # every .scad in models\, results in exports\
py tools\critter_scad.py tag.scad -D "name=\"Anna\"" -o anna.stl   # set variables; one render: -o is the file
py tools\critter_scad.py tag.scad --sets tag.json        # every parameter set saved in the Customizer
py tools\critter_scad.py tag.scad --sets tag.json --set Small --set Large   # only those sets
py tools\critter_scad.py box.scad -- --backend=manifold  # anything after -- goes to OpenSCAD as is
py tools\critter_scad.py *.scad --dry-run                # only show the commands it would run
```

| What happens | The critter | Its log says |
|---|---|---|
| while rendering | working dots | `event (busy): openscad: rendering 3 files` |
| all rendered | green eyes, wave, quiet done sound | `openscad: 3 files rendered (2 min 13 s), 1 warning` |
| any failed | alert | `openscad: lid.stl failed: Parser error: syntax error in file lid.scad, line 3 (1 of 3 failed; 2 min 13 s)` |
| OpenSCAD not found | alert | `openscad: not found` |
| Ctrl+C | dots stop, no alert | `openscad interrupted` |

| Option | Meaning |
|---|---|
| `-f LIST` | output type(s), comma-separated: `stl` (default), `3mf`, `png`, `svg`, `dxf`, `off`, `amf`, `obj` … |
| `-o PATH` | a folder for the results (made if needed); for a single render it can be the file itself |
| `-D NAME=VALUE` | set a variable for every render (repeatable; strings need quotes inside: `-D "name=\"Anna\""`) |
| `--sets FILE.json` | the parameter file the Customizer saves next to the model: one render per set, named `<model>_<set>.<ext>` |
| `--set NAME` | only that parameter set (repeatable) |
| `--strict` | count warnings as failures |
| `--openscad PATH` | OpenSCAD's location, if it isn't found automatically |
| `--dry-run` | print the OpenSCAD commands, render nothing |
| `-- ...` | pass the rest to OpenSCAD unchanged |

- **A render counts as failed** if OpenSCAD exits with an error, prints an `ERROR:` line (e.g. a failed
  `assert`), or doesn't write the output file (e.g. the model is empty). An empty output file also counts.
- **Warnings** count as success, and their number is shown. Add `--strict` to make them failures.
- **Two renders that would write the same file** are refused before anything starts, e.g. parameter sets named
  `A B` and `A/B` (both become `A_B`), or two `part.scad` from different folders with one `-o` folder.
- All renders run even if one fails; the summary lists the failures. Exit code: 0 all rendered, 1 some failed,
  2 bad arguments, 127 OpenSCAD not found, 130 Ctrl+C, so it works in scripts.
- **Finding OpenSCAD:** `--openscad "C:\path\openscad.com"`, else the `OPENSCAD` environment variable,
  else `openscad` on your PATH (like `critter_run`, never the current folder), else the usual install folders
  (`C:\Program Files\OpenSCAD\`, also the Nightly; `/Applications/OpenSCAD.app` on a Mac). On Windows it
  prefers `openscad.com`, the console version, so OpenSCAD's messages appear in your terminal.
- **Files:** a folder means every `.scad` directly in it; wildcards work in cmd.exe and PowerShell too.
  Name only your top-level files: library files that are just `use <...>`d would be rendered as well.
- From the installed copy: `py C:\Users\<you>\Tools\Desk_Critter\tools\critter_scad.py ...`. On a Mac use `python3`.

### Wave when an export lands: `critter_watch.py`

For when you work in the OpenSCAD window: press F6, then F7 (Export as STL), and get on with something
else. `critter_watch.py` watches your project folders and waves as soon as the exported file has been
written. It also works for anything else that writes files, such as your slicer's G-code.

```powershell
py tools\critter_watch.py                                 # watch the current folder
py tools\critter_watch.py C:\3D\parts C:\3D\exports       # watch these folders
py tools\critter_watch.py C:\3D -r                        # ... and every folder inside
py tools\critter_watch.py C:\3D -r --ext stl,3mf,gcode,bgcode   # also slicer output
pyw tools\critter_watch.py C:\3D -r                       # no console window
```

| A watched file… | The critter | Its log says |
|---|---|---|
| is written and stops changing | green eyes, wave | `export: part.stl (1.4 MB)` |
| several at once | one wave | `export: 3 files (lid.stl, box.stl, base.stl)` |
| is empty (0 bytes) | alert | `export: part.stl is empty` |

- It counts a file once it has stayed unchanged for 2 seconds (`--settle`), so a big export gives one
  wave at the end, not one per chunk. Files already there when it starts don't count; re-exporting over
  one does.
- Default file types: `stl, 3mf, amf, off, obj`. `--ext` replaces the list. Hidden folders and files
  starting with `.` or `~` are skipped.
- It only looks at file names, sizes and times, once a second (`--interval`); it never opens the files.
  Stop it with Ctrl+C (with `pyw`, end it in Task Manager: it shows as `pythonw.exe`).
- Start it with Windows: make a shortcut in your Startup folder (`Win+R`, `shell:startup`) with the target
  `pyw C:\Users\<you>\Tools\Desk_Critter\tools\critter_watch.py C:\3D -r`.
- The OpenSCAD window shows no "working" state, so there are no working dots while F6 renders; for dots,
  render with `critter_scad.py`.

## A Bambu Lab 3D printer (`critter_printer.py`)

**This is optional.** Installing the critter doesn't set up a printer, and without one nothing else changes. You can choose the
3D printer critter without a printer too: its window then stays empty.

The critter can watch a printer on your own network: a teal dot while it prints, green eyes when the print has finished, and an
alert when it pauses or fails, with the reason if the printer gives one. When the bed has cooled down to below 35 °C after a finished print, it tells you
that the print is ready to remove (green eyes and the sound again).
If you cancel a print yourself, the dot just goes away.

**Set the printer up once.** You need three things, which the printer shows in its own settings menu (where exactly differs per model):

| What | Where to look |
|---|---|
| IP address, such as `192.168.1.50` | The printer's network (WLAN) settings |
| Access code | The same place, near the address |
| Serial number | The printer's device information |

Then run this in the critter's folder (`cd "$HOME\Tools\Desk_Critter"` if you used `install.py`), with the printer switched on:

```powershell
py tools\critter_setup.py printer
```

It asks for the three, connects to the printer to check them, and only stores them if that works. The access code goes into Windows
Credential Manager or the macOS Keychain, never into a file.

Then right-click the critter → **Sources ▸ 3D printer**. That's all: from then on it starts and stops with the critter.

You can also run it yourself, to see the printer's status:

```powershell
py tools\critter_printer.py             # also shows the status, until you press Ctrl+C
py tools\critter_printer.py --quiet     # only tells the critter
pyw tools\critter_printer.py            # no console window (stop it in Task Manager)
```

- To check the connection later: `py tools\critter_setup.py test printer`. To forget the printer: `py tools\critter_setup.py remove printer`.
- If the critter can't find the printer any more, its address may have changed. Look it up and run the setup again; to prevent it,
  give the printer a fixed address in your router.
- If you choose **Sources ▸ 3D printer** before the setup, it switches itself off again and shows you the command to run.
- It only reads. It can't start, pause, stop or change anything on the printer.
- It has to be running to notice something. If a print finishes during a lost connection, you hear about it on reconnecting.
- A lost connection isn't an alert: the printer may simply be off. The **Sources** menu then says **3D printer (not connected)**,
  and the dot goes away after 10 minutes.
- **No answer, although the printer is on?** Too many programs may be connected to it. Close extra Bambu Studio windows, then
  switch **Sources ▸ 3D printer** off and on: that tries again at once. By itself, the critter tries once more after 5 seconds, and
  then waits 1 to 10 minutes between attempts.
- Only one runs at a time. If you run it yourself, the critter's own one waits until yours has stopped.
- Tested with a P1S on Windows. Other models may report some things differently.

## Let Claude wave after every chat reply (Claude Desktop tool)

`tools/critter_mcp.py` gives Claude Desktop two small tools, **wave** and **alert**, which do exactly what
`critter_event.py done` / `help` do and nothing else. With one line in your preferences, Claude calls
`wave` at the end of every reply, or `alert` when it needs you. (It is an *MCP server*: the plug-in format
Claude Desktop uses for tools. It runs in the background; no window.)

**1. Check it works on its own** (with the critter running):
```
py C:\Users\<you>\Tools\Desk_Critter\tools\critter_mcp.py --selftest
```
It prints three answers and the critter waves.

**2. Tell Claude Desktop about it.** In Claude Desktop: **Settings → Developer → Edit Config**. This opens
the folder with `claude_desktop_config.json`; open that file in Notepad. If it is empty or has no `"mcpServers"`, make it:
```json
{
  "mcpServers": {
    "desk-critter": {
      "command": "py",
      "args": ["C:\\Users\\<you>\\Tools\\Desk_Critter\\tools\\critter_mcp.py"]
    }
  }
}
```
If it already has `"mcpServers": { ... }`, add just the `"desk-critter": { ... }` entry inside it, with a comma
between it and the entry before it. In JSON every `\` in a path is written `\\`. Keep any other settings in the file as they are.

**3. Restart Claude Desktop** completely: right-click its icon in the taskbar tray → Quit, then start it again.
In **Settings → Developer** "desk-critter" should show as *running*.

**4. Tell Claude to use it, in every chat.** In **Settings → Profile**, add to your personal preferences:
> Desktop critter: as the very last step of every reply, call the desk-critter `wave` tool. If you need my
> input, a decision or an approval before you can continue, call `alert` instead. Don't mention these calls.

The first time Claude calls it, Claude Desktop asks for permission: choose **Always allow**. That is safe
here: the tools can only make the critter wave or alert.

Notes: Claude follows this instruction nearly always, but it is an instruction, not a hard hook like Claude Code's.
The wave comes as Claude's last step, so it can appear a moment before the reply has finished showing.
If Settings → Developer shows an error, try the full path to Python instead of `py`
(find it with `py -c "import sys; print(sys.executable)"`).

## macOS

The Mac version was tested on a real Mac up to v2.4. Versions 3.0 to 3.6 have not been retested on a Mac yet, so treat them as untested there, and please report anything that doesn't work.

### Prerequisites

- **Python 3.13** (or earlier) from [python.org](https://www.python.org/downloads/macos/). **Important:** do **not** use Python 3.14+, which bundles Tk 9.0; Tk 9.0 fails to make the window transparent. Python 3.13 and earlier bundle Tk 8.6, which works correctly.
  
  Verify after install (quit and reopen Terminal):
  ```bash
  python3.13 --version
  ```
  
  Check which Tk you have:
  ```bash
  python3.13 -c "import tkinter; r=tkinter.Tk(); print(r.tk.call('info','patchlevel'))"
  ```
  You want `8.6.x`, not `9.x.x`.

- **Claude desktop app**, with notifications allowed (System Settings → Notifications → Claude).

### Get the code

With git (recommended, makes updating easy):
```bash
cd ~/Documents
git clone https://github.com/elentophanes/Desk_Critter.git
cd Desk_Critter
```
Or download a release ZIP with `SHA256SUMS` and `SHA256SUMS.minisig` from the
[Releases page](https://github.com/elentophanes/Desk_Critter/releases), check it
(see [Verify your copy](#verify-your-copy)), unpack it, and `cd` into the unpacked folder,
e.g. `cd ~/Downloads/Desk_Critter-v3.6`. GitHub Desktop works too.

### Run it

```bash
python3.13 desk_critter.pyw
```

The spider appears bottom-right, above the Dock. Right-click (or Control-click) for the menu.

Try **Test ▸ Alert** (bounces, turns red-orange, plays a sound) and **Test ▸ Done** (eyes turn green).
Stop it with **Quit** in the menu, or Ctrl+C in Terminal.

Choose a different critter from the right-click **Critter** menu; it's remembered.

### Full Disk Access (for notifications)

The critter watches macOS' notification store. macOS requires permission:

1. Open **System Settings → Privacy & Security → Full Disk Access**.
2. Click the **+** button and add **Terminal** (or whichever app you use to run the critter).
3. Quit that app completely and reopen it.
4. Run the critter again.

This is a one-time setup; it persists across restarts.

> **What this grants.** Full Disk Access applies to the *whole app*, not just the critter: every
> script and command you run from that Terminal (or that Python) can then read all your files,
> mail and messages. If that's too much, either skip this step (the Claude Code hooks and the
> Claude Desktop tool still work without it; set `WATCH_NOTIFICATIONS = False` in `desk_critter.pyw`),
> or give Full Disk Access to a separate Terminal profile/app you use only for the critter.

### Claude Code hooks (like Windows)

To make the critter react while Claude Code is running, even when Claude is in front, add this to `~/.claude/settings.json`:

```json
"hooks": {
  "UserPromptSubmit": [
    { "hooks": [ { "type": "command", "async": true,
                   "command": "python3.13 \"/full/path/to/critter_hook.py\" busy" } ] }
  ],
  "PostToolUse": [
    { "hooks": [ { "type": "command", "async": true,
                   "command": "python3.13 \"/full/path/to/critter_hook.py\" tick" } ] }
  ],
  "Notification": [
    { "hooks": [ { "type": "command",
                   "command": "python3.13 \"/full/path/to/critter_hook.py\" help" } ] }
  ],
  "Stop": [
    { "hooks": [ { "type": "command",
                   "command": "python3.13 \"/full/path/to/critter_hook.py\" done" } ] }
  ],
  "SessionEnd": [
    { "hooks": [ { "type": "command",
                   "command": "python3.13 \"/full/path/to/critter_hook.py\" end" } ] }
  ]
}
```

Replace `/full/path/to` with the actual folder (get it with `pwd` in Terminal).

This shows a bouncing blue dot above the critter while a Claude Code session is working, and green eyes when finished.

### Differences from Windows

- No taskbar-flash backup; notifications are the only trigger.
- The Dock height is a guess, so drag the critter where you want it; it remembers the position after a restart.
- A critter left on a second display returns to the corner after a restart.
- Python shows its own icon in the Dock while the critter runs.
- Use `python3.13` instead of `py` or `python3` to avoid Tk 9.0 issues.

## Updating

Your everyday critter is the **installed copy** (step 4 above), so `git pull` alone does not change it.

1. Get the latest code and tags:
   ```powershell
   cd "$HOME\Documents\Desk_Critter"     # your repo folder
   git checkout main
   git pull
   ```
2. Quit the critter (right-click → **Quit**), install the newest tag, start it again:
   ```powershell
   py tools\install.py
   Start-Process "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\Desk Critter.lnk"
   ```
   `install.py` with no tag installs the newest version tag, after checking its signature
   (`signature OK: ...`). Settings and log are kept; nothing is deleted.
3. If the new version changed `tools/critter_mcp.py`, restart Claude Desktop too (tray icon → Quit, start it again),
   because it keeps the old copy of the wave/alert tool running.

If you run the critter straight from the repo instead, `git pull` and a restart of the critter is enough.

## Going back to a baseline version

Each stable version is a git tag (see **Versions** below). To put an older version in your everyday
installed copy, quit the critter and install that tag, then start it again:

```powershell
py tools\install.py v3.2     # install version 3.2
py tools\install.py          # later: back to the newest version
py tools\install.py v3.1 --allow-unsigned    # tags before v3.2 aren't signed
```

Files that only exist in newer versions stay in the folder (the installer never deletes anything), which is harmless.
Desk_Critter's tags start at v3.0; the versions before it were developed privately (see **Versions**).

## Adding your own critter

1. Copy a file in `critters/`, e.g. `critters\robot.py` → `critters\frog.py`.
2. Change `NAME`, `ORDER`, the `COLOURS` (a `normal` and an `alert` set with the same keys) and the drawing in `draw()`.
3. Check it: `py tools\preview_critters.py preview.svg frog`, then open `preview.svg` in a browser.
4. Optional: give it its own sounds. Put short `.wav` files next to it and add
   `SOUND = "frog.wav"` (alert; without it the normal chime plays) and/or
   `SOUND_DONE = "frog_done.wav"` (Claude finished; without it, silent).
5. Restart the critter; **Frog** now appears in the right-click **Critter** menu.

Drawing rules, so every critter fits the same window: centre line x = 340, feet on y = 242, nothing above y = 94
(room to bounce) and keep within x = 226…454. Use the `eye()` helper so blinking, green eyes and red alert eyes work automatically.
The full contract is at the top of `critters/__init__.py`. If a critter has an error, it is skipped
(or the spider takes over) and the problem is written to `desk_critter.log`.

## Changing the sounds

Each critter names its sound files in two lines at the top of `critters/<critter>.py`:
```python
SOUND = "owl.wav"            # alert (Claude needs you); without it the normal chime plays
SOUND_DONE = "owl_done.wav"  # Claude finished; without it, silent
```
The files live next to it in `critters/`. If a file is missing or can't play, the normal chime plays instead.

**Tweak a generated sound.** Every sound except the meow has a small function in `tools/make_sounds.py`
(the meow is `tools/make_meow.py`). Change its numbers, then rebuild just that one:
```
py tools\make_sounds.py owl          (Windows; on a Mac: python3 tools/make_sounds.py owl)
py tools\make_meow.py
```

**Use a recording instead.**
1. Save it as a **plain WAV** (16-bit PCM). Windows can only play plain WAV, not MP3 or compressed WAV;
   the same file then works on the Mac too. In Audacity: File → Export → Export as WAV → "Signed 16-bit PCM".
2. Keep it short (about 0.3–1.5 s) and trim the silence at the start, so it plays at once.
3. Give it its own name, e.g. `critters\owl_real.wav`, and point the critter at it: `SOUND = "owl_real.wav"`.
4. Restart the critter and use **Test ▸ Alert** / **Test ▸ Done** to hear it.

Your recordings are protected: the scripts only overwrite a `.wav` that is still exactly as they made it
(fingerprints in `tools/generated_sounds.json`). A file you replaced or edited is skipped with a message;
add `--force` to overwrite it anyway, e.g. `py tools\make_sounds.py owl --force`.

## Troubleshooting

| Problem | What to do |
|---|---|
| A pink/magenta box around the critter | Transparency only works on Windows. Make sure you run it with Windows Python, not WSL. |
| Double-click opens the browser instead of the app | The Claude app wasn't found. In PowerShell run `Get-StartApps \| ? Name -like "*Claude*"` and paste the AppID into `CLAUDE_APP_ID` near the top of `platforms/windows.py`. |
| The critter doesn't alert | Check that Windows notifications for Claude are switched on and Focus / Do not disturb is off. Then look at `desk_critter.log` next to the script: you should see `notification watcher started` and, when Claude wants you, `Claude notification (help): ...`. |
| No sound | Is **Mute sounds** ticked in the right-click menu? Check the volume and speakers. Critters play their own `.wav` files from `critters/` (see **Changing the sounds**); a critter without one falls back to the Windows "Notification" sound. To turn sounds off: `ALERT_SOUND = False` (alerts) or `CRITTER_DONE_SOUNDS = False` (done), near the top of `desk_critter.pyw`. |
| **Check for updates…** says the secure connection could not be verified | Check the PC's date and time first. Antivirus software or a company network that inspects traffic can cause it too. In v3.3 the message was "No connection to GitHub", also when only an old certificate in Windows was to blame; that is fixed in v3.4. |
| The Windows notification pop-up covers the critter | Drag the critter somewhere clear of the pop-up; it stays there. |
| A critter is missing from the menu | It has an error or misses `NAME`, `COLOURS` or `draw()`. See `desk_critter.log`. |
| The critter is too small | Right-click → **Critter ▸ Size**. |
| You don't want a log | Set `DEBUG_LOG = False` near the top of `desk_critter.pyw` and restart. The log never takes more than about half a megabyte. |
| The bubble shows messages you'd rather keep private (e.g. while sharing your screen) | It only appears when you hover over or click the critter. **Clear alert** in the right-click menu clears everything without showing it. |
| macOS: "DEPRECATION WARNING: The system version of Tk is deprecated", then it stops | You are on Apple's Python 3.9. Install Python 3 from python.org, quit and reopen Terminal. |
| macOS: `git clone` says password authentication is not supported | Download the ZIP in the browser or use GitHub Desktop; see **macOS → Get the code**. |
| `py` or `pyw` is not recognised | Python isn't on PATH. Re-run the Python installer and tick "Add python.exe to PATH". |

## How the alert works

- **Notifications (main trigger, v1.4):** polls Windows' notification store
  (`%LOCALAPPDATA%\Microsoft\Windows\Notifications\wpndatabase.db`, read-only) every 1.5 s
  for new entries from the Claude app (`Claude_*!Claude`).
- **Help or done (v1.6):** a notification containing one of `NEEDS_HELP_PHRASES`
  ("needs your input", "waiting for your input", "Allow Claude to ...") gives the full alert.
  Any other Claude notification (usually a short summary of what it finished) gives green eyes.
  If Claude starts using a new wording for "I need you", add it to `NEEDS_HELP_PHRASES`.
- **Taskbar flash (backup, v1.3):** a hidden shell-hook window listens for `HSHELL_FLASH` from `claude.exe`.
  Claude doesn't flash every time, which is why notifications became the main trigger.

Settings (speeds, sound, logging, default critter) are constants at the top of `desk_critter.pyw`.
Each critter's colours are at the top of its own file in `critters/`.
Your chosen critter, its size and its position are saved in `desk_critter_settings.json` (git-ignored).
With `DEBUG_LOG = True` events are written to `desk_critter.log` (git-ignored).

## Files

| File | Purpose |
|---|---|
| `desk_critter.pyw` | The program: window, alerts, menu, settings |
| `critters/` | One file per critter (`spider.py`, `robot.py`, `cat.py`, `owl.py`, `esp32.py`, `printer.py`) plus shared drawing helpers (`_painter.py`) |
| `critter_signals.py` | Keeps track of who is working, has finished or needs you, per source |
| `critter_sources.py` | Runs the watchers you switch on in the **Sources** menu |
| `critter_panel.py` | The small window with messages: the hover bubble and "What did I miss?" |
| `critter_hook.py` | Run by Claude Code hooks to tell the critter "finished" / "needs you" even when Claude is in front |
| `platforms/` | Operating-system specifics: `windows.py`, `macos.py`, `_base.py` (defaults and the list of functions each must provide) |
| `diag/notif_probe_mac.py` | macOS: read-only probe of the notification store, for debugging |
| `MAC_TESTING.md` | Step-by-step Mac test procedure and what to report back |
| `tools/make_sounds.py` | Synthesises all the other critter sounds into `critters/*.wav`; won't overwrite your recordings |
| `tools/generated_sounds.json` | Fingerprints of the generated sounds (how the scripts recognise a recording) |
| `tools/make_meow.py` | Synthesises the cat's meow into `critters/cat.wav` (tweak the numbers and re-run to change it) |
| `tools/preview_critters.py` | Draws all critters into an SVG for checking designs |
| `tools/critter_event.py` | Wave (`done`) or alert (`help`) on demand, from your own scripts |
| `tools/critter_run.py` | Runs any command: working dots while it runs, then green eyes or an alert |
| `tools/critter_scad.py` | Renders OpenSCAD models (files, formats, `-D` values, Customizer parameter sets): working dots, then green eyes or an alert |
| `tools/critter_setup.py` | Checks and stores the address and access code of a Bambu Lab printer, for `critter_printer.py` |
| `tools/critter_printer.py` | Watches a Bambu Lab printer on your own network, read-only, and tells the critter. Set the printer up with `critter_setup.py` first |
| `tools/critter_watch.py` | Watches folders and waves when an export (STL, 3MF, G-code, ...) has been written |
| `tools/critter_mcp.py` | Claude Desktop tools `wave` / `alert` (tiny MCP server) so chats can signal the critter |
| `tools/install.py` | Installs a tagged version outside the repo, optionally with a start-with-Windows shortcut; checks the tag's signature first |
| `tools/release.py` | Maintainer only: makes a signed release (signed tag, ZIP, signed `SHA256SUMS`); see `RELEASING.md` |
| `.github/allowed_signers`, `.github/minisign.pub` | The maintainer's public keys for checking tags and release ZIPs (see **Verify your copy**) |
| `diag/attention_diag.pyw` | Diagnostic recorder used to find out how Claude signals attention |
| `diag/notif_probe.py` | Read-only probe of the Windows notification store |
| `diag/check.py` | Quick check: compiles every program file, checks only the standard library is used, lists critters, renders the preview |
| `diag/test_security.py` | Tests for the v3.2 security fixes (runs in a temporary folder, doesn't touch your critter) |
| `diag/test_core.py` | Tests what the critter shows and plays for each signal (stand-in window, doesn't touch your critter) |
| `diag/test_signals.py` | Tests what happens when several sources report at once (no screen, doesn't touch your critter) |
| `diag/test_update.py` | Tests "Check for updates": secure connection and messages (`--online` also really asks GitHub) |
| `diag/test_instance.py` | Tests that only one critter runs at a time (temporary folder, doesn't touch your critter) |
| `diag/test_release.py` | Tests `tools/release.py` with a practice repository and a throw-away key (temporary folder, nothing goes online) |
| `diag/test_hook.py` | Tests the Claude Code hook, `critter_event.py` and the Claude Desktop tool (temporary folder, doesn't touch your critter) |
| `diag/test_tools.py` | Tests the sound scripts, the preview tool and the diagnostic scripts (temporary folder) |
| `diag/test_install.py` | Tests `tools/install.py` with a practice repository and throw-away keys (temporary folder, doesn't touch your installed critter) |
| `diag/test_printer.py` | Tests the printer connection with a fake printer on your own computer |
| `diag/test_setup.py` | Tests `critter_setup.py` with a stand-in password store and made-up codes (`--real` also tries one made-up entry in your real store) |
| `diag/test_sources.py` | Tests that the critter's own watchers start, stop and never stay behind |
| `diag/test_scad.py` | Tests for `critter_scad.py` and `critter_watch.py` with a fake OpenSCAD (temporary folder, doesn't touch your critter) |
| `LICENSE`, `COMMERCIAL.md` | PolyForm Noncommercial License 1.0.0; commercial licensing |
| `CONTRIBUTING.md`, `CLA.md` | How to contribute; the Contributor License Agreement |
| `CHANGELOG.md` | What changed in each version, and what's coming in the next one |
| `SECURITY.md` | How to report a vulnerability or a fake copy, privately |
| `RELEASING.md` | How releases are made and signed, and how to rebuild a release ZIP from its signed tag |
| `PRIVACY.md` | Everything the critter reads, watches, writes, starts and connects to |

## Versions

| Tag | Change |
|---|---|
| v3.6 | **Size:** choose 100, 150, 200 or 300 % in the **Critter ▸** menu. The figure in the **3D printer** critter has the colour of the filament in use, with a light edge if it would be hard to see. If the printer doesn't answer, there is a second attempt after 5 seconds, and the **Sources ▸** menu says "(not connected)". **About** opens next to the critter |
| v3.5 | **3D printer:** watches a Bambu Lab printer on your own network, read-only: a working dot while it prints, green eyes when it has finished and when the print is ready to remove, an alert when it pauses or fails. A sixth critter, the **3D printer**, shows the print growing. **Sources** in the right-click menu chooses what the critter listens to, and can watch your printer and an exports folder in the background. Claude Code hooks no longer lose events with special characters, or events written at the same moment |
| v3.4 | **Who wants you?** Hover over the critter: a small bubble shows who has finished or needs you, with the message. **What did I miss?** in the right-click menu shows the last ten messages. Claude and your scripts are tracked separately, so nothing gets lost, and each has its own working dot in a fixed place. Alerts calm down after about 30 seconds, but keep their colours, now with red eyes for every critter. **Check for updates** works again when Windows holds an expired certificate |
| v3.3 | **OpenSCAD:** `tools/critter_scad.py` renders models (several files, formats, Customizer parameter sets) with working dots, then green eyes, or an alert with OpenSCAD's first error; `tools/critter_watch.py` waves when an exported file has been written. Only one critter runs at a time. `critter_run` finds programs only on `PATH` on Windows and quotes batch files more safely |
| v3.2 | Security hardening: `~/.desk-critter` is private to you (it holds project names and Claude's messages); `desk_critter.log` rotates at 256 kB; notification databases are always opened read-only, even with `#` or `%` in the path; a double-click only starts the Start-menu app named exactly "Claude"; `critter_run` refuses risky arguments to batch files; README notes on Full Disk Access and the install folder. **Signed releases**: tags and release ZIPs are signed, `tools/install.py` refuses unsigned or foreign-signed tags (`--allow-unsigned` for older ones), `tools/release.py` for the maintainer; README **Verify your copy**, `SECURITY.md`, `PRIVACY.md`. The log no longer records other programs' window titles; `diag/check.py` also checks the main program files and that only the standard library is used |
| v3.1 | Right-click → **About Desk Critter…** (version, installed tag, critter, Python / Tk, folder, copyright, licence), **Check for updates…**, **Mute sounds**; the tests are grouped in a **Test ▸** submenu |
| v3.0 | Published as **Desk_Critter**: renamed from an earlier private project, general-purpose events, PolyForm Noncommercial licence |
| v2.9 | `tools/critter_run.py`: run any command with working dots, then green eyes (success) or an alert (failure) |
| v2.8 | `tools/critter_mcp.py`: Claude Desktop tools so Claude waves after every chat reply |
| v2.7 | `tools/critter_event.py`: wave or alert on demand (normal Claude chats have no "finished" notification) |
| v2.6 | Every critter has its own alert sound and a quiet "done" sound (purr, hoo, bee-doo, chirp, taps) |
| v2.5 | Critters can have their own alert sound; the cat meows |
| v2.4 | "Working right now": bouncing dots while a Claude Code session is busy. **Now tested and confirmed working on macOS.** |
| v2.3 | Claude Code hooks: reacts even while Claude is in front; holds the signal 10 s in that case |
| v2.2 (not tagged separately; included in v2.3) | Windows / macOS code separated into `platforms/`; experimental macOS support |
| v2.1 | Robot and ESP32 board show "done" much more clearly (pulsing green lights, green screen / traces) |
| v2.0 | Several critters to choose from (spider, robot, cat, owl, ESP32 board); main program became one file for all critters |
| v1.6 | Green eyes when Claude has finished and doesn't need help |
| v1.5 | Remembers where you dragged it |
| v1.4 | Alerts on Claude's Windows notifications |
| v1.3 | Attention alert on taskbar flash (bounce, colour, chime) |

Full details for each version, and the changes waiting for the next release: [CHANGELOG.md](CHANGELOG.md).

Versions before v3.0 were developed in a private repository and are listed for the record; their tags are
not in this repository. 1.0–1.2 (not committed): baseline, front legs wave in front of the body,
double-click opens the Claude desktop app.

## License

Desk_Critter is **source-available**, not open source in the OSI sense.

| Who | Terms |
|---|---|
| Individuals: personal, hobby, study and research use | ✅ Free under the [PolyForm Noncommercial License 1.0.0](LICENSE). You may use, modify and share it. |
| Schools, charities, non-profits, public bodies | ✅ Free under the same license |
| Companies and anyone using it for commercial purposes | 💼 Requires a [commercial license](COMMERCIAL.md) |

**Contributions are welcome!** Please read [CONTRIBUTING.md](CONTRIBUTING.md). A one-time
[Contributor License Agreement](CLA.md) is required before your first pull request is merged.

**Artwork and sounds:** the critter designs (drawn in code in `critters/*.py`) and their sounds
(`critters/*.wav`) are part of the software and covered by the same license.

**Trademark note:** Claude is a trademark of Anthropic. All other product names and trademarks, such as Bambu Lab, Arduino,
ESP32 and OpenSCAD, belong to their owners and are only used to say what Desk_Critter works with. It is an independent
project, not affiliated with, endorsed by or supported by any of them.

Copyright (c) 2026 Elentophanes
