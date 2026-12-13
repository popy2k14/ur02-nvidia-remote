# ur02-nvidia-remote

Make a **Ugoos UR02** Bluetooth remote behave like the genuine **NVIDIA SHIELD
Remote** on a SHIELD TV, so that **holding Volume ramps smoothly over HDMI-CEC**
instead of overshooting — plus working voice search and a free, remappable key.

The fix is a handful of byte patches to the remote's own firmware, applied to a
dump of **your** remote. **No proprietary firmware is distributed here**: you dump
your remote over the chip's SWS debug interface, run the patcher, and flash it
back.

> ⚠️ **This rewrites the firmware of your remote over a wired debug interface.**
> You can brick a remote and recover it only over SWS. Do this only if you are
> comfortable soldering four thin wires and using a serial adapter. Everything
> here is provided as-is, with no warranty. Not affiliated with NVIDIA, Ugoos or
> Telink.

---

## The problem

On a SHIELD TV with volume sent to an AV receiver over **HDMI-CEC**, *holding*
Volume+/- on a UR02 **overshoots**: the level keeps climbing for a moment after
you release. The genuine SHIELD remote ramps cleanly.

### Root cause

Both remotes are BLE-HID and send the same consumer usage for volume. The
difference is on the SHIELD side, keyed to the remote's **USB vendor/product ID**:

* The genuine NVIDIA remote is handled by NVIDIA's own service, which forwards a
  **held** key to CEC as a single continuous *User Control Pressed* (a keep-alive
  roughly every 305 ms, with one *User Control Release* at the end). The receiver
  ramps internally while the key is held.
* The UR02 is handled by the generic Android TV path, which turns a held key into
  **Android key-repeat** (~20/s). Each repeat becomes a CEC *Pressed + Released*
  pair, ~40 CEC messages/s — more than the CEC bus can carry. The backlog drains
  after release, which is the overshoot.

You cannot fix this from the UR02 side by slowing the repeat, because the CEC bus
ceiling (~7-8 taps/s) is below the SHIELD's native ramp speed. **But the SHIELD
routes the fast native behaviour purely by VID/PID.** Give the UR02 the NVIDIA
remote's VID/PID and the SHIELD treats it like its own remote → native-fast
volume, no overshoot.

(An earlier "tap + own slow repeat" firmware patch is documented in the git
history; the VID/PID approach is strictly better and needs no volume patch.)

---

## What the patch changes

| Area | Flash offset | Stock | Patched | Effect |
|------|--------------|-------|---------|--------|
| DIS PnP ID | `0x1c80c` | `01 08 05 80 19 00 00` | `02 55 09 17 72 90 09` | VID/PID → NVIDIA `0955:7217`, version → `0x0990` |
| HID key: mic | `0x1dfe4` | `cf 80` (VOICECOMMAND) | `21 82` (SEARCH) | restores voice search under the NVIDIA identity |
| HID key: lower search | `0x1dff4` | `21 82` (SEARCH, duplicate) | `b2 80` (RECORD) | frees the now-duplicate key for remapping |
| OTA gate | `0x632a` | `0c c1` | `0c 80` | enables firmware OTA (branch made unconditional) |
| OTA gate | `0x7006` | `0a c1` | `0a 80` | enables firmware OTA (second handler) |

Then the firmware's CRC32 trailer (last 4 bytes of the image at `0x1feb4`) is
recomputed. Nothing in the battery, pairing or device-specific area is touched.

**Why these values**

* **VID/PID `0955:7217`** is the genuine NVIDIA SHIELD Remote identity. The SHIELD
  routes *both* fast CEC volume *and* the voice path by exact VID+PID (a different
  PID loses the fast volume). It is **version-independent** — I verified fast
  volume still works at version `0x0990`.
* **Version `0x0990`** is set high so the SHIELD/NVIDIA never offers a remote
  firmware update (it sees ours as newer than anything it ships). Routing does not
  depend on it, so this is safe.
