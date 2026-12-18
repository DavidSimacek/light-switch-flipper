# light-switch-flipper firmware

Zephyr RTOS firmware for the light-switch actuator: a **Seeed XIAO nRF52840**
(Zephyr board: `xiao_ble`) driving an **SG90** servo, built against
**Zephyr v4.4.0** via `west`. For now the servo is controlled over the USB
serial port; the project setup follows `bug-hunter-controller`.

## Wiring

| Servo wire      | XIAO pin        |
|-----------------|-----------------|
| signal (orange) | D0 (P0.02)      |
| + (red)         | 5V              |
| − (brown)       | GND             |

The pin is set in `boards/xiao_ble.overlay`, together with the safety clamp
(600–2400 µs). The firmware never outputs a pulse
outside that range.

## Prerequisites

- Zephyr SDK 1.0.1+ installed (cross-compiler toolchain + host tools)
- Python venv with `west` installed, at the workspace root (`light-switch-flipper/`,
  one level above this folder)
- Zephyr source + modules fetched into the workspace

On a fresh clone the venv does not exist yet (`source .venv/bin/activate`
fails with "No such file or directory"). Create it once and install `west`:

```bash
cd light-switch-flipper
python3 -m venv .venv
source .venv/bin/activate
pip install west
```

On Debian/Ubuntu, if `python3 -m venv` fails, install `python3-venv` first
(`sudo apt install python3-venv`).

Then fetch Zephyr, its Python dependencies and the SDK:

```bash
west init -l SW
west config update.narrow true
west update --fetch-opt=--depth=1
west packages pip --install
cd zephyr && west sdk install && cd ..
```

In later sessions, `source .venv/bin/activate` is all you need.

See `west.yml` for the pinned Zephyr revision and required modules
(`cmsis_6`, `hal_nordic`). `west update` puts `zephyr/` and `modules/` next to
`SW/`. `update.narrow` (fetch only the pinned revision, not every branch and tag)
plus `--fetch-opt=--depth=1` (latest commit only) keep the checkout at ~1 GB
instead of ~1.9 GB. `west.yml` sets `clone-depth: 1` for Zephyr, but the
imported modules only go shallow with the `--fetch-opt` flag.

## Compiling

The firmware runs behind **MCUboot**, so it can be updated over Bluetooth
(details, flash map and diagrams: [`docs/fbl-over-ble.md`](docs/fbl-over-ble.md)).
The build therefore needs sysbuild and the signing key.

One-time setup: install the signing tool's Python packages and put the
signing key at `keys/lsf-fbl-signing-p256.pem` (workspace root, ignored by
git; restore it from your backup, never commit it):

```bash
pip install -r ../bootloader/mcuboot/scripts/requirements.txt
```

Then:

```bash
cd SW
source ../.venv/bin/activate
west build --sysbuild -b xiao_ble .
```

For a full clean rebuild, add `-p always`:

```bash
west build --sysbuild -p always -b xiao_ble .
```

A successful build produces:

| File | Use |
|---|---|
| `build/lsf-full.uf2` | MCUboot + signed firmware: first install and recovery over USB |
| `build/lsf-update.uf2` | signed firmware only: update over USB when MCUboot is installed |
| `build/SW/zephyr/zephyr.signed.bin` | signed firmware: update over Bluetooth |

Bump `VERSION` for every release: it is signed into the image and shown by
the update tools and `GET_STATE`. Over Bluetooth only a **higher** version is
accepted (no downgrades); USB accepts anything.

## Flashing over USB

1. **Enter bootloader mode** — double-tap the reset button quickly (both
   presses within ~0.5s). If it doesn't take, unplug the USB cable, press
   and hold reset, plug the cable back in while still holding it, then
   release after ~1-2s.
2. The board mounts as a USB mass-storage drive (may be labeled
   `XIAO-SENSE` even on a plain, non-Sense board).
3. Copy the firmware onto the mounted drive (run from `SW/`). The first
   time, and to recover, use `lsf-full.uf2`; after that `lsf-update.uf2` is enough:
   ```bash
   cp build/lsf-full.uf2 /media/$USER/XIAO-SENSE/
   ```
   If the drive has a different label, check `ls /media/$USER/` and use
   that name instead. On Windows, copy the file to the drive in Explorer.
