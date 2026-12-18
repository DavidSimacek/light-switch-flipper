# Firmware update over Bluetooth (FBL / BLE DFU)

Status: **working on the board** (2026-12-07). USB install, first boot through MCUboot, a
BLE update with test boot and self-confirm, and the downgrade refusal are tested. Still open:
rollback of a bad image (see [Open points](#open-points)).

The device sits sealed behind the cover with no USB access, so new firmware has to arrive
over the air. Zephyr's standard stack does this: **MCUboot** (bootloader) and **MCUmgr/SMP
over BLE** (update protocol). Both come with upstream Zephyr 4.4.

## Two bootloaders, one boot chain

The board keeps the factory **UF2 bootloader** and gains **MCUboot**. They don't compete:
they run one after the other at every boot, and each one is a different way in.

```mermaid
flowchart LR
    P([power on / reset]) --> U["UF2 bootloader<br/>0xF4000 · factory"]
    U -- "double-tap reset" --> D[["USB drive<br/>copy a .uf2"]]
    U -- "normal boot" --> M["MCUboot<br/>0x27000 · new"]
    M -- "signature OK" --> A["firmware<br/>slot 0 · 0x33000"]
    A -. "BLE update (SMP)<br/>writes slot 1" .-> S[("slot 1")]
    S -. "next boot: swap" .-> M
```

| | UF2 bootloader | MCUboot |
|---|---|---|
| Where | `0xF4000`, factory | `0x27000` |
| Runs | first, on every boot | second, started by the UF2 bootloader |
| Normal boot | hands over at once | checks the signature, starts slot 0 |
| Update path | USB drive after a double-tap reset | BLE (SMP), bonded phone only |
| Signature check | no | yes, our ECDSA P-256 key |
| Rollback | no | yes |
| Needs the cover off | yes | no |

The UF2 bootloader sits above MCUboot. Over USB it can overwrite anything, MCUboot
included, so the cable is always the way back from a broken image or a lost key. That
also explains why USB has no signature check: having the board in your hands is the
access control.

The UF2 bootloader also has a BLE update mode of its own. It accepts unsigned images
and has no access control, so **we don't use it**. It's only active in bootloader mode,
which needs a double-tap on the reset button (cover off) or the firmware asking for it,
and ours never asks.

## Flash layout

![Flash map](fbl-flash-map.svg)

| Address | Size | Partition | Notes |
|---|---|---|---|
| `0x00000` | 156 kB | reserved | SoftDevice area (MBR), not touched |
| `0x27000` | 48 kB | `boot_partition` | MCUboot, ~29 kB used |
| `0x33000` | 368 kB | `slot0_partition` | running firmware, ~198 kB used (1.1.0) |
| `0x8F000` | 372 kB | `slot1_partition` | incoming update. One 4 kB sector more than slot 0, needed by *swap using offset* |
| `0xEC000` | 32 kB | `storage_partition` | settings: config and BLE bonds. Unchanged, so they survive updates |
| `0xF4000` | 48 kB | `uf2_partition` | UF2 bootloader, read-only |

Source: `boards/xiao_ble_fbl_partitions.dtsi`. It is shared by the app
(`boards/xiao_ble.overlay`, runs from slot 0) and MCUboot (`sysbuild/mcuboot.overlay`, runs
from `boot_partition`), so the two can never disagree on an address. It replaces the board's
788 kB "Application" partition. The 2 MB QSPI flash is not used.

## Update over BLE, step by step

```mermaid
sequenceDiagram
    autonumber
    actor U as You
    participant P as Phone<br/>(nRF Connect Device Manager)
    participant A as Firmware<br/>(slot 0, old)
    participant M as MCUboot
    participant F as Flash

    U->>P: pick device + zephyr.signed.bin
    P->>A: connect, encrypt with the passkey bond
    Note over A: SMP needs an authenticated link:<br/>no bond, no access
    P->>A: SMP image upload, first chunk (image header)
    alt version not higher than the running one
        A-->>P: refused (no downgrades)
    end
    loop image chunks
        P->>A: SMP image upload
        A->>F: write slot 1
    end
    Note over A,F: switch keeps working during upload
    P->>A: SMP image test (hash)
    A->>F: mark slot 1 "test"
    P->>A: SMP reset
    A->>M: reboot
    M->>F: check slot 1 signature (our key)
    alt signature bad or missing
        M->>A: start the old firmware, nothing changed
    else signature good
        M->>F: swap slot 0 and slot 1
        M->>A: start the NEW firmware (test mode)
        A->>A: servo, config and BLE come up?
        alt healthy
            Note over A: wait 30 s
            A->>F: confirm image (kept for good)
            A->>F: erase the old image in slot 1
        else unhealthy, crash or power cut
            A->>M: reboot
            M->>F: swap back
            M->>A: start the old firmware again
        end
    end
```

- **Rollback**: a new image runs in test mode until it confirms itself (`src/fbl.c`).
  Confirmation comes 30 s after a healthy boot, meaning the servo, config and BLE all came up.
  Unhealthy at boot: the firmware reboots and MCUboot puts the old image back. A crash
  or power cut before the confirmation gives the same result. A hang without a crash is
  not caught (no watchdog yet).
- **Power cut during the swap**: safe. MCUboot keeps its progress in the slot trailers and
  finishes the swap on the next boot.
- **Already confirmed images** (normal boots, USB installs) are never rebooted by `fbl.c`,
  so a broken config can't cause a boot loop.

## Security

- **Signed images only.** ECDSA P-256 with our own key. MCUboot refuses anything else,
  including images signed with MCUboot's public test key (checked).
- **The signing key is not in git.** It lives in `keys/lsf-fbl-signing-p256.pem` at the
  workspace root, which `.gitignore` excludes. **Back it up somewhere else.** Without it,
  updates only work over USB with the cover off, after installing a new MCUboot with a new key.
- **Only the bonded phone.** The SMP service requires an encrypted, authenticated link
  (`CONFIG_MCUMGR_TRANSPORT_BT_PERM_RW_AUTHEN`), and our only way to get one is the LESC
  passkey pairing in the 3-minute window after power-on (`ble-protocol.md`). Home Assistant
  and strangers use HMAC-keyed frames without a bond, so they can't reach SMP.
- **No downgrades over BLE** (`src/fbl.c`). MCUboot's own check only works in
  overwrite-only mode, which has no rollback, so the app does it instead and we keep
  rollback. It covers both ways an old image could get started:
  - **Upload:** the first chunk carries the image header. An image whose version is
    not higher than the running one is refused before anything is written.
  - **Old image left in slot 1:** after an update, slot 1 holds the previous version,
    which is what rollback needs. A phone could otherwise mark it "test" and boot it
    without any upload. As soon as the new image confirms itself, the old one is erased.
    This is also checked at every boot, in case a power cut interrupted the erase.

  USB is not restricted: anyone with the cover off can install anything, including older
  firmware. That's the recovery path. Version order is major.minor.patch from `VERSION`
  (the `+build` part is ignored), so **every release needs a higher `VERSION`**.

## Building

```bash
cd SW
west build --sysbuild -p always -b xiao_ble .
```

Sysbuild builds two images, MCUboot and the app, and signs the app. Then
`sysbuild/CMakeLists.txt` runs `tools/fbl_uf2.py` to make the files you install:

| File | What | Use |
|---|---|---|
| `build/lsf-full.uf2` | MCUboot + signed app | first install, recovery (USB) |
| `build/lsf-update.uf2` | signed app only | update over USB when MCUboot is on the board |
| `build/SW/zephyr/zephyr.signed.bin` | signed app | update over BLE |

The app's own `zephyr.uf2` is switched off: it would be unsigned, and MCUboot would refuse
it. The version comes from `SW/VERSION`. It is signed into the image and reported in
`GET_STATE` (major.minor), so the phone tools and our protocol agree. Bump it for every release.

One-time setup on a new machine:

```bash
# Python packages for MCUboot's imgtool (signing)
pip install -r bootloader/mcuboot/scripts/requirements.txt
# The signing key: restore it from your backup to keys/lsf-fbl-signing-p256.pem.
# Only for a brand-new key (devices with the old MCUboot then need USB once):
python bootloader/mcuboot/scripts/imgtool.py keygen -k keys/lsf-fbl-signing-p256.pem -t ecdsa-p256
```

## Installing

**First time (cover off, USB):** double-tap reset and copy `build/lsf-full.uf2` to the
drive. This replaces the old firmware with MCUboot plus the app in one go. It must be a
single file: the UF2 bootloader resets after each copy, and MCUboot alone would have
nothing to boot.

**Updates over BLE (cover on):** the phone must be bonded (passkey, 3-minute window after power-on).

- **Phone**: nRF Connect Device Manager (Nordic, Android/iOS). Pick the device, pick
  `zephyr.signed.bin`, choose "Test and confirm" and start the upload. It handles test,
  reset and confirmation. Its open-source library can later give our Android app an
  "Update firmware" button.
- **PC (Windows)**: `smpmgr` (Python, uses bleak like `tools/ble_client.py`), e.g.
  `smpmgr --ble LSF-1A2B upgrade build/SW/zephyr/zephyr.signed.bin`.
  The PC must be bonded with the device first (`python tools/ble_client.py pair`).

**Updates over USB:** copy `build/lsf-update.uf2` instead (keeps MCUboot), or
`lsf-full.uf2` (rewrites both).

Both UF2 files also blank the last 4 kB of slot 0. That's where MCUboot keeps the
image's swap state (the trailer). A USB copy only writes the image, so an old trailer could
otherwise survive and make MCUboot revert unexpectedly. With no trailer, MCUboot boots
slot 0 as an already confirmed image.

Slot 1's trailer is **not** blanked: the UF2 bootloader keeps `0xEA000`-`0xEC000` to itself
and drops UF2 blocks there. It then never counts the file as complete and doesn't reset
into the new firmware (seen on the board: press reset once and it boots). A stale slot 1
trailer does no harm: `src/fbl.c` erases slot 1 once an image is confirmed, and an update
left pending there is a signed, newer image that MCUboot tests as usual.

## Files

| File | Role |
|---|---|
| `sysbuild.conf` | turns on MCUboot, swap using offset, ECDSA P-256, key path |
| `sysbuild/mcuboot.conf`, `sysbuild/mcuboot.overlay` | MCUboot for the XIAO: no console, same layout |
| `sysbuild/CMakeLists.txt`, `tools/fbl_uf2.py` | make `lsf-full.uf2` and `lsf-update.uf2`, blank the trailers |
| `boards/xiao_ble_fbl_partitions.dtsi` | the flash layout above |
| `prj.conf` | MCUmgr (image + OS groups) over BLE, authenticated link only, upload hook, larger BLE buffers |
| `src/fbl.c` | test-boot check (confirm after 30 s, or reboot to revert); no downgrades (upload check, erase old slot 1) |
| `VERSION` | firmware version: signed into the image, reported in `GET_STATE`, must rise with every release |
| `west.yml` | adds the `mcuboot` and `zcbor` modules |

Costs: MCUboot ~29 kB of its 48 kB. The update service adds ~12 kB to the app and
~16 kB of RAM, mostly for the larger BLE buffers.

## Open points

1. **First boot on the board.** Done 2026-12-07: the UF2 bootloader starts MCUboot at
   `0x27000`, MCUboot starts the signed app, and the serial port comes up. The blank
   trailer blocks at `0xEB000` were dropped by the UF2 bootloader (see Installing), so
   only slot 0's trailer is blanked now. BLE advertising comes up.
2. **BLE update end-to-end.** Done 2026-12-07 from a Linux PC: passkey bond with
   `bluetoothctl`, then `smpmgr --ble <addr> upgrade zephyr.signed.bin` (1.1.0 -> 1.1.1,
   202 kB in ~16 s). After the reset the app was back in ~15 s; `image state-read` then
   showed 1.1.1 confirmed and active in slot 0 and slot 1 empty (old image erased).
3. **Rollback.** An image that fails at boot must come back as the old version.
4. **Downgrade.** Done 2026-12-07: uploading the running version is refused
   (`fbl: refused upload 1.1.0, running 1.1.0`, error group 1 rc 27). Zephyr appends
   `off: 0` to that error reply, and smpmgr 0.20 can't parse it (shows a validation
   error instead of the reason). Check how nRF Connect Device Manager shows it.
6. **Unbonded access.** Check that a client without the bond can't use the SMP service.
5. **Watchdog** (optional): would also revert an image that hangs instead of crashing.