* **mic → SEARCH:** under the NVIDIA identity the mic's VOICECOMMAND usage is
  ignored; `KEY_SEARCH` (`0x0C 0221`) alone drives the standard Google ATVV voice.
* **lower search → RECORD:** making the mic send SEARCH left the remote with two
  SEARCH keys. `KEY_RECORD` (consumer usage `0x0b2`) is mapped by every Android TV
  kernel (unlike newer app-switcher usages) and is free to remap in apps like TV
  Actions Pro / Button Mapper.

> Channel up/down, next/previous track etc. that the UR02 does not have are not a
> firmware matter — remap spare keys (e.g. RECORD) in an app instead.

---

## Hardware

| | |
|---|---|
| MCU | **Telink TLSR8251F512ET48** (512 KB flash, TC32 core) |
| Board | **BT024C-TSL-002 V2.0** |
| Stock fw | versionCode **3761770784** (`0xE0381120`) |

![UR02 PCB overview](images/ur02_pcb_overview.jpg)
![Telink TLSR8251 and the SWS header](images/ur02_pcb_swire_header.jpg)

The 4-pad **COM1** header (bottom-right in the photo above) is, top to bottom:
**TX · GND · PRG(=SWS) · VBAT**.

### Serial adapter

You need a **3.3 V USB-UART** adapter whose TX idles high and that can do
**921600 baud** — a **CP2102** or CH340 works well. A plain FT232RL did **not**
work reliably for me. I used the **CP2102 on a generic ESP32 DevKitV1** as a bare
USB-UART bridge (hold the ESP32 in reset by tying **EN→GND**).

![ESP32 DevKit with CP2102](images/esp32_cp2102_front.jpg)

### Wiring (single-wire SWS)

SWS is half-duplex on one wire (PRG). Join the adapter's **TX through a
1–1.8 kΩ resistor to PRG**, and the adapter's **RX directly to PRG**:

```
Adapter EN  ──── GND             (ESP32 only: keep the ESP held in reset)
Adapter GND ──── UR02 GND
Adapter 3V3 ──── UR02 VBAT        (powers the remote; no battery needed)
Adapter TX ──[1 kΩ]──┐
                     ├─── UR02 PRG  (= SWS)
Adapter RX ──────────┘
```

![ESP32 wiring: EN–GND bridge, TX via 1k, RX to PRG](images/esp32_wiring.jpg)
![Wires on the UR02 COM1 header](images/ur02_swire_connection.jpg)

I powered the remote during flashing from the adapter's **3.3 V → UR02 VBAT**
(no battery in the remote). Take the battery out if one is fitted, so the two
supplies don't fight. When a tool says *Activate*, **press any remote key** to
wake the chip out of deep sleep so SWS can attach.

---

## Software

* **Python 3** with **pyserial** (`pip install pyserial`).
* The **SWS flasher** is **included** at `tools/TLSR825xComFlasher_retry.py`
  (public-domain — see Credits). Nothing extra to download; the scripts find it
  automatically. Use `--flasher /path/to/it.py` only to point at a different one.

All scripts are plain cross-platform Python (Windows/Linux/macOS). On Windows the
port is like `COM12`, on Linux `/dev/ttyUSB0`, on macOS `/dev/tty.SLAB_USBtoUART`.

---

## Step by step

Replace `COM12` with your port.

**1. Dump + validate + build the patched image (once per stock remote):**

```
python prep.py --port COM12 --name 2
```

Press a key at each *Activate*. This dumps the flash twice (must match), checks it
is the supported stock firmware, reads the MAC, saves the backup, and writes the
patched image into `remotes/UR02_2_<MAC>/`.

**2. Flash it:**

```
python flash.py --port COM12 remotes/UR02_2_<MAC>
```

Writes the full bank, erases the OTA scratch bank, reads back and compares. On
`OK`, power-cycle the remote and re-pair it to the SHIELD.

