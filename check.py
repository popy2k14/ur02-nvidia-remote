#!/usr/bin/env python3
"""Read both firmware banks over SWS and report which one is running + its version.
Read-only; safe. After an OTA the running image alternates between bank 0 (0x00000)
and bank 1 (0x40000); this tells you which is live."""
import argparse, struct, os
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _sws import find_flasher, run

def decode(p1c, p1d):
    c = open(p1c, "rb").read(); d = open(p1d, "rb").read()
    pnp = c[0x80c:0x80c+7]
    if pnp == b"\xff"*7:
        return None
    ver = pnp[5] | (pnp[6] << 8)
    mic = struct.unpack("<H", d[0xfe4:0xfe6])[0]
    low = struct.unpack("<H", d[0xff4:0xff6])[0]
    names = {0x8221: "SEARCH", 0x80cf: "VOICECOMMAND", 0x80b2: "RECORD",
             0x822a: "BOOKMARKS", 0x80cd: "PLAYPAUSE"}
    return dict(pnp=pnp.hex(), ver=ver, mic=names.get(mic, hex(mic)),
                low=names.get(low, hex(low)))

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", required=True)
    ap.add_argument("--flasher")
    a = ap.parse_args()
    f = find_flasher(a.flasher)
    run(f, a.port, "rf", "0x1c000", "0x1000", "chk_b0_1c.bin", activate_ms=8000)
    run(f, a.port, "rf", "0x1d000", "0x1000", "chk_b0_1d.bin")
    run(f, a.port, "rf", "0x5c000", "0x1000", "chk_b1_1c.bin")
    run(f, a.port, "rf", "0x5d000", "0x1000", "chk_b1_1d.bin")
    for name, f1c, f1d in [("Bank 0 @0x00000", "chk_b0_1c.bin", "chk_b0_1d.bin"),
                           ("Bank 1 @0x40000", "chk_b1_1c.bin", "chk_b1_1d.bin")]:
        r = decode(f1c, f1d)
        if r is None:
            print("[%s] empty / erased (FF)" % name)
        else:
            print("[%s] VALID IMAGE" % name)
            print("        PnP %s  version 0x%04x  mic %s  lower %s"
                  % (r["pnp"], r["ver"], r["mic"], r["low"]))
    for t in ("chk_b0_1c.bin","chk_b0_1d.bin","chk_b1_1c.bin","chk_b1_1d.bin"):
        try: os.remove(t)
        except OSError: pass

if __name__ == "__main__":
    main()
