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

```bash
cd SW
source ../.venv/bin/activate
west build -b xiao_ble .
```

For a full clean rebuild, add `-p always`:

```bash
west build -p always -b xiao_ble .
```

A successful build produces `build/zephyr/zephyr.uf2`.

## Flashing

1. **Enter bootloader mode** — double-tap the reset button quickly (both
   presses within ~0.5s). If it doesn't take, unplug the USB cable, press
   and hold reset, plug the cable back in while still holding it, then
   release after ~1-2s.
2. The board mounts as a USB mass-storage drive (may be labeled
   `XIAO-SENSE` even on a plain, non-Sense board).
3. Copy the firmware onto the mounted drive (run from `SW/`):
   ```bash
   cp build/zephyr/zephyr.uf2 /media/$USER/XIAO-SENSE/
   ```
   If the drive has a different label, check `ls /media/$USER/` and use
   that name instead.
4. The drive disappearing right after the copy is success — the bootloader
   flashes the file and resets into the new application.

## Controlling the servo

At boot the firmware drives the servo to the rest position (`home-pulse` in
`boards/xiao_ble.overlay`, slider centred) for 0.7 s, then stops the pulses
(limp) until the first command. This undoes the small creep an SG90 makes on
every power-up, which would otherwise add up over many resets. Because the
rest position leaves the toggle free, homing never flips the switch.

Commands are text lines on the USB serial port (the same port as the
console). Each command gets one reply line starting with `ok` or `err`.

| Command | Effect                                                    |
|---------|-----------------------------------------------------------|
| `1500`  | output a 1500 µs pulse (clamped to the safety range)      |
| `+10`   | 10 µs more than the current pulse (`-10` the other way)   |
| `off`   | stop the pulses, the servo goes limp                      |
| `?`     | report the current pulse (`ok 1500` or `ok off`)          |
| `help`  | list the commands                                         |

Any serial terminal works (PuTTY, VS Code Serial Monitor; line ending CR or
LF). Typed characters are not echoed.

### Using `tools/servo.py`

Requires Python 3 and pyserial (`pip install pyserial`). Works on Windows and
Linux.

```bash
python tools/servo.py --list            # list serial ports
python tools/servo.py COM5 1500         # go to 1500 us
python tools/servo.py COM5 +10          # step 10 us
python tools/servo.py COM5 off          # release the servo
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
still, it is pushing against something: back off or send `off`.
