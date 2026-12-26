# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Tests for tools/release.py, above all: carrying on after a wrong minisign password.

    py diag\\test_release.py          (macOS: python3 diag/test_release.py)

Makes a small practice repository in a temporary folder, with a throw-away signing key and a stand-in
for minisign. Your own repository, keys and Git settings aren't used, and nothing goes online.
Needs Git and ssh-keygen. Prints PASS/FAIL per check; exit code 0 when all pass. Standard library only.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import contextlib
import hashlib
import io
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(REPO, "tools"))
import install                                                         # noqa: E402
import release                                                         # noqa: E402

results = []
real_run = subprocess.run
password_ok = True


def read(path):
    with open(path, "rb") as f:
        return f.read()


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"\n      {detail}" if detail and not ok else ""))


def run(cmd, **options):
    """subprocess.run, with a stand-in for minisign."""
    if cmd[0] != "minisign":
        return real_run(cmd, **options)
    if "-S" in cmd:
        if not password_ok:
            return subprocess.CompletedProcess(cmd, 1, "", "Wrong password for that key")
        write(cmd[1 + cmd.index("-x")], "signature of " + hashlib.sha256(read(cmd[1 + cmd.index("-m")])).hexdigest())
    return subprocess.CompletedProcess(cmd, 0, "", "")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="\n", encoding="utf-8") as f:
        f.write(text)


def make(*options):
    """Run release.py. Returns (finished, everything it printed)."""
    out = io.StringIO()
    sys.argv = ["release.py", "9.9", "--out", dist, "--minisign-key", key, *options]
    with contextlib.redirect_stdout(out):
        try:
            release.main()
        except SystemExit as stop:
            return False, out.getvalue() + str(stop)
    return True, out.getvalue()


with tempfile.TemporaryDirectory(prefix="critter_release_", ignore_cleanup_errors=True) as tmp:
    repo, hub, dist, key = (os.path.join(tmp, n) for n in ("repo", "hub.git", "dist", "key"))
    os.environ.update(GIT_CONFIG_GLOBAL=os.path.join(tmp, "gitconfig"), GIT_CONFIG_NOSYSTEM="1")
    write(os.environ["GIT_CONFIG_GLOBAL"], "")

    def git(*args):
        return real_run(["git", *args], check=True, cwd=repo, capture_output=True, text=True).stdout.strip()

    real_run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "test", "-f", key], check=True, stdin=subprocess.DEVNULL)
    write(os.path.join(repo, "desk_critter.pyw"), 'VERSION = "9.9"\n')
    write(os.path.join(repo, "diag", "check.py"), "print('all OK')\n")
    write(os.path.join(repo, "diag", "test_security.py"), "print('passed')\n")
    write(os.path.join(repo, "diag", "test_other.py"), "import os, sys\nsys.exit(os.environ.get('BROKEN'))\n")
    write(os.path.join(repo, ".github", "allowed_signers"),
          "test@example.com " + " ".join(read(key + ".pub").decode().split()[:2]) + "\n")
    git("init", "-q", "-b", "main")
    for name, value in (("user.name", "Test"), ("user.email", "test@example.com"), ("gpg.format", "ssh"),
                        ("user.signingkey", key.replace("\\", "/")), ("core.autocrlf", "false"),
                        # the official address, but Git goes to a folder on this computer instead
                        (f"url.{hub.replace(os.sep, '/')}.insteadOf", release.OFFICIAL_URL)):
        git("config", name, value)
    git("add", "-A")
    git("commit", "-q", "-m", "test")
    real_run(["git", "clone", "-q", "--bare", repo, hub], capture_output=True, check=True)
    git("remote", "add", "origin", release.OFFICIAL_URL)
    git("fetch", "-q", "origin")

    release.REPO = install.REPO = repo
    install.ALLOWED_SIGNERS = os.path.join(repo, ".github", "allowed_signers")
    release.shutil.which = lambda name: name
    release.subprocess.run = run
    zip_path, sums, sig = (os.path.join(dist, n) for n in
                           ("Desk_Critter-v9.9.zip", "SHA256SUMS", "SHA256SUMS.minisig"))

    # ---------- the checks ----------
    done, text = make("--check")
    check("--check passes and changes nothing", done and not os.path.exists(dist) and not git("tag"), text)
    os.environ["BROKEN"] = "1"
    done, text = make()
    del os.environ["BROKEN"]
    check("any failing test in diag/ stops it, before tagging", not done and "test_other.py" in text and not git("tag"), text)

    # ---------- a wrong password, and trying again ----------
    password_ok = False
    done, text = make()
    check("wrong password: it stops and says how to go on", not done and "--reuse-tag" in text, text)
    check("the tag, ZIP and SHA256SUMS are made, but no signature",
          git("tag") == "v9.9" and os.path.exists(zip_path) and os.path.exists(sums) and not os.path.exists(sig))
    first = read(zip_path), read(sums), git("rev-parse", "v9.9")
    done, text = make()
    check("without --reuse-tag it still refuses", not done and "already exists" in text, text)
    done, text = make("--reuse-tag")
    check("wrong again: the same clear stop", not done and "wrong password" in text, text)
    password_ok = True
    done, text = make("--reuse-tag")
    check("the right password: it finishes", done and os.path.exists(sig), text)
    check("with the same tag, ZIP and SHA256SUMS", (read(zip_path), read(sums), git("rev-parse", "v9.9")) == first)
    check("SHA256SUMS fits the ZIP",
          read(sums).decode() == f"{hashlib.sha256(read(zip_path)).hexdigest()}  Desk_Critter-v9.9.zip\n")

    # ---------- files that shouldn't be signed ----------
    before = read(sig)
    done, text = make("--reuse-tag")
    check("a finished release is never signed again", not done and "SHA256SUMS.minisig" in text and read(sig) == before, text)
    os.remove(sig)
    changed = read(zip_path) + b"x"
    with open(zip_path, "wb") as f:
        f.write(changed)
    done, text = make("--reuse-tag")
    check("a ZIP that differs from the tag: refused and not signed", not done and "differs" in text and not os.path.exists(sig), text)
    check("and left as it is", read(zip_path) == changed)
    os.remove(zip_path)
    write(sums, "0" * 64 + "  Desk_Critter-v9.9.zip\n")
    done, text = make("--reuse-tag")
    check("a SHA256SUMS that doesn't fit: refused and not signed", not done and "differs" in text and not os.path.exists(sig), text)

    # ---------- the wrong repository ----------
    git("remote", "set-url", "origin", "https://github.com/someone/Desk_Critter")
    done, text = make("--reuse-tag")
    check("another repository: refused", not done and "not the official repository" in text, text)

print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)
