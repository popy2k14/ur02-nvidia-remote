#!/usr/bin/env python3
"""Write a patched firmware to a UR02 over SWS and verify.

Writes the FULL bank 0 (0x00000-0x20000) and erases bank 1 (0x40000-0x60000, the
OTA scratch bank) so the remote always boots the image we just wrote, regardless
of any prior OTA state. The device-specific area at 0x70000 is never touched."""
import argparse, os, sys
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _sws import find_flasher, run, same_bytes

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", help="folder containing firmware_0x00000-0x20000.bin")
    ap.add_argument("--port", required=True)
    ap.add_argument("--flasher")
    a = ap.parse_args()
    img = os.path.join(a.folder, "firmware_0x00000-0x20000.bin")
    if not os.path.isfile(img):
        sys.exit("ERROR: %s not found. Run patch.py / prep.py first." % img)
    f = find_flasher(a.flasher)
    print("=== Writing full bank 0 - press a remote key during 'Activate' ===")
    run(f, a.port, "wf", "0", img, activate_ms=8000)
    print("=== Erasing bank 1 / OTA scratch (0x40000-0x60000) ===")
    run(f, a.port, "es", "0x40000", "0x20000")
    print("=== Verify: read back 128 KB and compare ===")
    vfy = os.path.join(a.folder, "verify.bin")
    run(f, a.port, "rf", "0", "0x20000", vfy)
    if same_bytes(vfy, img):
        os.remove(vfy)
        print("\n*** OK: flash matches exactly. Power-cycle, then re-pair. ***")
    else:
        print("\n*** MISMATCH! Keep the remote connected; see verify.bin. ***")
        sys.exit(1)

if __name__ == "__main__":
    main()
