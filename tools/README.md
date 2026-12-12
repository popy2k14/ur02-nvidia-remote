# SWS flasher

`TLSR825xComFlasher_retry.py` is **included** here (public domain) and is used by
`prep.py`, `flash.py` and `check.py` automatically — you don't need to download
anything.

* Based on **pvvx**'s `TlsrComSwireWriter` (https://github.com/pvvx/TlsrComSwireWriter),
  released under **The Unlicense**, with edits by Aaron Christophel (ATCnetz.de)
  and Pila.
* Local change (`…-ur02retry`): read operations retry up to 20 times instead of
  aborting on the first glitch, for reliable full-flash reads on cheap USB-UART
  bridges (e.g. a generic ESP32 CP2102) at 921600 baud.

To use a different flasher, pass `--flasher /path/to/flasher.py` to the scripts.

> The Ugoos "Remote Updater Tool" APK (for optional OTA) is proprietary and is
> **not** stored here — get it from Ugoos.
