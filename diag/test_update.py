# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Tests for "Check for updates": the secure connection settings and the messages. Nothing goes online
unless you ask for it, and your real critter isn't touched.

    py diag\\test_update.py              (macOS: python3 diag/test_update.py)
    py diag\\test_update.py --online     also really asks GitHub for the newest version

Prints PASS/FAIL per check; exit code 0 when all pass. Standard library only.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import importlib.machinery
import importlib.util
import os
import ssl
import sys
import types
import urllib.error

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"   ({detail})" if detail != "" and not ok else ""))


sys.modules["tkinter"] = types.ModuleType("tkinter")
sys.modules["tkinter"].ROUND = "round"
loader = importlib.machinery.SourceFileLoader("desk_critter", os.path.join(REPO, "desk_critter.pyw"))
dc = importlib.util.module_from_spec(importlib.util.spec_from_loader("desk_critter", loader))
loader.exec_module(dc)
dc.DEBUG_LOG = False
from platforms import _base                                            # noqa: E402

# Two throw-away certificates made for this test (public parts only; their keys were deleted).
EXPIRED = """-----BEGIN CERTIFICATE-----
MIIBhTCCASugAwIBAgIUQwMwVimIod8CzyTBzQiJ9yIiQR8wCgYIKoZIzj0EAwIw
EDEOMAwGA1UEAwwFUm9vdDEwHhcNMjAwMTAxMDAwMDAwWhcNMjEwMTAxMDAwMDAw
WjAQMQ4wDAYDVQQDDAVSb290MjBZMBMGByqGSM49AgEGCCqGSM49AwEHA0IABGVW
GUuZYUp672nZofaAOoyH6dRg0TnKpVC43hOV42VjLv1lpXjbANC98XxihGvZgovd
gAgxYTnnzKqnQ0g2++GjYzBhMA8GA1UdEwEB/wQFMAMBAf8wDgYDVR0PAQH/BAQD
AgEGMB0GA1UdDgQWBBQSCofdcg5gkgvrT1WMIs6iA9MiWTAfBgNVHSMEGDAWgBRE
dD7H4vnjJkC95iYOtLiJnwo5eDAKBggqhkjOPQQDAgNIADBFAiEA1A9hbDG2QpH/
ijwOzZp6GlbvXXHYI0D7FMI5fSkNthQCIFaUUCDn8sciEEa63y49r5KQfT/k1eg2
Lbd3LUQVFmUx
-----END CERTIFICATE-----
"""
VALID = """-----BEGIN CERTIFICATE-----
MIIBZTCCAQygAwIBAgIUNrgRL8RnIDcEXZEzAEJQc0v6wVYwCgYIKoZIzj0EAwIw
EDEOMAwGA1UEAwwFUm9vdDEwIBcNMjAwMTAxMDAwMDAwWhgPMjEyMDAxMDEwMDAw
MDBaMBAxDjAMBgNVBAMMBVJvb3QxMFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAE
9/exPRIwcHevw/LTyQ0oHFRp3lLUxQY8Yb2X/QPeDrXDIOopDu1c/iY+u0T0QRFb
oyrXaBZAJWf7OsV9KRf/QKNCMEAwDwYDVR0TAQH/BAUwAwEB/zAOBgNVHQ8BAf8E
BAMCAQYwHQYDVR0OBBYEFER0Psfi+eMmQL3mJg60uImfCjl4MAoGCCqGSM49BAMC
A0cAMEQCIHpMSjymve2HOuRDkBgDZzS9ahiqJ0nSUHxwZ49EvtrLAiBj/in0Dnc9
GP3Liq2bEaMeYeMTMIQkTI5C6P64eo/1Mg==
-----END CERTIFICATE-----
"""


def expired_in(context):
    return [c for c in context.get_ca_certs() if ssl.cert_time_to_seconds(c["notAfter"]) < dc.time.time()]


def as_strict(context, like):
    """Everything is still checked, exactly as in Python's own secure settings."""
    return (context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
            and context.verify_flags == like.verify_flags and context.options == like.options
            and context.minimum_version == like.minimum_version)


# ---------- the secure connection ----------
default = ssl.create_default_context()
both = ssl.create_default_context(cadata=EXPIRED + VALID)
fixed = _base.without_expired(both)
check("an expired certificate is left out, a valid one stays",
      fixed.get_ca_certs(binary_form=True) == [ssl.PEM_cert_to_DER_cert(VALID)])
check("nothing else changes: certificates and names are still checked", as_strict(fixed, default))
only_valid = ssl.create_default_context(cadata=VALID)
check("nothing expired: the settings are left alone", _base.without_expired(only_valid) is only_valid)
only_expired = ssl.create_default_context(cadata=EXPIRED)
check("everything expired: left alone too, so the check fails instead of trusting nothing",
      _base.without_expired(only_expired) is only_expired)
real = dc.plat.tls_context()
check("the critter's own settings are just as strict", as_strict(real, default))
if sys.platform == "win32":
    check("and hold no expired certificate from the Windows store", expired_in(real) == [])
    check("but every valid one", len(real.get_ca_certs()) == len(default.get_ca_certs()) - len(expired_in(default)))
else:
    print("skipped: the Windows certificate store (not on this system)")

used = {}


def urlopen(req, timeout=None, context=None):
    used.update(context=context, url=req.full_url)
    raise urllib.error.URLError("stop here")


original, dc.urllib.request.urlopen = dc.urllib.request.urlopen, urlopen
try:
    dc.latest_version()
except urllib.error.URLError:
    pass
dc.urllib.request.urlopen = original
check("the update check uses them, over https", used["url"].startswith("https://api.github.com/")
      and isinstance(used["context"], ssl.SSLContext) and as_strict(used["context"], default))

# ---------- the messages ----------
bad_cert = ssl.SSLCertVerificationError(1, "certificate verify failed")
bad_cert.verify_message = "certificate has expired"
text = dc.update_error_text(urllib.error.URLError(bad_cert))
check("a certificate problem is called that", "could not be verified" in text and "certificate has expired" in text, text)
check("and not 'no connection'", "No connection" not in text)
text = dc.update_error_text(urllib.error.URLError(ssl.SSLError(1, "handshake failure")))
check("another secure-connection problem too", "secure connection" in text and "No connection" not in text, text)
for error in (urllib.error.URLError(OSError("getaddrinfo failed")), TimeoutError(), ConnectionResetError()):
    check(f"{type(error).__name__}: no connection", dc.update_error_text(error).startswith("No connection"))
for code, words in ((404, "didn't find"), (403, "limiting"), (500, "(500)")):
    check(f"HTTP {code} keeps its own message",
          words in dc.update_error_text(urllib.error.HTTPError("https://x", code, "", {}, None)))
check("an unexpected answer keeps its own message", "wasn't what was expected" in dc.update_error_text(ValueError()))

if "--online" in sys.argv:
    try:
        newest = dc.latest_version()
        check(f"GitHub answers: the newest version is {newest}", dc.version_key(newest))
    except Exception as e:
        check("GitHub answers", False, repr(e))

print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)
