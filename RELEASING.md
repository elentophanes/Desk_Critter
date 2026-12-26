# How releases are made

This page describes how each Desk Critter release is published, so you can see what the signatures cover and
check a release yourself. To simply check a download, see [Verify your copy](README.md#verify-your-copy) in the
README.

The only official source is **<https://github.com/elentophanes/Desk_Critter>**.

## The steps

Each version is merged into `main` by pull request. `main` accepts only signed commits, and its history can't be
rewritten. The maintainer then runs [`tools/release.py`](tools/release.py) in a clone of this repository, which:

1. **checks** that the clone is this repository, on `main`, with nothing uncommitted, identical to GitHub; that the
   version number in `desk_critter.pyw` matches; and that `diag/check.py` and `diag/test_security.py` pass
2. makes the **signed tag** `vX.Y` with the maintainer's SSH signing key, and checks it against
   `.github/allowed_signers`
3. builds **`Desk_Critter-vX.Y.zip`** from that tag with `git archive`. The ZIP holds exactly the files in the tag,
   byte for byte, with the line endings stored in the repository, whichever computer builds it
4. writes **`SHA256SUMS`** (the ZIP's SHA-256 checksum) and signs it with **minisign**: `SHA256SUMS.minisig`

The tag is pushed and the three files are attached to a
[GitHub Release](https://github.com/elentophanes/Desk_Critter/releases). Release tags are protected: once
published, they can't be moved to other code or deleted.

| Key | Signs | Public key |
|---|---|---|
| SSH signing key | tags (and commits) | `.github/allowed_signers`, fingerprint `SHA256:VUgJ7a7SdifPhPjMgiIiQRGQhg7NM+xTNrEQUHKVDtw`; also listed at <https://api.github.com/users/elentophanes/ssh_signing_keys> |
| minisign key | `SHA256SUMS` | `.github/minisign.pub`: `RWTM6pijKLU/GohkVvpcjRJVNVfF11xmboP51RVPN2KNBWw1AZHBbgOY` |

## Rebuild a release ZIP yourself

Because the ZIP is made from the signed tag, you can make it again and compare. This checks the ZIP without
relying on the minisign signature at all. You need Git, plus `ssh-keygen` for the tag check (included with
Windows 10/11 and macOS). Replace `v3.3` with the version you downloaded, and run this in the folder that holds
the downloaded `Desk_Critter-v3.3.zip`.

**Windows (PowerShell):**

```powershell
git clone https://github.com/elentophanes/Desk_Critter dc-rebuild
git -C dc-rebuild -c gpg.ssh.allowedSignersFile=.github/allowed_signers -c gpg.ssh.program=ssh-keygen verify-tag v3.3
git -C dc-rebuild -c core.autocrlf=false archive --format=zip --prefix=Desk_Critter-v3.3/ -o ..\rebuilt.zip v3.3

Expand-Archive Desk_Critter-v3.3.zip -DestinationPath released
Expand-Archive rebuilt.zip -DestinationPath rebuilt
git -c core.autocrlf=false diff --no-index --stat released rebuilt
if ($LASTEXITCODE -eq 0) { "SAME: the release ZIP matches the signed tag" } else { "DIFFERENT: don't use this ZIP" }
```

**macOS / Linux (Terminal):**

```bash
git clone https://github.com/elentophanes/Desk_Critter dc-rebuild
git -C dc-rebuild -c gpg.ssh.allowedSignersFile=.github/allowed_signers -c gpg.ssh.program=ssh-keygen verify-tag v3.3
git -C dc-rebuild -c core.autocrlf=false archive --format=zip --prefix=Desk_Critter-v3.3/ -o ../rebuilt.zip v3.3

unzip -q Desk_Critter-v3.3.zip -d released
unzip -q rebuilt.zip -d rebuilt
git -c core.autocrlf=false diff --no-index --stat released rebuilt \
  && echo "SAME: the release ZIP matches the signed tag" || echo "DIFFERENT: don't use this ZIP"
```

`verify-tag` must report a good signature with the fingerprint above. The comparison prints nothing before
`SAME` when every file matches; otherwise it lists the files that differ. Compare the unpacked files, not the two
ZIP files themselves: different Git versions can compress the same files slightly differently.

**v3.2 only:** its ZIP was built with Windows line endings in the text files. Add `--ignore-cr-at-eol` after
`--stat` when checking v3.2; releases from v3.3 on match exactly.

## Reporting a problem

If a check fails, or you find a copy that claims to be Desk Critter but doesn't match a signed release, please
report it privately: see [SECURITY.md](SECURITY.md).
