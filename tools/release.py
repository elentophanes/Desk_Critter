# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Make a signed release (maintainer only). Run it in a clone of the official repository
(https://github.com/elentophanes/Desk_Critter), on main, with this version merged and everything committed:

    py tools\\release.py 3.2              tag v3.2, build the release files, sign and check everything
    py tools\\release.py 3.2 --check      only the checks in step 1; changes nothing
    py tools\\release.py 3.2 --reuse-tag  v3.2 already exists (an earlier run stopped, e.g. after a
                                          wrong minisign password): check it, then carry on

  1. checks: origin is the official repository, on main, nothing uncommitted, same as
     origin/main, VERSION in desk_critter.pyw is 3.2, v3.2 not tagged yet, diag/check.py and
     every diag/test_*.py pass, minisign and its secret key are found
  2. git tag -s v3.2, then checks the signature against .github/allowed_signers
  3. Desk_Critter-v3.2.zip   made with git archive, so it holds exactly what the tag holds, byte for byte
                             on any computer (see RELEASING.md for how anyone can rebuild and compare it)
  4. SHA256SUMS and SHA256SUMS.minisig (minisign asks for its password),
     then checks the signature against .github/minisign.pub
  5. prints the commands to push the tag and publish the GitHub Release

The three files go to release_out\\v3.2 NEXT TO the repo folder, not inside it, so later updates of
the clone can't remove them; --out chooses another folder.
Nothing is pushed or uploaded, and nothing is deleted or overwritten: if one of the files already
exists, it stops. With --reuse-tag it accepts the ZIP and SHA256SUMS of the earlier run, but only if they are
exactly what it would make from the tag now, and only if nothing has been signed yet.
Needs Git with SSH signing set up, and minisign with its secret key in
%USERPROFILE%\\.minisign\\desk_critter.key (or give --minisign-key).
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from install import verify_tag                          # noqa: E402  (same check the installer uses)

MINISIGN_PUB = os.path.join(REPO, ".github", "minisign.pub")
OFFICIAL_URL = "https://github.com/elentophanes/Desk_Critter"
OFFICIAL_ORIGIN = r"(https://github\.com/|git@github\.com:)elentophanes/Desk_Critter(\.git)?/?"
DEFAULT_KEY = os.path.join(os.path.expanduser("~"), ".minisign", "desk_critter.key")


def run(*cmd, check=True):
    r = subprocess.run(cmd, capture_output=True, cwd=REPO, text=True)
    if check and r.returncode:
        sys.exit(f"FAILED: {' '.join(cmd)}\n{r.stderr or r.stdout}")
    return r.stdout.strip()


def ok(text):
    print("  OK  ", text)


def archive(tag):
    """The release ZIP for this tag, as bytes."""
    # core.autocrlf=false: the ZIP holds the repo's exact bytes (LF line endings) on every computer, so anyone
    # can rebuild it from the tag and compare (RELEASING.md). Git for Windows would otherwise write CRLF.
    r = subprocess.run(["git", "-c", "core.autocrlf=false", "archive", "--format=zip", f"--prefix=Desk_Critter-{tag}/", tag],
                       capture_output=True, cwd=REPO)
    if r.returncode:
        sys.exit(f"FAILED: git archive {tag}\n{r.stderr.decode(errors='replace')}")
    return r.stdout


def fail(text):
    sys.exit(f"  STOP  {text}")


def run_tests():
    """diag/check.py and every diag/test_*.py, side by side."""
    names = sorted(n for n in os.listdir(os.path.join(REPO, "diag")) if re.fullmatch(r"(check|test_\w+)\.py", n))
    for needed in ("check.py", "test_security.py"):
        if needed not in names:
            fail(f"diag/{needed} is missing")
    running = [(n, subprocess.Popen([sys.executable, os.path.join("diag", n)], text=True, cwd=REPO, stdout=subprocess.PIPE,
                                    errors="replace", stderr=subprocess.STDOUT)) for n in names]
    done = [(n, p.communicate()[0], p.returncode) for n, p in running]      # let all of them end first
    for name, out, code in done:
        if code:
            fail(f"diag/{name} found problems:\n" + out[-3000:])
        ok(f"diag/{name} passed")


def write_or_same(path, data):
    """Write a new file. One left by an earlier run must hold exactly the same; it is never overwritten."""
    if not os.path.exists(path):
        with open(path, "wb") as f:
            f.write(data)
        return
    with open(path, "rb") as f:
        if f.read() != data:
            fail(f"{path} is already there and differs from what the tag gives now, so it was not signed. "
                 "Move or delete it yourself, then run this again with --reuse-tag.")
    ok(f"{os.path.basename(path)} from the earlier run is the same: using it")


def checks(version, tag, args, dist):
    print("[1] checks")
    remote = run("git", "config", "--get", "remote.origin.url", check=False)
    if not re.fullmatch(OFFICIAL_ORIGIN, remote.strip(), re.IGNORECASE):
        fail(f"origin is {remote or 'not set'}, not the official repository {OFFICIAL_URL}. "
             "Releases are made only from a clone of it.")
    ok(f"official repository ({remote})")
    if run("git", "rev-parse", "--abbrev-ref", "HEAD") != "main":
        fail("not on main. Releases are made from main: git switch main")
    ok("on main")
    if run("git", "status", "--porcelain"):
        fail("there are uncommitted changes (git status). Commit or stash them first.")
    ok("nothing uncommitted")
    if subprocess.run(["git", "fetch", "-q", "origin", "main"], cwd=REPO).returncode:
        print("  !!   could not fetch origin/main; comparing with the last fetched copy")
    if run("git", "rev-parse", "HEAD") != run("git", "rev-parse", "origin/main"):
        fail("main is not the same as origin/main. Pull or push first, so the release is what GitHub has.")
    ok("same as origin/main")

    src = open(os.path.join(REPO, "desk_critter.pyw"), encoding="utf-8").read()
    m = re.search(r'^VERSION\s*=\s*"([^"]+)"', src, re.M)
    if not m or m.group(1) != version:
        fail(f'desk_critter.pyw says VERSION = "{m.group(1) if m else "?"}", not "{version}". '
             "Update it, commit and push, then run this again.")
    ok(f'VERSION = "{version}"')

    exists = bool(run("git", "tag", "--list", tag))
    if exists and not args.reuse_tag:
        fail(f"{tag} already exists. If an earlier run stopped after tagging, add --reuse-tag.")
    if not exists and args.reuse_tag:
        fail(f"--reuse-tag given, but {tag} does not exist")
    if exists and run("git", "rev-parse", tag + "^{commit}") != run("git", "rev-parse", "HEAD"):
        fail(f"{tag} exists but points at a different commit than HEAD")
    ok(f"{tag} {'exists and points at HEAD' if exists else 'is free'}")

    if run("git", "config", "gpg.format", check=False) != "ssh" or not run("git", "config", "user.signingkey", check=False):
        fail("Git SSH signing is not set up (gpg.format / user.signingkey); see step 1 of the security setup")
    ok("Git SSH signing is set up")

    run_tests()

    minisign = shutil.which("minisign")
    if not minisign:
        fail("minisign not found. Install it (winget install jedisct1.minisign) and reopen PowerShell.")
    if not os.path.isfile(args.minisign_key):
        fail(f"minisign secret key not found: {args.minisign_key} (use --minisign-key)")
    ok(f"minisign and its key found ({args.minisign_key})")

    names = [f"Desk_Critter-{tag}.zip", "SHA256SUMS", "SHA256SUMS.minisig"]
    there = [n for n in names if os.path.exists(os.path.join(dist, n))]
    if there and not (args.reuse_tag and names[2] not in there):      # else: compared with the tag before signing
        fail(f"already in {dist}: {', '.join(there)}. Move or delete them yourself, then run this again.")
    ok(f"output folder: {dist}")
    return minisign, names


def main():
    ap = argparse.ArgumentParser(description="Make a signed Desk Critter release (maintainer only)")
    ap.add_argument("version", help="major.minor, e.g. 3.2 (the minor can go past 9: 3.10)")
    ap.add_argument("--check", help="only run the checks; change nothing", action="store_true")
    ap.add_argument("--reuse-tag", help="the tag already exists from an earlier run", action="store_true")
    ap.add_argument("--minisign-key", default=DEFAULT_KEY, help=f"minisign secret key (default {DEFAULT_KEY})")
    ap.add_argument("--out", help="folder for the release files (default: release_out\\vX.Y next to the repo)")
    args = ap.parse_args()

    version = args.version.lstrip("v")
    if not re.fullmatch(r"\d+\.\d+", version):
        fail(f"'{args.version}' is not major.minor, e.g. 3.2")
    tag = "v" + version
    dist = os.path.abspath(args.out or os.path.join(os.path.dirname(REPO), "release_out", tag))
    minisign, (zip_name, sums_name, sig_name) = checks(version, tag, args, dist)
    if args.check:
        print("\nAll checks passed (--check: nothing was changed).")
        return

    print(f"\n[2] signed tag {tag}")
    if not args.reuse_tag:
        if subprocess.run(["git", "tag", "-s", tag, "-m", f"Desk Critter {version}"], cwd=REPO).returncode:
            fail("git tag -s failed (is ssh-agent running with your key loaded?)")
    good, details = verify_tag(tag)
    if not good:
        fail(f"{tag} does not verify against .github/allowed_signers:\n{details}\n"
             f"Nothing was pushed. To remove the local tag: git tag -d {tag}")
    ok(f"{tag} signature verified")

    print(f"\n[3] {zip_name}")
    os.makedirs(dist, exist_ok=True)
    zip_path = os.path.join(dist, zip_name)
    data = archive(tag)
    write_or_same(zip_path, data)
    digest = hashlib.sha256(data).hexdigest()
    ok(f"{len(data):,} bytes, SHA256 {digest}")

    print(f"\n[4] {sums_name} and {sig_name}")
    sums_path, sig_path = os.path.join(dist, sums_name), os.path.join(dist, sig_name)
    write_or_same(sums_path, f"{digest}  {zip_name}\n".encode("ascii"))
    print("  minisign will ask for its password:")
    if subprocess.run([minisign, "-S", "-s", args.minisign_key, "-m", sums_path, "-x", sig_path,
                       "-t", f"Desk Critter {tag} SHA256SUMS"], cwd=REPO).returncode:
        fail("minisign could not sign (wrong password?). The tag is made; run again with --reuse-tag.")
    r = subprocess.run([minisign, "-V", "-p", MINISIGN_PUB, "-m", sums_path, "-x", sig_path],
                       capture_output=True, cwd=REPO, text=True)
    if r.returncode:
        fail(f"the new signature does not verify against .github/minisign.pub:\n{r.stdout}{r.stderr}")
    ok("SHA256SUMS signature verified against .github/minisign.pub")

    rel = dist
    files = " ".join('"' + os.path.join(rel, n) + '"' for n in (zip_name, sums_name, sig_name))
    print(f"""
[5] Done. Nothing has been pushed yet. To publish:

  git push origin {tag}

  then EITHER with the GitHub CLI:
    gh release create {tag} {files} --verify-tag --title "Desk Critter {version}" --notes "See README: Verify your copy"

  OR on github.com: Releases > Draft a new release > choose tag {tag} > attach these three files from {rel}:
    {zip_name}
    {sums_name}
    {sig_name}
""")


if __name__ == "__main__":
    main()
