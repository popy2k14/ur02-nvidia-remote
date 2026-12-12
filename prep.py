#!/usr/bin/env python3
"""Prepare a remote: dump its flash twice (safety), validate it is the supported
stock firmware, read its MAC, back up the dump, and build the patched image.

Run this ONCE per stock remote before the first SWS flash. It reads the full
0x80000 so the device-specific area (0x70000+) is backed up too, but patch.py /
flash.py never write that area, and the backup stays local (git-ignored)."""
import argparse, os, sys, struct, subprocess

SUPPORTED_VERSIONCODE = 0xE0381120  # stock fw this project was reversed on

def read_versioncode(img):
    # versionCode is stored big-endian inside the version reply; in the image the
    # 4 bytes live right before the DIS firmware-revision marker. We validate via
    # patch.py's stricter checks; here we only sanity-read for the message.
    return None

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", required=True)
    ap.add_argument("--name", required=True, help="short label, e.g. 2")
    ap.add_argument("--flasher")
    ap.add_argument("--version", default="0x0990")
    ap.add_argument("--lower", default="record")
    ap.add_argument("--no-ota", action="store_true")
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    from _sws import find_flasher, run, same_bytes
    f = find_flasher(a.flasher)

    run(f, a.port, "rf", "0", "0x80000", "tmp_a.bin", activate_ms=8000)
    run(f, a.port, "rf", "0", "0x80000", "tmp_b.bin", activate_ms=8000)
    if not same_bytes("tmp_a.bin", "tmp_b.bin"):
        sys.exit("ERROR: the two dumps differ (flaky read). Run prep.py again.")

    mac = open("tmp_a.bin", "rb").read()[0x76000:0x76006][::-1]
    macs = "_".join("%02X" % b for b in mac)
    outdir = os.path.join(here, "remotes", "UR02_%s_%s" % (a.name, macs))
    os.makedirs(outdir, exist_ok=True)
    os.replace("tmp_a.bin", os.path.join(outdir, "dump_backup.bin"))
    os.remove("tmp_b.bin")

    # Build the patched image from this dump. patch.py validates it is stock fw.
    cmd = [sys.executable, os.path.join(here, "patch.py"),
           os.path.join(outdir, "dump_backup.bin"), outdir,
           "--version", a.version, "--lower", a.lower]
    if a.no_ota:
        cmd.append("--no-ota")
    if subprocess.run(cmd).returncode != 0:
        sys.exit("ERROR: patch step failed (dump is not the supported stock firmware?).")

    print("\n*** Ready. MAC %s" % macs.replace("_", ":"))
    print("    Now flash:  python flash.py --port %s %s" % (a.port, outdir))

if __name__ == "__main__":
    main()