4. The drive disappearing right after the copy is success — the bootloader
   flashes the file and resets into the new application.

The old `build/zephyr/zephyr.uf2` no longer exists: an unsigned image would
not start under MCUboot.

## Updating over Bluetooth

With the cover closed, the bonded phone (passkey pairing, see below) updates
the firmware with **nRF Connect Device Manager**: pick the device, pick
`zephyr.signed.bin`, "Test and confirm". The new firmware confirms itself
after a healthy boot and is rolled back otherwise. See
[`docs/fbl-over-ble.md`](docs/fbl-over-ble.md).

## Controlling the servo

At boot the firmware drives the servo to the rest position (`home-pulse` in
`boards/xiao_ble.overlay`, slider centred) for 0.7 s, then stops the pulses
(limp) until the first command. This undoes the small creep an SG90 makes on
every power-up, which would otherwise add up over many resets. Because the
rest position leaves the toggle free, homing never flips the switch.

Commands are text lines on the USB serial port (the same port as the
console). Each command gets one reply line starting with `ok` or `err`.

Raw pulses, for finding the end points (these bypass the motion profile):

| Command | Effect                                                    |
|---------|-----------------------------------------------------------|
| `1500`  | output a 1500 µs pulse (clamped to the safety range)      |
| `+10`   | 10 µs more than the current pulse (`-10` the other way)   |
| `limp`  | stop the pulses, the servo goes limp                      |
| `?`     | report the current pulse (`ok 1500` or `ok limp`)         |

Flips and configuration (stored in flash, kept across power cuts):

| Command | Effect |
|---------|--------|
| `on` / `off` | flip the switch with the stored motion profile (refused until calibrated) |
| `idle` / `release` | go to the idle position / stop pulses |
| `show` | calibration, end mode, switch state, clock, TZ, passkey/keys/bonds |
| `set on .` | store the **current** pulse as the ON end point (also `off`, `idle`) |
| `set <field> <n>` | `on`, `off`, `idle`, `kick_on`, `kick_off`, `kick_ms`, `travel_ms`, `return_ms` |
| `set end <mode>` | `idle_release` (default), `idle_hold`, `stay_release`, `stay_hold` |
| `passkey 123456` | BLE pairing passkey; write it on a sticker inside the cover |
| `time <unix>` / `tz <POSIX TZ>` | set the clock / time zone, e.g. `tz CET-1CEST,M3.5.0,M10.5.0/3` |
| `sched` | list the schedule; `sched 0 on 07:30 1111100` (days Mon..Sun), `sched 0 clear` |
| `unpair` | forget all bonded phones and controller keys, clear schedule and TZ |
| `log [n]` | print the last n events from the event log (default 20) |
| `help` | list the commands |

A flip runs, for ON (OFF mirrored):
1. optional pre-swing `kick_on` µs from idle towards the OFF side, held for `kick_ms`;
2. `on`, held for `travel_ms`;
3. the end mode: back to idle (`return_ms`) or stay there, then stop pulses or keep holding.

Holding is capped: the firmware releases the servo after 3 s at any position (end mode, `jog`, or anything else), because the SG90 can't report whether it reached the target and a stalled SG90 overheats.

### Calibration before assembly

```
1500            centre the slider (see MECH/README.md)
set idle .
+50 / -50 ...   step until the toggle flips UP reliably, then
set on .
...             same towards DOWN
set off .
set kick_on 150     optional momentum swing
on / off        test the full sequences
passkey 482913  pick your own 6 digits
show
```

Any serial terminal works (PuTTY, VS Code Serial Monitor; line ending CR or
LF). Typed characters are not echoed.

### Using `tools/servo.py`

Requires Python 3 and pyserial (`pip install pyserial`). Works on Windows and
Linux.

```bash
python tools/servo.py --list            # list serial ports
python tools/servo.py COM5 1500         # go to 1500 us
python tools/servo.py COM5 +10          # step 10 us
python tools/servo.py COM5 limp         # release the servo
python tools/servo.py COM5 "?"          # report the current pulse
python tools/servo.py COM5              # interactive mode, empty line quits
```

