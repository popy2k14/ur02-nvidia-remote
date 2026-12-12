# Put the SWS flasher here

This project does not bundle the flasher. Download **pvvx**'s `TlsrComSwireWriter`
and place its flasher script here as `TLSR825xComFlasher.py`:

    https://github.com/pvvx/TlsrComSwireWriter

Alternatively pass `--flasher /path/to/flasher.py` to prep.py / flash.py / check.py.
Files matching the flasher names are git-ignored so it is never republished.
