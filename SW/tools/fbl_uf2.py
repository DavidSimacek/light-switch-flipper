#!/usr/bin/env python3
"""Make the UF2 files for installing MCUboot builds over USB.

Run by the sysbuild step in sysbuild/CMakeLists.txt; see
docs/fbl-over-ble.md. Writes into --out-dir:

  lsf-update.uf2  the signed app only (slot 0). For a USB update when
                  MCUboot is already on the board.
  lsf-full.uf2    MCUboot and the signed app in one file. For the first
                  install and for recovery.

The XIAO's UF2 bootloader writes a file's blocks and resets after each copy,
so the full install has to be one file: MCUboot alone would start with no
app to boot.

Both files also blank the last sector of slot 0, where MCUboot keeps the
image's swap state (trailer). A USB copy only writes the image, so an old
trailer could otherwise survive it and make MCUboot revert. Without a
trailer MCUboot boots slot 0 as confirmed.

Slot 1's trailer (0xEB000) is left alone: the XIAO's UF2 bootloader keeps
0xEA000-0xEC000 for itself, drops blocks there, and then never sees the
file as complete, so it doesn't reset into the new firmware (seen on the
board). A stale slot 1 trailer is harmless: once an image is confirmed,
src/fbl.c erases slot 1, and a pending update left there is a signed,
newer image that MCUboot tests like any other.
"""

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from intelhex import IntelHex


SECTOR = 0x1000  # nRF52840 flash erase block
ERASED = 0xFF


def slot(dts_text, label):
    """(address, size) of a partition, from the app's final zephyr.dts."""
    m = re.search(label + r": partition@[0-9a-f]+ \{[^}]*?reg = < (0x[0-9a-f]+) (0x[0-9a-f]+) >",
                  dts_text)
    if not m:
        sys.exit(f"fbl_uf2: {label} not found in zephyr.dts")
    return int(m.group(1), 16), int(m.group(2), 16)


def blank_trailers(ih, dts_text):
    for label in ("slot0_partition",):
        addr, size = slot(dts_text, label)
        last = addr + size - SECTOR
        # The image must end before the trailer sector (MCUboot needs it).
        for start, end in ih.segments():
            if start < last + SECTOR and end > last:
                sys.exit(f"fbl_uf2: image reaches the trailer of {label}")
        for a in range(last, last + SECTOR):
            ih[a] = ERASED


def to_uf2(uf2conv, family, hex_path, out_path):
    subprocess.run(
        [sys.executable, uf2conv, "-c", "-f", family, "-o", str(out_path),
         str(hex_path)],
        check=True, stdout=subprocess.DEVNULL)
    print(f"fbl_uf2: wrote {out_path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--uf2conv", required=True, help="Zephyr's uf2conv.py")
    ap.add_argument("--family", required=True, help="UF2 family ID")
    ap.add_argument("--boot", required=True, type=Path, help="MCUboot hex")
    ap.add_argument("--app", required=True, type=Path, help="signed app hex")
    ap.add_argument("--dts", required=True, type=Path, help="app's zephyr.dts")
    ap.add_argument("--out-dir", required=True, type=Path)
    args = ap.parse_args()

    dts_text = args.dts.read_text(encoding="utf-8")

    update = IntelHex(str(args.app))
    blank_trailers(update, dts_text)

    full = IntelHex()
    for part in (args.boot, args.app):
        # overlap="error": the two images must never share an address.
        full.merge(IntelHex(str(part)), overlap="error")
    blank_trailers(full, dts_text)

    with tempfile.TemporaryDirectory() as tmp:
        for name, ih in (("lsf-update", update), ("lsf-full", full)):
            hex_path = Path(tmp) / f"{name}.hex"
            ih.write_hex_file(str(hex_path))
            to_uf2(args.uf2conv, args.family, hex_path, args.out_dir / f"{name}.uf2")


if __name__ == "__main__":
    main()
