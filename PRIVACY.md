# What Desk Critter accesses

Everything Desk Critter reads, writes, watches, starts and connects to, so you can check it yourself.
This describes v3.6. All of it runs as your own user account: Desk Critter never needs administrator
rights, installs no service and doesn't touch the Windows registry.

**In short:** it sends nothing about you to anyone. It has no telemetry, analytics or crash reports. It only
connects to the internet when **you** choose **Check for updates…**, and it only opens a web page when you
say yes, or when you double-click the critter and the Claude app can't be found. If you set up a 3D printer,
it also connects to that printer, on your own network. It keeps a small local log (see [The log file](#the-log-file)).

## Network

| When | What | Sends |
|---|---|---|
| You choose **Check for updates…** in the right-click menu | Reads the list of version tags from `https://api.github.com/repos/elentophanes/Desk_Critter/tags` | A normal web request with `User-Agent: Desk-Critter/<version>`. GitHub sees your IP address, as with any web page. It reads at most 1 MB of the answer and uses only the tag names: nothing is downloaded or run. On Windows it reads the list of trusted certificates in the Windows certificate store, as any secure connection does, and changes nothing there. |
| A newer version is found and you click **Yes** | Opens the project page on GitHub in your browser | Whatever your browser sends |
| You double-click the critter and the Claude app can't be found | Opens `https://claude.ai` in your browser | Whatever your browser sends |
| You run `py tools\critter_setup.py printer` or `test printer` | Connects to the Bambu Lab printer **on your own network** (port 8883, encrypted), waits for one status report and disconnects. If there is no answer, it tries once more after 5 seconds | The printer's fixed user name `bblp`, your access code, and a request for its status. Never print or control commands. The code is only sent if the address is on your own network and the device's certificate contains your printer's serial number; from the second time on, it must also be the certificate remembered at setup. |
| You run `py tools\critter_printer.py`, or switch on **Sources ▸ 3D printer** (then the critter runs it each time it starts, until you switch it off) | The same, but stays connected until you press Ctrl+C. After a lost connection it tries again, after 1 minute at first and at most every 10 minutes later on; if the printer doesn't answer at all, there is one extra attempt after 5 seconds. Each time it starts, it reads the printer's details and access code that you stored. It uses the state, percentage, layer numbers, time left, error number, step number, bed temperature, and the AMS slot in use with each spool's type and colour from the reports, and shows them on your screen (not with `--quiet`, and not when the critter runs it). It writes an event when a print starts, finishes, pauses or fails, with the layer, reason and error number for the last two, and one with the percentage, the layer, whether it is heating, the colour of the filament in use and whether the bed is hot (and how hot) when those change (at least every minute) while it prints. Without a print, it writes one every minute while the bed is hot, and one when it has cooled down, both with the bed temperature; after a finished print also one when it is ready to remove. It also writes one when the printer is connected or can't be reached. It ignores the rest, such as the name of the print and the ID numbers of the spools. An empty file, `~\.desk-critter\printer.lock`, makes sure that only one runs. | The same, plus one fixed message asking for the full status (at most every 5 minutes) and a sign of life every 30 seconds |

If you gave the printer's name instead of its address, your computer looks that name up on the network, as it does for any name.

Nothing else in the critter opens a network connection. `tools/install.py` only runs `git` on the clone it is
in; it doesn't fetch anything itself. Two scripts for developers do go online: see [Scripts for testing](#scripts-for-testing-and-for-developers).

## What it watches

### Windows

| What | How | What is kept |
|---|---|---|
| **Taskbar flashes** | A hidden window registered for shell messages (`RegisterShellHookWindow`). Windows tells it whenever *any* program flashes its taskbar button. For each flash it reads the program name of that window. | Only if the program name contains `claude` does it read the window title, write name and title to the log, and react. For any other program it reads no title and logs only `taskbar flash (other program)`. |
| **Claude's notifications** | Reads Windows' notification database, read-only, every 1.5 s: `%LOCALAPPDATA%\Microsoft\Windows\Notifications\wpndatabase.db`. The query selects only notifications from the Claude app (AppID `Claude_…!Claude`). | The notification text decides between "needs you" and "done", and is written to the log. Notifications from other apps are not read. |
| **Which program is in front** | The program name of the foreground window (`GetForegroundWindow`) | Compared with `claude`; not logged |
| **Screen size** | Work area, all monitors together, and DPI, to place the critter and its bubble | Not kept |

### macOS

| What | How | What is kept |
|---|---|---|
| **Claude's notifications** | Reads macOS' notification database, read-only, every 1.5 s (`~/Library/Group Containers/group.com.apple.usernoted/db2/db`, or the older location from `getconf DARWIN_USER_DIR`). The query selects only apps whose identifier contains `claude`. | As on Windows: the text decides "needs you" or "done", and is written to the log. |
| **Which app is in front** | `lsappinfo front` | Compared with `claude`; not logged |

macOS protects the notification database, so the program that runs Python (usually Terminal) needs
**Full Disk Access**. Be aware that this setting gives *that program* access to all your files, not only
to the database. If you'd rather not grant it, the critter still works with Claude Code hooks and the
tools; it just won't see Claude's notifications. macOS has no taskbar-flash watcher.

## Files

`<program folder>` is where `desk_critter.pyw` is: your repo folder, or `%USERPROFILE%\Tools\Desk_Critter`
when installed with `tools\install.py`.

| File | Access | Contents |
|---|---|---|
| `<program folder>\desk_critter_settings.json` | Read and write | Chosen critter, its size, remembered position, mute on/off, the sources you switched on or off, the exports folder you chose, and how the 3D printer critter prints |
| `<program folder>\desk_critter.log`, `desk_critter.log.1` | Append | See [The log file](#the-log-file) |
| `<program folder>\INSTALLED_VERSION.txt` | Read | The installed tag, written by `tools\install.py` |
| `<program folder>\critters\` | Read | The critters' code and sounds |
| `~\.desk-critter\events.log` (`%USERPROFILE%\.desk-critter\events.log` on Windows) | The critter reads it; the hook and tools append to it. On macOS and Linux the `.desk-critter` folder is made readable by you only; on Windows it's inside your user profile, which other standard users can't read. | One line per event: time, kind (`help`, `done`, `busy`, `tick`, `end`), Claude Code session ID, and text of up to 300 characters, e.g. `MyProject \| Claude Code finished` or `MyProject \| used Bash`. Events from the other tools hold what they are about: the name of a program you ran and how it ended, names of rendered or exported files, or the printer's progress. Started afresh when it passes 64 KB. While writing, a program locks the file for a moment, so that two can't overwrite each other. |
| `~\.desk-critter\critter.lock` | Created and locked while the critter runs, so a second one doesn't start. The system releases the lock when the critter ends. | Empty |
| `~\.desk-critter\printer.lock` | The same, while `tools/critter_printer.py` watches a printer | Empty |
| `~\.desk-critter\sources.json` | `tools/critter_setup.py` reads and writes it, when you run it (through a temporary `sources.json.new`). `tools/critter_printer.py` reads it when it starts. On macOS and Linux it is readable by you only. | Address, serial number and certificate fingerprint of a 3D printer you set up. Never its access code: see [Codes and passwords](#codes-and-passwords). |
| The notification database (above) | Read only (opened with a read-only URI that stays read-only whatever characters the path contains) | Not changed |

The critter itself reads or writes no other files. Python keeps ready-to-run copies of the code in `__pycache__` folders
next to it, as it does for any Python program. `tools/critter_scad.py` and `tools/critter_watch.py` also read, list or
write the files and folders you name, and **Sources ▸ Exports** lists the folder you chose; see
[What changes on your computer](#what-changes-on-your-computer-and-only-when-you-ask).

The critter also remembers the texts of the last ten or so "finished" and "needs you" messages, and of any you haven't
seen yet. It keeps them in memory only, and they are gone when you quit the critter (the log below has its own copy).
It shows them on your screen when you hover over it, click it or choose **What did I miss?**. They can contain project
names and parts of Claude's answers, so keep that in mind when you share your screen.

## Codes and passwords

Only if you run `py tools\critter_setup.py printer`: the access code you type is stored in **Windows Credential Manager**
or the **macOS Keychain**, under the name `Desk_Critter:printer:access_code`, for this computer only. The system encrypts
it and ties it to your sign-in. The code is not shown while you type, and it is never written to a file, the log or an
event. If the password store can't be used, nothing is stored. After that, only
`tools/critter_setup.py` and `tools/critter_printer.py` read the code, to log in to the printer. The critter only touches entries whose name starts with
`Desk_Critter:`. `py tools\critter_setup.py remove printer` deletes the code and the other details.

What this protects against: other standard users of the computer, copied or synced files, and codes ending up in Git by
accident. What it doesn't: a program running under your own account can ask the system for the code, usually without you
being asked, and so can an administrator. A strong sign-in password and disk encryption help if the computer is stolen.

## The log file

`desk_critter.log` is on by default (`DEBUG_LOG = True` near the top of `desk_critter.pyw`). It stays on
your computer, is never sent anywhere, and is excluded from Git. It contains:

- start-up details: platform, chosen critter, settings changes
- the text of each Claude notification and each event (except the frequent `tick` events, "still working"),
  which can include your Claude Code project folder name, Claude's message, and the names of programs and files
- where the events file is, which includes your user name, and error messages, which can include other file locations
- taskbar flashes on Windows: for Claude's windows the program name and window title; for any other
  program only the words `taskbar flash (other program)`
- update checks and their result

When it passes 256 KB (`LOG_MAX_BYTES`) it is renamed `desk_critter.log.1`, replacing the previous one, and a
new log starts, so the two together never grow beyond about half a megabyte. To turn it off, set
`DEBUG_LOG = False` and restart the critter; you can then delete both files.

## Programs it starts

| Program | When |
|---|---|
| `powershell -NoProfile -Command "Get-StartApps ..."` (Windows) | Once at start, hidden, to find how to open the Claude app: only the Start-menu entry named exactly `Claude` is used. Skipped if Claude is found in a usual install folder, or if you set `CLAUDE_APP_ID`. |
| The Claude app | When you double-click the critter (Windows: its program file or Start-menu entry; macOS: `open -a Claude`) |
| `afplay` (macOS) | To play the critter's sounds. Windows plays them itself (`winsound`). |
| `lsappinfo`, `getconf` (macOS) | See above |
| Python, with `tools/critter_printer.py` or `tools/critter_watch.py` | Only while **Sources ▸ 3D printer** or **Exports** is on: hidden, in the background. They stop when you switch them off or when the critter ends, also after a crash. |
| Your web browser | Only for the two web pages under [Network](#network) |
| `/usr/bin/security` (macOS) | Only by `tools/critter_setup.py` and `tools/critter_printer.py`, to use the Keychain. A code is passed on standard input, not as an argument, because other programs can see arguments. |

## What changes on your computer, and only when you ask

| You run or set up | What it does |
|---|---|
| `py tools\install.py` | Copies the program files of a tag (signed by the maintainer, unless you add `--allow-unsigned`) into `%USERPROFILE%\Tools\Desk_Critter` (or `--dest`). Overwrites older program files there; never deletes anything. Notes the version in `INSTALLED_VERSION.txt`. Runs `git`, which runs `ssh-keygen` to check the signature. |
| `py tools\install.py --startup` | Also creates a **Desk Critter** shortcut in your Startup folder, so the critter starts each time you sign in. Runs PowerShell to make it. Remove it via `Win+R`, `shell:startup`. |
| Claude Code hooks (you add them to `~\.claude\settings.json`) | Claude Code runs `critter_hook.py` on each turn start, tool call, notification, turn end and session end. It receives Claude Code's event details on standard input and uses only the event name, the session ID, the project folder name (not the full path), the message and the tool name, to write one line to the events file. It prints nothing and always exits successfully, so it can't block Claude Code. |
| Claude Desktop tool (you add `tools/critter_mcp.py` to `claude_desktop_config.json`) | Claude Desktop runs it and talks to it over standard input and output only. Its two tools, `wave` and `alert`, write one line to the events file. |
| `py tools\critter_run.py <command>` | Runs the command **you** give it and writes events when it starts, every minute, and when it ends: the program's name (or the `--name` you gave), how long it took and its exit code, not its arguments or output. A program named without a path is looked up on your PATH only, never in the current folder. A `.bat`/`.cmd` file runs through `cmd.exe`, with its path and any argument containing spaces or brackets quoted; arguments containing characters `cmd.exe` would act on (`& \| < > ^ % ! "`), and batch-file paths containing `%` or `!`, are refused. |
| `py tools\critter_event.py done` / `help` | Writes one line to the events file |
| `py tools\critter_scad.py <files>` | Runs **your** OpenSCAD (from `--openscad`, the `OPENSCAD` environment variable, your PATH (never the current folder) or the usual install folders) once per file, format and parameter set, writing the output files you asked for (next to each `.scad`, or at `-o`, whose folder it creates). Reads the Customizer parameter file you name with `--sets` to list its set names. Your `-D` values and anything after `--` are passed to OpenSCAD unchanged, as separate arguments (no shell is involved). Reads OpenSCAD's messages to count `ERROR:` / `WARNING:` lines and to find the first error. On Windows, Ctrl+C runs `taskkill.exe` to stop the OpenSCAD it started. Writes start and end events, with output file names and, if a render fails, the text of that first error (which can include text from your model, such as an `assert` message). |
| `py tools\critter_setup.py printer` | Asks for a 3D printer's address, serial number and access code, checks them by connecting to the printer, and stores them if that works; see [Network](#network) and [Codes and passwords](#codes-and-passwords). |
| `py tools\critter_watch.py <folders>`, or **Sources ▸ Exports** with the folder you choose (then the critter runs it each time it starts, until you switch it off) | Lists the folders you name (with `-r`, and always for **Sources ▸ Exports**, also the folders inside, except hidden ones) about once a second, looking only at the **names, sizes and times** of the file types you chose. It never opens, changes or deletes those files. Writes an event, with file names and size, when one has been written or is empty. Runs until you stop it. |

## Scripts for testing, and for developers

The critter never runs these, and `tools\install.py` doesn't install them. They only do something if you run them yourself.

| Script | What it does |
|---|---|
| `diag/attention_diag.pyw` (Windows) | For 20 minutes, **records the program names and window titles** of Claude's windows, of notification pop-ups, and of **any program that flashes its taskbar button**, in `diag\attention_diag.log`. Titles can include document names or mail subjects. Delete that log when you have finished. |
| `diag/notif_probe.py` (Windows), `diag/notif_probe_mac.py` (macOS) | Show on your screen which apps have notifications stored, how many, and the text of the latest ones from Claude. Read only; nothing is saved. Look through it before you send it to anyone. The Mac one also runs Python once more, to check Tk. |
| `diag/check.py` and the tests, `diag/test_*.py` | Work with temporary folders and made-up data, and start Python, Git, `ssh-keygen` and `openssl` for that. `check.py` also writes `critters_preview.svg`. `test_update.py --online` really asks GitHub for the version tags. `test_setup.py --real` saves, reads and deletes one made-up entry in your password store. |
| `tools/make_sounds.py`, `tools/make_meow.py` | Write the sounds in `critters\` and their fingerprints in `tools\generated_sounds.json` |
| `tools/preview_critters.py` | Writes a picture of the critters, `critters_preview.svg` or the file you name |
| `tools/release.py` | Only for the maintainer: makes a signed release with `git` and `minisign`, and fetches from GitHub to compare |

## The events file and other programs

Any program running under your account can write to `~\.desk-critter\events.log`. The worst it can do is
make the critter show false alerts, green eyes or working dots, and put text in the log. The critter only
accepts the five event kinds above. It never runs, opens or follows anything from an event's text.

## Check it yourself

All of the above can be checked in the source, which uses only the Python standard library
(`py diag\check.py` confirms that). `py diag\test_security.py` compares this page with the scripts,
and with the files and programs named in them, and checks that no other script uses the network. These searches find every place that touches the network, files or
other programs:

```powershell
cd "$HOME\Documents\Desk_Critter"
Select-String -Path *.py,*.pyw,platforms\*.py,tools\*.py,critters\*.py -Pattern 'urlopen|webbrowser|socket|subprocess|startfile|open\(|os\.replace|makedirs|scandir|sqlite3|winsound|user32|kernel32|advapi32'
```

macOS / Linux: `grep -nE 'urlopen|webbrowser|socket|subprocess|open\(|os\.replace|makedirs|scandir|sqlite3|afplay|SECURITY' *.py *.pyw platforms/*.py tools/*.py critters/*.py`

Found something that doesn't match this page? Please report it; see [SECURITY.md](SECURITY.md).
