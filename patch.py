#!/usr/bin/env python3
"""
UR02 firmware patcher.

Reads YOUR OWN 512 KB SWS flash dump of a Ugoos UR02 remote and produces a
patched firmware image you flash back via SWS. No proprietary firmware is
shipped with this project: every byte comes from your own dump.

Patches (all applied to the running image at flash offset 0x00000):
  * DIS PnP ID @0x1c80c : vendor/product -> NVIDIA Shield Remote (0x0955/0x7217),
                          version -> configurable (default 0x0990)
  * HID key @0x1dfe4     : microphone  0x80cf (VOICECOMMAND) -> 0x8221 (SEARCH)
  * HID key @0x1dff4     : lower search 0x8221 -> 0x80b2 (RECORD, free/remappable)
  * OTA gate @0x632a     : 0x0cc1 -> 0x0c80  (branch unconditional -> OTA enabled)
  * OTA gate @0x7006     : 0x0ac1 -> 0x0a80  (branch unconditional -> OTA enabled)
Finally the firmware CRC32 trailer is recomputed.

Verified for stock firmware versionCode 3761770784 (0xE0381120),
chip TLSR8251F512ET48, board BT024C-TSL-002 V2.0.
"""
import sys, struct, binascii, argparse, os

IMG_LEN      = 0x1feb4           # running image length (incl. 4-byte CRC32 trailer)
FLAG_OFF     = 0x8              # "KNLT" image flag
PNP_OFF      = 0x1c80c
MIC_OFF      = 0x1dfe4
LOWER_OFF    = 0x1dff4
GATE1_OFF    = 0x632a
GATE2_OFF    = 0x7006
MANAGED_SECTORS = [0x0, 0x6000, 0x7000, 0x10000, 0x1c000, 0x1d000, 0x1f000]
SECTOR = 0x1000

STOCK_PNP  = bytes.fromhex("01080580190000")  # src1 vid0508 pid1980 ver0000
STOCK_MIC  = bytes([0xcf, 0x80])
STOCK_LOW  = bytes([0x21, 0x82])
STOCK_G1   = bytes([0x0c, 0xc1])
STOCK_G2   = bytes([0x0a, 0xc1])

def crc32(buf):
    return binascii.crc32(buf) ^ 0xffffffff

def expect(img, off, want, name):
    got = img[off:off+len(want)]
    if got != want:
        raise SystemExit("ERROR: %s at 0x%x = %s, expected %s. "
                         "This dump does not match the supported stock firmware."
                         % (name, off, got.hex(), want.hex()))

def build_lower(code):
    table = {"record":0x80b2, "bookmarks":0x822a, "search":0x8221,
             "playpause":0x80cd, "guide":0x808d}
    if code in table: return table[code]
    return int(code, 0)  # allow raw hex like 0x80b2

def main():
    ap = argparse.ArgumentParser(description="Patch a UR02 flash dump.")
    ap.add_argument("dump", help="your 512 KB SWS dump (e.g. dump.bin)")
    ap.add_argument("out",  help="output folder for the patched image + sectors")
    ap.add_argument("--version", default="0x0990",
                    help="DIS PnP product version (default 0x0990, avoids NVIDIA update popup)")
    ap.add_argument("--lower", default="record",
                    help="lower search key: record|bookmarks|search|playpause|guide or raw usage (default record)")
    ap.add_argument("--no-ota", action="store_true", help="leave the OTA gate closed")
    args = ap.parse_args()

    raw = open(args.dump, "rb").read()
    if len(raw) < IMG_LEN:
        raise SystemExit("ERROR: dump is only 0x%x bytes, need at least 0x%x." % (len(raw), IMG_LEN))
    img = bytearray(raw[:IMG_LEN])

    expect(img, FLAG_OFF, b"KNLT", "image flag")
    # sanity: recompute the stock CRC so we know the dump is a clean image
    if crc32(img[:-4]) != struct.unpack("<I", img[-4:])[0]:
        raise SystemExit("ERROR: dump firmware CRC mismatch - not a clean image (OTA'd remote? re-dump the running bank).")
    expect(img, PNP_OFF, STOCK_PNP, "PnP ID")
    expect(img, MIC_OFF, STOCK_MIC, "mic key")
    expect(img, LOWER_OFF, STOCK_LOW, "lower key")
    expect(img, GATE1_OFF, STOCK_G1, "OTA gate 1")
    expect(img, GATE2_OFF, STOCK_G2, "OTA gate 2")

    stock_img = bytes(img)  # pristine stock image, before any patch

    ver = int(args.version, 0)
    img[PNP_OFF:PNP_OFF+7] = bytes([0x02, 0x55, 0x09, 0x17, 0x72, ver & 0xff, (ver >> 8) & 0xff])
    img[MIC_OFF:MIC_OFF+2]   = struct.pack("<H", 0x8221)
    img[LOWER_OFF:LOWER_OFF+2] = struct.pack("<H", build_lower(args.lower))
    if not args.no_ota:
        img[GATE1_OFF:GATE1_OFF+2] = bytes([0x0c, 0x80])
        img[GATE2_OFF:GATE2_OFF+2] = bytes([0x0a, 0x80])
    struct.pack_into("<I", img, len(img)-4, crc32(img[:-4]))

    os.makedirs(args.out, exist_ok=True)
    # full bank image 0x0..0x20000 (image + 0xff padding) for flashing + verify
    full = bytearray(raw[:0x20000]) if len(raw) >= 0x20000 else bytearray(img) + b"\xff" * (0x20000 - len(img))
    full[:len(img)] = img
    for i in range(len(img), 0x20000):
        full[i] = 0xff
    open(os.path.join(args.out, "firmware_0x00000-0x20000.bin"), "wb").write(full)
    for s in MANAGED_SECTORS:
        open(os.path.join(args.out, "sec_%05x.bin" % s), "wb").write(full[s:s+SECTOR])
    # OTA image = just the running image (what the updater APK expects)
    open(os.path.join(args.out, "ota_image.bin"), "wb").write(bytes(img))

    # stock_ota.bin = the ORIGINAL firmware (stock identity, keys, behaviour) with
    # ONLY the OTA gate opened. Flash it via the updater APK to turn a remote back
    # into a plain Ugoos UR02 while keeping OTA usable (e.g. to leave Shield mode).
    stock_ota = bytearray(stock_img)
    stock_ota[GATE1_OFF:GATE1_OFF+2] = bytes([0x0c, 0x80])
    stock_ota[GATE2_OFF:GATE2_OFF+2] = bytes([0x0a, 0x80])
    struct.pack_into("<I", stock_ota, len(stock_ota)-4, crc32(stock_ota[:-4]))
    open(os.path.join(args.out, "stock_ota.bin"), "wb").write(bytes(stock_ota))

    print("OK. Images written to %s" % args.out)
    print("  patched  : PnP %s  version 0x%04x  mic 0x%04x  lower 0x%04x  OTA %s"
          % (img[PNP_OFF:PNP_OFF+7].hex(), ver,
             struct.unpack("<H", img[MIC_OFF:MIC_OFF+2])[0],
             struct.unpack("<H", img[LOWER_OFF:LOWER_OFF+2])[0],
             "CLOSED" if args.no_ota else "OPEN"))
    print("             -> firmware_0x00000-0x20000.bin (SWS), ota_image.bin (APK)")
    print("  stock_ota: original Ugoos firmware + OTA enabled -> stock_ota.bin (APK)")
    print("  CRC32 ok for both.")

if __name__ == "__main__":
    main()