Replace `COM5` with the board's port (on Linux, `/dev/ttyACM0`). In
interactive mode type the commands from the table above, one per line.

### On Windows

1. **Install Python 3** from python.org (tick "Add python.exe to PATH" in
   the installer), then in PowerShell or cmd:
   ```bat
   pip install pyserial
   ```
   No driver is needed: Windows 10/11 recognises the board as a USB serial
   device on its own.
2. **Plug in the board** (normal mode, not the bootloader drive) and find its
   COM port:
   ```bat
   cd light-switch-flipper\SW
   python tools\servo.py --list
   ```
   Or open Device Manager → *Ports (COM & LPT)* and look for *USB Serial
   Device (COMx)*. If you're unsure which one it is, unplug the board and see
   which port disappears. The number can change after reflashing or using a
   different USB socket.
3. **Control the servo**, with your port in place of `COM5`:
   ```bat
   python tools\servo.py COM5             # interactive mode
   python tools\servo.py COM5 1500        # single command
   ```
   Keep the quotes around `"?"` for a single query; PowerShell can otherwise
   misread it.

Instead of the script you can use PuTTY: *Connection type* Serial, *Serial
line* `COM5`, any speed (USB ignores it). Under *Terminal* set *Local echo*
to Force on so you see what you type.

Only one program can open a COM port at a time. Close PuTTY or any serial
monitor (VS Code, Arduino IDE) on that port before running the script,
otherwise it fails with "Access is denied". If the port vanished because the
board reset, rerun `--list`.

Always move in small steps near the ends. If the servo buzzes while standing
still, it is pushing against something: back off or send `limp`.

## Bluetooth

The device advertises as `LSF-xxxx`. It is controlled by the Android app and by Home Assistant through a custom integration. The protocol and the security model are in [`docs/ble-protocol.md`](docs/ble-protocol.md). In short:

- **Pairing** works only in the first **3 minutes after power-on** (flip the breaker), and only once a passkey has been set over USB. The phone asks for that passkey. A PC that is already paired can change it without USB: `python tools/ble_client.py passkey LSF-1A2B`.
- Every command must carry an HMAC made with a per-controller key. The device generates the key and hands it to the bonded phone. Home Assistant gets its own key, pasted from the app.
- A connection without a valid key gets nothing and is dropped. Advertising backs off after each failure.
- **Time:** every controller syncs the clock and TZ when it connects. The schedule runs on the device's own clock and pauses after a power cut until the next sync.

`tools/ble_client.py` (`pip install bleak`) is a PC test client that follows the same protocol:

```bash
python tools/ble_client.py scan
python tools/ble_client.py pair   LSF-1A2B          # within 3 min of power-on
python tools/ble_client.py addkey LSF-1A2B --slot 0 # prints the key
python tools/ble_client.py on     LSF-1A2B --key <32 hex>
python tools/ble_client.py jog    LSF-1A2B 1500 --key <32 hex>   # raw pulse (µs), held for 3 s at most
python tools/ble_client.py log    LSF-1A2B --key <32 hex> [--from 120]   # event log
```

### Event log

The firmware logs every boot (with reset reason and version), time sync
correction, switch movement, servo watchdog release, firmware update step,
configuration change, security event and crash to the 2 MB QSPI flash (1 MB ring,
about 32 000 events). Read it with `log` over serial or `ble_client.py log`
over BLE. Format and event list: [`docs/ble-protocol.md`](docs/ble-protocol.md#event-log).

After a fatal error the firmware reboots instead of halting (`src/crash.c`),
and the next boot logs a `crash` event with the reason, PC and thread.

### Unit tests

The TZ/DST parser is tested under QEMU:

```bash
west build -p always -b qemu_cortex_m3 -d build-tz tests/tz -t run
```

The event log ring (wrap-around, torn writes) runs on `native_sim` with the
flash simulator:

```bash
west build -p always -b native_sim -d build-evlog tests/evlog -t run
```

The scheduler (edited entries, DST end) runs on `native_sim` too:

```bash
west build -p always -b native_sim -d build-sched tests/sched -t run
```
