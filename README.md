# light-switch-flipper

A 3D-printed servo actuator that flips an ordinary wall light switch, so the
light can be switched electronically without rewiring it. The switch can still
be used by hand.

![Actuator, exploded view](MECH/out/img/iso_exploded.png)

## How it works

- A printed wall plate replaces the original one. It covers a two-gang US
  switch and carries the actuator on the right toggle.
- An **SG90** servo turns a pinion that drives a rack slider. Pegs on the
  slider push the toggle up or down.
- A **Seeed XIAO nRF52840** (Nordic nRF52840) generates the servo signal. It is controlled over
  Bluetooth LE (Android app, Home Assistant) and calibrated over USB serial.
- Power comes from an **HLK-PM01** (100–240 VAC → 5 V) inside the electrical
  box. Only 5 V and GND go into the printed box, so the printed part carries no
  mains voltage.

> **Mains warning:** installing the HLK-PM01 means working inside a live
> electrical box. Switch off the breaker first, and follow your local
> electrical rules or have an electrician do it.

## Repository layout

| Folder | Contents |
|--------|----------|
| [`MECH/`](MECH/) | Parametric FreeCAD (Python, headless) model, print-ready STL/3MF, STEP files and renders. `MECH/archive/` holds earlier design versions. |
| [`SW/`](SW/) | Zephyr RTOS firmware for the XIAO nRF52840: servo control and calibration over USB serial, BLE control with a schedule (see `SW/docs/ble-protocol.md`), plus `tools/servo.py`. |
| [`APP/`](APP/) | Android app (Kotlin, Jetpack Compose): pairing, ON/OFF, schedule, calibration and the event log over BLE. |

## Quick start

1. **Print** the parts in `MECH/out/stl/` (or `MECH/out/3mf/`). They are
   already in print orientation. See [`MECH/README.md`](MECH/README.md) for
   assembly and design details.
2. **Wire** the servo signal to XIAO pin D0, servo + to 5 V, servo − to GND.
3. **Build and flash** the firmware (Linux, Zephyr v4.4.0):

   ```bash
   git clone https://github.com/DavidSimacek/light-switch-flipper.git
   cd light-switch-flipper
   python3 -m venv .venv && source .venv/bin/activate && pip install west
   west init -l SW && west update
   west packages pip --install
   cd zephyr && west sdk install && cd ..
   cd SW && west build -b xiao_ble .
   ```

   Then copy `SW/build/zephyr/zephyr.uf2` to the board in bootloader mode.
   Full steps are in [`SW/README.md`](SW/README.md).
4. **Move the servo** from a serial terminal or with the script:

   ```bash
   python SW/tools/servo.py COM5 1500    # 1500 us pulse
   python SW/tools/servo.py COM5 +10     # step 10 us
   python SW/tools/servo.py COM5 off     # release the servo
   ```

   Find the up/down end points in small steps. If the servo buzzes while
   standing still, it is pushing against something: back off or send `off`.
