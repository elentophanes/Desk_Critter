# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Tests for tools/install.py: what it installs, what it refuses, and whether the installed copy is complete.

    py diag\\test_install.py          (macOS: python3 diag/test_install.py)

Makes a practice repository from a copy of these files in a temporary folder, with throw-away signing keys, and installs from
that into the same temporary folder. Your installed critter, your keys, your Git settings and your Startup folder aren't used.
Needs Git and ssh-keygen. Prints PASS/FAIL per check; exit code 0 when all pass. Standard library only.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(REPO, "tools"))
import install                                                         # noqa: E402

results = []
real_run = subprocess.run


def read(*path):
    with open(os.path.join(*path), "rb") as f:
        return f.read()


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"\n      {detail}" if detail and not ok else ""))


def run(*options, to):
    """Run install.py. Returns (finished, everything it printed)."""
    out = io.StringIO()
    sys.argv = ["install.py", *options, "--dest", to]
    with contextlib.redirect_stdout(out):
        try:
            install.main()
        except SystemExit as stop:
            return False, out.getvalue() + str(stop)
    return True, out.getvalue()


def write(text, *path):
    path = os.path.join(*path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="\n", encoding="utf-8") as f:
        f.write(text)


check("the newest version: 3.10 comes after 3.9", max(["v3.9", "v3.10", "v2.12"], key=install.version_key) == "v3.10")

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True, prefix="critter_install_") as tmp:
    repo, home = os.path.join(tmp, "repo"), os.path.join(tmp, "home")
    os.mkdir(home)
    os.environ.update(GIT_CONFIG_GLOBAL=os.path.join(tmp, "gitconfig"), GIT_CONFIG_NOSYSTEM="1", HOME=home, USERPROFILE=home)
    write("", os.environ["GIT_CONFIG_GLOBAL"])

    def git(*args):
        return real_run(["git", *args], check=True, cwd=repo, capture_output=True, text=True).stdout.strip()

    def new_key(name):
        path = os.path.join(tmp, name)
        real_run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", name, "-f", path], check=True, stdin=subprocess.DEVNULL)
        return path.replace("\\", "/")

    def version(tag, *sign):
        write(f"readme of {tag}\n", repo, "README.md")
        git("commit", "-q", "-a", "-m", tag)
        git(*sign, "tag", *(["-s"] if sign else ["-a"]), "-m", tag, tag)

    shutil.copytree(REPO, repo, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.log", "*.log.1", "desk_critter_settings.json"))
    ours, other = new_key("ours"), new_key("other")
    write("test@example.com " + " ".join(read(ours + ".pub").decode().split()[:2]) + "\n", repo, ".github", "allowed_signers")
    git("init", "-q", "-b", "main")
    for name, value in (("user.name", "Test"), ("user.email", "test@example.com"), ("gpg.format", "ssh"), ("core.autocrlf", "false")):
        git("config", name, value)
    git("add", "-A")
    git("commit", "-q", "-m", "start")
    install.REPO, install.ALLOWED_SIGNERS = repo, os.path.join(repo, ".github", "allowed_signers")
    dest = os.path.join(tmp, "with space", "Desk_Critter")

    done, text = run(to=dest)
    check("no version tags at all: says so", not done and "no version tags" in text, text)
    version("v9.8")
    version("v9.9", "-c", "user.signingkey=" + ours)
    version("v9.10", "-c", "user.signingkey=" + ours)

    # ---------- a good install ----------
    done, text = run(to=dest)
    check("without a version: the newest one, signature checked", done and "signature OK: v9.10" in text, text)
    check("the files are those of the tag, byte for byte", read(dest, "README.md") == b"readme of v9.10\n"
          and read(dest, "critter_signals.py") == read(repo, "critter_signals.py"))
    note = read(dest, "INSTALLED_VERSION.txt").decode()
    check("it notes which version, with its commit", note.startswith(f"v9.10  ({git('rev-parse', '--short', 'v9.10^{commit}')})")
          and "NOT" not in note, note)
    unwanted = [n for n in ("diag", "dev", ".git", ".github", "CLAUDE.md", "STATUS.md", "tools/install.py", "tools/release.py")
                if os.path.exists(os.path.join(dest, n))]
    check("only program files, no tests or notes", not unwanted, unwanted)

    # Does the installed copy have everything it needs? Start each part once, without a window.
    start = ("import runpy, sys, types; tk = types.ModuleType('tkinter'); tk.ROUND = 'round'; sys.modules['tkinter'] = tk; "
             "sys.dont_write_bytecode = True; sys.argv = sys.argv[1:]; "
             "sys.path.insert(0, __import__('os').path.dirname(sys.argv[0])); runpy.run_path(sys.argv[0], run_name='__main__')")
    parts = {"desk_critter.pyw": ["--list"], "tools/critter_event.py": [], "tools/critter_mcp.py": ["--selftest"], "tools/critter_run.py": [],
             "tools/critter_printer.py": ["--help"], "tools/critter_scad.py": ["--help"], "tools/critter_setup.py": ["list"],
             "tools/critter_watch.py": ["--help"]}
    running = {name: subprocess.Popen([sys.executable, "-c", start, os.path.join(dest, *name.split("/")), *options], cwd=home, stdin=subprocess.DEVNULL,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                      env=dict(os.environ, PYTHONIOENCODING="utf-8")) for name, options in parts.items()}
    said = {name: p.communicate(timeout=60) for name, p in running.items()}
    broken = {name: err[-300:] for name, (out, err) in said.items() if "Traceback" in err or not out.strip()}
    check("every part of the installed copy starts", not broken, broken)
    listed = {line.split()[0] for line in said["desk_critter.pyw"][0].splitlines() if line.strip()}
    in_repo = {n[:-3] for n in os.listdir(os.path.join(REPO, "critters")) if n.endswith(".py") and not n.startswith("_")}
    check("with every critter", listed == in_repo, (listed, in_repo))
    tools = {n for n in install.PROGRAM if n.startswith("tools/")}
    check("every tool it installs was tried here", tools <= set(parts), tools - set(parts))

    # ---------- only from its own repository ----------
    commands = []

    def record(cmd, **options):
        commands.append(cmd)
        return real_run(cmd, **options)

    install.subprocess.run = record
    try:
        run("v9.10", to=dest)
    finally:
        install.subprocess.run = real_run
    words = {next(w for w in cmd[3:] if w in ("tag", "verify-tag", "ls-tree", "archive", "rev-parse")) for cmd in commands}
    check("it only reads from its own repository, with commands that never go online",
          len(words) == 5 and all(cmd[:3] == ["git", "-C", repo] and "--remote" not in " ".join(cmd) for cmd in commands), commands)
    elsewhere = os.path.join(tmp, "elsewhere")
    write("something else\n", elsewhere, "README.md")
    for args in (("init", "-q", "-b", "main"), ("add", "-A"), ("-c", "user.name=X", "-c", "user.email=x@example.com", "commit", "-q", "-m", "x"),
                 ("-c", "user.name=X", "-c", "user.email=x@example.com", "tag", "-a", "-m", "x", "v99.0")):
        real_run(["git", *args], cwd=elsewhere, check=True, capture_output=True)
    away = os.path.join(tmp, "away")
    os.environ["GIT_DIR"] = os.path.join(elsewhere, ".git")
    try:
        done, text = run("--allow-unsigned", to=away)
    finally:
        del os.environ["GIT_DIR"]
    check("a GIT_DIR setting can't send it to another repository", done and "installed v9.10" in text and read(away, "README.md") == b"readme of v9.10\n", text)
    install.REPO = os.path.join(elsewhere, "unpacked")
    os.mkdir(install.REPO)
    away = os.path.join(tmp, "away2")
    done, text = run("--allow-unsigned", to=away)
    install.REPO = repo
    check("not a clone, but inside another repository: refused", not done and "is not a Git clone" in text and not os.path.exists(away), text)
    os.mkdir(os.path.join(elsewhere, "unpacked", ".git"))
    install.REPO = os.path.join(elsewhere, "unpacked")
    done, text = run("--allow-unsigned", to=away)
    install.REPO = repo
    check("a damaged clone inside another repository: refused", not done and "not a git repository" in text and not os.path.exists(away), text)

    # ---------- installing over an older one ----------
    write('{"critter": "owl"}', dest, "desk_critter_settings.json")
    write("my log", dest, "desk_critter.log")
    write("mine", dest, "critters", "frog.py")
    done, text = run("v9.9", to=dest)
    check("another version over it: replaced", done and read(dest, "README.md") == b"readme of v9.9\n"
          and read(dest, "INSTALLED_VERSION.txt").startswith(b"v9.9 "), text)
    check("your settings, log and own critters stay", (read(dest, "desk_critter_settings.json"), read(dest, "desk_critter.log"),
                                                      read(dest, "critters", "frog.py")) == (b'{"critter": "owl"}', b"my log", b"mine"))

    # ---------- what it must refuse ----------
    def refused(name, tag, *words, options=()):
        to = os.path.join(tmp, "refused")
        done, text = run(tag, *options, to=to)
        check(name, not done and all(w in text for w in words) and not os.path.exists(to), text)

    refused("an unknown version", "v1.0", "unknown tag v1.0", "v9.10")
    refused("something that isn't a version tag", "main", "unknown tag main")
    refused("an unsigned tag: nothing is copied", "v9.8", "Not installing", "is not signed")
    version("v9.11", "-c", "user.signingkey=" + other)
    refused("signed with another key: a clear warning", "v9.11", "NOT by the Desk Critter maintainer key", "tampered", "SHA256:")
    git("config", "gpg.ssh.allowedSignersFile", os.path.join(tmp, "mine").replace("\\", "/"))
    write("x@example.com " + " ".join(read(other + ".pub").decode().split()[:2]) + "\n", tmp, "mine")
    refused("also if your own Git settings trust that key", "v9.11", "NOT by the Desk Critter maintainer key")
    git("tag", "v9.12")
    refused("a tag without any message or signature", "v9.12", "is not signed")
    signature = git("cat-file", "tag", "v9.10").replace("tag v9.10", "tag v9.13").replace(git("rev-parse", "v9.10^{commit}"), git("rev-parse", "v9.11^{commit}"))
    forged = real_run(["git", "hash-object", "-t", "tag", "-w", "--stdin"], check=True, cwd=repo, capture_output=True, input=(signature + "\n").encode()).stdout.decode().strip()
    git("update-ref", "refs/tags/v9.13", forged)
    refused("a good signature moved to other files", "v9.13", "Not installing")
    os.rename(install.ALLOWED_SIGNERS, install.ALLOWED_SIGNERS + ".away")
    refused("no key to check against", "v9.10", "no key to check against")
    os.rename(install.ALLOWED_SIGNERS + ".away", install.ALLOWED_SIGNERS)

    loose = os.path.join(tmp, "loose")
    done, text = run("v9.8", "--allow-unsigned", to=loose)
    check("--allow-unsigned: installs it, warns, and notes it", done and "WARNING" in text
          and b"signature NOT verified" in read(loose, "INSTALLED_VERSION.txt"), text)

    # ---------- the start-with-Windows shortcut (PowerShell is only pretended) ----------
    asked = []

    def pretend(cmd, **options):
        if cmd[0] != "powershell":
            return real_run(cmd, **options)
        asked.append((cmd, options["env"]))
        return subprocess.CompletedProcess(cmd, code, "made it", "no access")

    install.subprocess.run, platform = pretend, sys.platform
    try:
        sys.platform, code = "win32", 0
        done, text = run("v9.10", "--startup", to=dest)
        check("--startup: the shortcut is for the installed copy", done and len(asked) == 1 and asked[0][1]["CB_DEST"] == dest
              and "startup shortcut: made it" in text, text)
        check("    the folder isn't pasted into the command", dest not in " ".join(asked[0][0]))
        code = 1
        done, text = run("v9.10", "--startup", to=dest)
        check("    it can't be made: says so", not done and "could not create the startup shortcut" in text and "no access" in text, text)
        sys.platform = "darwin"
        done, text = run("v9.10", "--startup", to=dest)
        check("    on a Mac: says that it is for Windows only", not done and "Windows only" in text and len(asked) == 2, text)
    finally:
        install.subprocess.run, sys.platform = real_run, platform

print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)
