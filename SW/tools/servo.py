"""Send servo commands to the light-switch-flipper firmware over the USB serial port.

Each command is one text line; the firmware answers with one line starting
with "ok" or "err".

Examples (Windows):
    python servo.py --list
    python servo.py COM5 1500        # 1500 us pulse
    python servo.py COM5 +10         # 10 us further
    python servo.py COM5 limp        # stop pulses, servo goes limp
    python servo.py COM5 show        # calibration, time, pairing status
    python servo.py COM5 "?"         # current pulse
    python servo.py COM5             # interactive: type commands, empty line quits

Requires pyserial:  pip install pyserial
"""

import argparse
import sys
import time

import serial
from serial.tools import list_ports

REPLY_TIMEOUT_S = 2.0


def send(ser, command):
    """Send one command and return the reply line (or None on timeout)."""
    ser.write((command + "\n").encode("ascii"))
    ser.flush()

    deadline = time.monotonic() + REPLY_TIMEOUT_S
    while time.monotonic() < deadline:
        line = ser.readline().decode("ascii", errors="replace").strip()
        if line.startswith("ok") or line.startswith("err"):
            return line
        if line:
            # Other console output (help text, boot message).
            print(line)
    return None


def run(ser, command):
    reply = send(ser, command)
    if reply is None:
        print("no reply", file=sys.stderr)
        return False
    print(reply)
    return reply.startswith("ok")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("port", nargs="?", help="serial port, e.g. COM5")
    parser.add_argument(
        "commands",
        nargs="*",
        help="commands to send in order: 1500, +10, -10, limp, ?, on, off, show, help "
        "(none = interactive)",
    )
    parser.add_argument(
        "--list", action="store_true", help="list available serial ports and exit"
    )
    args = parser.parse_args()

    if args.list:
        for port in list_ports.comports():
            print(f"{port.device}\t{port.description}")
        return 0

    if not args.port:
        parser.error("a port is required")

    # The device is USB CDC-ACM, so the baud rate is ignored.
    with serial.Serial(args.port, 115200, timeout=0.2) as ser:
        ser.reset_input_buffer()

        if args.commands:
            ok = all(run(ser, c) for c in args.commands)
            return 0 if ok else 1

        print("type a command (1500, +10, -10, limp, ?, on, off, show, help); empty line quits")
        while True:
            try:
                command = input("> ").strip()
            except EOFError:
                break
            if not command:
                break
            run(ser, command)
    return 0


if __name__ == "__main__":
    sys.exit(main())