**3. Check what is running (read-only):**

```
python check.py --port COM12
```

Shows which bank is live and its version/keys.

### Build an image from an existing dump

```
python patch.py dump_backup.bin out/            # defaults: version 0x0990, lower=RECORD, OTA on
python patch.py dump.bin out/ --lower bookmarks --version 0x0111 --no-ota
```

Every run writes, into the output folder:

| File | Use |
|------|-----|
| `firmware_0x00000-0x20000.bin` | full bank for the SWS flasher (`flash.py`) |
| `ota_image.bin` | the **patched** image for the updater APK |
| `stock_ota.bin` | **original Ugoos firmware** (stock identity, keys, behaviour) **with only OTA enabled** — flash via the APK to turn the remote back into a plain UR02 (e.g. to leave Shield mode) while keeping OTA usable |
| `sec_*.bin` | individual sectors (not normally needed) |

---

## OTA updates

Once a remote runs this OTA-enabled firmware, further updates can go over the
official **Ugoos "Remote Updater Tool"** app (package
`com.uapplication.remoteupdatertool`, get it from Ugoos — not redistributed here):
pick the local `ota_image.bin` as the update file. No soldering needed.

> ⚠️ **Only ever flash the `ota_image.bin` you built from _this_ remote's own
> dump. Do NOT use the firmware the Ugoos updater offers online / from the Ugoos
> website** — that image is for a different hardware revision and does not match
> this remote. The stock firmware even rejects it, and a wrong/interrupted image
> can brick the remote (recoverable only over SWS).

**Important:** this Telink OTA is a **bank switch**. The new image is written to
the *other* bank (`0x40000`), its boot flag is set, and the previous bank is
erased; the remote then boots the new bank. Each OTA ping-pongs between the two
banks — `check.py` shows which is live.

* After the updater says **success**, **do not pull the battery** — wait ~60 s and
  let it reboot. Interrupting the switch mid-write erases one bank with the other
  not yet valid = a dead remote.
* **Rescue** a failed OTA (or any bad state) over SWS: `python flash.py ...`. It
  writes a full bank and erases the scratch bank, so the remote always comes back.

---

## Reproducing the analysis

* The patch offsets above were found by disassembling the stock image (TC32).
* **OTA gate:** a RAM flag (`0x843187`) is *read* by both OTA handlers but *written
  nowhere* in the stock image, so every OTA is rejected (an `E1` event + BLE
  terminate). The two branch patches force the handlers past the gate.
* **CEC evidence:** `dumpsys hdmi_control` shows the genuine remote emitting one
  held *User Control Pressed* (~305 ms keep-alive) vs. the UR02 emitting
  Pressed/Released pairs per key-repeat.
* **Routing:** confirmed by `getevent -i` (VID/PID of each remote) and by testing
  PID `7218` (lost fast volume) and version `0x0990` (kept it).

![Ugoos updater app showing the stock versionCode](images/updater_app.png)

---

## Credits & license

* **SWS flasher** `tools/TLSR825xComFlasher_retry.py`: based on **pvvx**'s
  `TlsrComSwireWriter` (https://github.com/pvvx/TlsrComSwireWriter), released under
  **The Unlicense** (public domain), with edits by **Aaron Christophel /
  ATCnetz.de** and **Pila**. It is bundled here under those same public-domain
  terms. My only change (version tag `…-ur02retry`): `FlashReadBlock()` retries a
  failed/short read up to 20 times instead of aborting on the first glitch, which
  makes full-flash reads reliable on cheap USB-UART bridges at 921600 baud.
* The **Ugoos "Remote Updater Tool"** APK (used for optional OTA updates) is
  proprietary and is **not** included — get it from Ugoos.
* The scripts and documentation in this repo are MIT-licensed (see `LICENSE`).
* "NVIDIA", "SHIELD", "Ugoos" and "Telink" are trademarks of their owners; this
  project is an independent, unofficial interoperability fix.
