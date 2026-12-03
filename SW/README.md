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
(600–2400 µs, as in `FW/servo_calibrate`). The firmware never outputs a pulse
outside that range.

## Prerequisites

- Zephyr SDK 1.0.1+ installed (cross-compiler toolchain + host tools)
- Python venv with `west` installed, at the workspace root (`light-switch-flipper/`,
  one level above this folder)
- Zephyr source + modules fetched into the workspace:

```bash
cd light-switch-flipper
source .venv/bin/activate
west init -l SW
west update
```

See `west.yml` for the pinned Zephyr revision and required modules
(`cmsis_6`, `hal_nordic`). `west update` puts `zephyr/` and `modules/` next to
`SW/`.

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
3. Copy `build/zephyr/zephyr.uf2` onto the mounted drive.
4. The drive disappearing right after the copy is success — the bootloader
   flashes the file and resets into the new application.

## Controlling the servo

After boot the servo gets no pulses (limp) until the first command, so it
does not jump to a position on power-up.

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
python tools/servo.py COM5              # interactive mode
```

Replace `COM5` with the board's port (on Linux, `/dev/ttyACM0`). On Windows
only one program can open a COM port at a time, so close any serial monitor
on that port first, or the script fails with "Access is denied".

Always move in small steps near the ends. If the servo buzzes while standing
still, it is pushing against something: back off or send `off`.
