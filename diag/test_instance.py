# Desk_Critter — https://github.com/elentophanes/Desk_Critter
# Copyright (c) 2026 Elentophanes and contributors
# Licensed under the PolyForm Noncommercial License 1.0.0 (see LICENSE).
# Commercial use requires a separate license — see COMMERCIAL.md.
# Required Notice: Copyright (c) 2026 Elentophanes (https://github.com/elentophanes/Desk_Critter)
"""
Tests that only one critter runs at a time. No screen needed, and it does NOT touch your real
critter: it runs the real start-up code with a stand-in window and a temporary home folder.

    py diag\\test_instance.py          (macOS: python3 diag/test_instance.py)

Prints PASS/FAIL per check; exit code 0 when all pass. Standard library only.
"""

__author__ = "Elentophanes"
__project_id__ = "6075ff8b1744"
import os
import shutil
import subprocess
import sys
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp(prefix="critter_instance_test_")
env = dict(os.environ, HOME=tmp, USERPROFILE=tmp)
lock_path = os.path.join(tmp, ".desk-critter", "critter.lock")
results = []

# The real desk_critter.pyw main(), but the window is replaced by "say hello and wait"
CRITTER = r"""
import importlib.machinery, importlib.util, sys, types
stub = types.ModuleType("tkinter"); stub.ROUND = "round"; sys.modules["tkinter"] = stub
loader = importlib.machinery.SourceFileLoader("desk_critter", sys.argv[1])
dc = importlib.util.module_from_spec(importlib.util.spec_from_loader("desk_critter", loader))
sys.dont_write_bytecode = True
loader.exec_module(dc)
dc.DEBUG_LOG = False
class Window:
    def __init__(self, name): pass
    def run(self):
        print("RUNNING", flush=True)
        sys.stdin.readline()
dc.DeskCritter = Window
sys.argv = ["desk_critter.pyw"]
dc.main()
"""


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"   ({detail})" if detail and not ok else ""))


def start():
    return subprocess.Popen([sys.executable, "-c", CRITTER, os.path.join(REPO, "desk_critter.pyw")], stdin=subprocess.PIPE,
                            env=env, stdout=subprocess.PIPE, text=True)


first = start()
check("the first critter starts", first.stdout.readline().strip() == "RUNNING")
second = start()
out, _ = second.communicate(timeout=20)
check("a second one says so and stops", "already running" in out and "RUNNING" not in out and second.returncode == 0,
      (out, second.returncode))
check("the first one is still running", first.poll() is None)

late = start()                                  # started while the first is closing (within 2 s)
time.sleep(0.7)
first.communicate("quit\n", timeout=20)
check("one started just as the old one closes takes over", late.stdout.readline().strip() == "RUNNING")

late.kill()                                     # as in a crash: no clean-up
late.communicate(timeout=20)
check("the lock file is left behind", os.path.exists(lock_path))
again = start()
check("after a crash the next critter starts normally", again.stdout.readline().strip() == "RUNNING")
again.communicate("quit\n", timeout=20)

shutil.rmtree(tmp, ignore_errors=True)
os.makedirs(tmp)
open(os.path.join(tmp, ".desk-critter"), "w").close()       # the folder can't be made: a file is in the way
odd = start()
check("if locking isn't possible the critter still starts", odd.stdout.readline().strip() == "RUNNING")
odd.communicate("quit\n", timeout=20)

shutil.rmtree(tmp, ignore_errors=True)
print(f"\n{sum(results)} of {len(results)} checks passed")
sys.exit(0 if all(results) else 1)
