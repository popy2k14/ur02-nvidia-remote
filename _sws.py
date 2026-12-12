"""Shared helper: locate and drive the pvvx TLSR825x SWS flasher.

This project does NOT bundle the flasher. Download it once (see README) and
either put it next to these scripts as 'TLSR825xComFlasher.py' / in ./tools/,
or pass --flasher /path/to/flasher.py.
"""
import os, sys, subprocess, shutil

CANDIDATES = ["TLSR825xComFlasher.py", "TLSR825xComFlasher_retry.py",
              "TlsrComSwireWriter.py", "ComSwireWriter.py"]

def find_flasher(explicit=None):
    if explicit:
        if os.path.isfile(explicit):
            return explicit
        sys.exit("ERROR: --flasher '%s' not found." % explicit)
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, os.path.join(here, "tools"), os.getcwd()):
        for c in CANDIDATES:
            p = os.path.join(base, c)
            if os.path.isfile(p):
                return p
    sys.exit("ERROR: SWS flasher not found. Download pvvx's TlsrComSwireWriter "
             "(see README), place TLSR825xComFlasher.py next to this script "
             "or in ./tools/, or pass --flasher /path/to/it.")

def run(flasher, port, *args, activate_ms=None):
    cmd = [sys.executable, flasher, "-p", port]
    if activate_ms:
        cmd += ["-t", str(activate_ms)]
    cmd += [str(a) for a in args]
    print(">", " ".join(cmd))
    r = subprocess.run(cmd)
    if r.returncode != 0:
        sys.exit("ERROR: flasher command failed (%s). Keep the remote connected "
                 "and check wiring / press a key during Activate." % " ".join(args))

def same_bytes(a, b):
    return open(a, "rb").read() == open(b, "rb").read()
