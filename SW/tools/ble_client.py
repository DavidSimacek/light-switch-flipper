"""Reference BLE client for the light-switch flipper (protocol v1).

Implements docs/ble-protocol.md; the HA integration and the Android app
follow the same steps. Needs `pip install bleak`.

  python ble_client.py scan
  python ble_client.py pair    LSF-1A2B             # in the 3 min window; OS asks for passkey
  python ble_client.py addkey  LSF-1A2B --slot 0    # on the bonded link, prints the key
  python ble_client.py passkey LSF-1A2B             # on the bonded link, asks for a new passkey
  python ble_client.py state   LSF-1A2B --key <hex>
  python ble_client.py on|off|idle|release LSF-1A2B --key <hex>
  python ble_client.py jog     LSF-1A2B 1500 --key <hex>   # raw pulse in us, held for 3 s at most
  python ble_client.py motion  LSF-1A2B --key <hex> [--set on_us=1900 kick_on_us=150 ...]
  python ble_client.py sched   LSF-1A2B --key <hex> [--set 0 on 07:30 1111100 | --clear 0]
  python ble_client.py reset   LSF-1A2B --key <hex>
  python ble_client.py log     LSF-1A2B --key <hex> [--from 120]   # event log

Every keyed session first sends SET_TIME with the PC's clock and --tz.
The key can also come from the LSF_KEY environment variable.
"""

import argparse
import asyncio
import getpass
import hashlib
import hmac
import os
import struct
import sys
import time

from bleak import BleakClient, BleakScanner

BASE = "-6c73-4a66-8a2b-5d3c4f7e1a00"
SVC = "9e1f0001" + BASE
SESSION = "9e1f0002" + BASE
CONTROL = "9e1f0003" + BASE
RESPONSE = "9e1f0004" + BASE

VER = 1
SLOT_LINK = 0xFF
OP = dict(GET_STATE=1, ACTION=2, JOG=3, SET_TIME=4, GET_MOTION=5, SET_MOTION=6,
          GET_SCHED=7, SET_SCHED=8, LIST_KEYS=9, ADD_KEY=10, REMOVE_KEY=11,
          FACTORY_RESET=12, GET_LOG=13, SET_PASSKEY=14)
ACTIONS = dict(on=1, off=2, idle=3, release=4)
STATUS = {0: "ok", 1: "bad frame", 3: "busy", 4: "invalid", 5: "not calibrated",
          6: "needs bonded link", 7: "no key", 8: "unknown op", 9: "storage"}
MOTION_FIELDS = ["on_us", "off_us", "idle_us", "kick_on_us", "kick_off_us", "kick_ms",
                 "travel_ms", "return_ms", "end_mode"]
MOTION_FMT = "<8HB"
DEFAULT_TZ = "CET-1CEST,M3.5.0,M10.5.0/3"


def mac(key: bytes, nonce: bytes, body: bytes) -> bytes:
    return hmac.new(key, nonce + body, hashlib.sha256).digest()[:8]


class Session:
    def __init__(self, client: BleakClient, key: bytes | None, slot: int):
        self.client = client
        self.key = key
        self.slot = slot if key else SLOT_LINK
        self.counter = 0
        self.nonce = b""
        self.queue: asyncio.Queue[bytes] = asyncio.Queue()

    async def start(self):
        await self.client.start_notify(RESPONSE, lambda _, data: self.queue.put_nowait(bytes(data)))
        self.nonce = bytes(await self.client.read_gatt_char(SESSION))

    def check(self, frame: bytes) -> bytes:
        body, tag = frame[:-8], frame[-8:]
        if self.key is not None and not hmac.compare_digest(tag, mac(self.key, self.nonce, body)):
            raise RuntimeError("response MAC mismatch: wrong key or spoofed device")
        return body

    async def request(self, op: str, payload: bytes = b"") -> bytes:
        self.counter += 1
        body = struct.pack("<BBIB", VER, self.slot, self.counter, OP[op]) + payload
        tag = mac(self.key, self.nonce, body) if self.key else bytes(8)
        await self.client.write_gatt_char(CONTROL, body + tag, response=True)
        while True:
            frame = await asyncio.wait_for(self.queue.get(), 5)
            body = self.check(frame)
            _, counter, rop, status = struct.unpack_from("<BIBB", body)
            if rop == 0xC0:
                print_state(body[7:], prefix="event: ")
                continue
            if counter != self.counter or rop != OP[op] | 0x80:
                raise RuntimeError("unexpected response")
            if status:
                raise RuntimeError(f"{op}: {STATUS.get(status, status)}")
            return body[7:]

    async def sync_time(self, tz: str):
        await self.request("SET_TIME", struct.pack("<qB", int(time.time()), 1) + tz.encode())


EV_NAMES = {1: "boot", 2: "time_sync", 3: "switch", 4: "servo_release", 5: "fw", 6: "config",
            7: "security", 8: "sched_skipped", 9: "log_dropped",
            10: "crash"}
ACTION_NAMES = {1: "on", 2: "off", 3: "idle", 4: "release"}
SW_RESULTS = {0: "done", 1: "busy", 2: "not calibrated", 3: "invalid"}
FW_KINDS = {1: "upload refused", 2: "upload complete, test boot next", 3: "test boot",
            4: "confirmed", 5: "test boot unhealthy, reverting", 6: "rolled back from",
            7: "confirm failed"}
SEC_KINDS = {1: "bonded", 2: "rejected", 3: "key added", 4: "key removed", 5: "factory reset",
             6: "passkey set", 7: "passkey cleared"}
RESET_CAUSES = {0x1: "pin", 0x2: "software", 0x4: "brownout", 0x8: "power-on", 0x10: "watchdog",
                0x20: "debug", 0x40: "security", 0x80: "low-power wake", 0x100: "cpu lockup",
                0x200: "parity", 0x400: "pll", 0x800: "clock", 0x1000: "hardware",
                0x2000: "user", 0x4000: "temperature"}
F_UPTIME, F_X = 1, 2
LOG_REC = struct.Struct("<IIHBBB7s")


def src_name(s: int) -> str:
    if s == 0:
        return "fw"
    if s == 1:
        return "serial"
    if s == 0x1F:
        return "ble-link"
    if s & 0xF0 == 0x10:
        return f"ble-key{s & 15}"
    if s & 0xF0 == 0x20:
        return f"sched{s & 15}"
    return f"src{s:02x}"


def describe(typ: int, flags: int, d: bytes) -> str:
    if typ == 1:
        cause, = struct.unpack_from("<I", d)
        names = [n for b, n in RESET_CAUSES.items() if cause & b] or ["power-on"]
        return f"reset={'+'.join(names)} fw={d[4]}.{d[5]}.{d[6]}" + (" test-image" if flags & F_X else "")
    if typ == 2:
        if flags & F_X:
            return f"first sync, {struct.unpack_from('<I', d)[0]} s after boot"
        return f"corrected by {struct.unpack_from('<i', d)[0]:+d} s"
    if typ == 3:
        return (f"{ACTION_NAMES.get(d[0], d[0])}: {SW_RESULTS.get(d[1], d[1])}, "
                f"switch {['unknown', 'on', 'off'][d[2]] if d[2] < 3 else d[2]}")
    if typ == 4:
        return f"hold cut off after 3 s at {struct.unpack_from('<H', d)[0]} us"
    if typ == 5:
        return f"{FW_KINDS.get(d[0], d[0])} {d[1]}.{d[2]}.{d[3]}"
    if typ == 6:
        if d[0] == 1:
            on, off, idle = struct.unpack_from("<HHH", d, 1)
            return f"motion on={on} off={off} idle={idle}"
        if d[0] == 2:
            days = "".join("1" if d[3] >> b & 1 else "0" for b in range(7))
            return (f"sched {d[1]}: {'on ' if d[2] else 'dis'} {ACTION_NAMES.get(d[6], d[6])} "
                    f"{d[4]:02}:{d[5]:02} {days}")
        if d[0] == 3:
            off, = struct.unpack_from("<h", d, 1)
            return f"tz std UTC{off / 60:+g}h{' with DST' if d[3] else ''}"
    if typ == 7:
        k = SEC_KINDS.get(d[0], d[0])
        if d[0] == 1:
            return f"{k} {':'.join(f'{b:02X}' for b in reversed(d[1:7]))}"
        if d[0] == 2:
            return f"{k} {struct.unpack_from('<H', d, 1)[0]} connection(s)"
        if d[0] in (3, 4):
            return f"{k} slot {d[1]}"
        return str(k)
    if typ == 8:
        n, = struct.unpack_from("<H", d)
        return f"{n} entries not run (clock unset), last: entry {d[2]} {ACTION_NAMES.get(d[3], d[3])}"
    if typ == 9:
        return f"{struct.unpack_from('<H', d)[0]} events lost"
    if typ == 10:
        name = bytes(c for c in d[5:7] if c).decode(errors="replace") or "?"
        return f"reason {d[0]} pc 0x{struct.unpack_from('<I', d, 1)[0]:08x} thread {name}.."
    return d.hex()


def print_log(recs: list[tuple]):
    # Date the events logged before the first sync of their boot: that sync
    # carries the uptime it happened at.
    sync = {}
    for seq, t, boot, typ, flags, src, d in recs:
        if typ == 2 and flags & F_X and boot not in sync:
            sync[boot] = t - struct.unpack_from("<I", d)[0]  # UTC at boot
    for seq, t, boot, typ, flags, src, d in recs:
        if flags & F_UPTIME:
            if boot in sync:
                when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(sync[boot] + t)) + "~"
            else:
                when = f"boot+{t} s".ljust(20)
        else:
            when = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)) + " "
        print(f"#{seq:<6} boot {boot:<4} {when} {EV_NAMES.get(typ, typ):<13} "
              f"{src_name(src):<9} {describe(typ, flags, d)}")


def print_state(p: bytes, prefix=""):
    ver, sw, busy, flags, now, pulse, keys, bonds, fw = struct.unpack("<BBBBqHBBH", p)
    names = ["time_valid", "calibrated", "passkey_set", "pairing_open"]
    print(f"{prefix}switch={['unknown', 'on', 'off'][sw]} busy={busy} pulse={pulse} "
          f"time={time.ctime(now) if now > 0 else 'not set'} keys=0x{keys:02x} bonds={bonds} "
          f"fw={fw >> 8}.{fw & 0xff} flags=[{' '.join(n for i, n in enumerate(names) if flags >> i & 1)}]")


async def find(name: str):
    dev = await BleakScanner.find_device_by_name(name, timeout=10)
    if dev is None:
        sys.exit(f"{name} not found")
    return dev


def ask_passkey() -> int:
    new = getpass.getpass("New passkey, 6 digits (not shown): ")
    if len(new) != 6 or not (new.isascii() and new.isdigit()):
        sys.exit("needs exactly 6 digits, nothing changed")
    if new in ("123456", "482913") or len(set(new)) == 1:
        sys.exit("too easy to guess (or printed in the docs), nothing changed")
    if getpass.getpass("Again: ") != new:
        sys.exit("the two don't match, nothing changed")
    return int(new)


async def run(a):
    if a.cmd == "scan":
        for d, adv in (await BleakScanner.discover(timeout=8, return_adv=True)).values():
            if SVC in adv.service_uuids:
                print(d.address, d.name, adv.rssi)
        return

    link_only = a.cmd in ("addkey", "passkey")
    key = bytes.fromhex(a.key) if a.key and not link_only else None
    passkey = ask_passkey() if a.cmd == "passkey" else None  # before connecting: 10 s limit
    async with BleakClient(await find(a.name)) as client:
        if a.cmd == "pair":
            # Windows/BlueZ show the passkey prompt; type the sticker's 6 digits.
            await client.pair(protection_level=2)
            print("paired; now run addkey within this window or later")
            return

        s = Session(client, key, a.slot)
        if link_only:
            await asyncio.sleep(2.5)  # the device encrypts the link for a bonded peer
        await s.start()
        if key:
            await s.sync_time(a.tz)

        if a.cmd == "addkey":
            print("key for slot", a.slot, ":", (await s.request("ADD_KEY", bytes([a.slot]))).hex())
        elif a.cmd == "passkey":
            await s.request("SET_PASSKEY", struct.pack("<I", passkey))
            print("passkey changed; write it down, the device never shows it")
        elif a.cmd == "state":
            print_state(await s.request("GET_STATE"))
        elif a.cmd in ACTIONS:
            await s.request("ACTION", bytes([ACTIONS[a.cmd]]))
            await asyncio.sleep(2)  # print the start/end STATE events
            while not s.queue.empty():
                print_state(s.check(s.queue.get_nowait())[7:], prefix="event: ")
        elif a.cmd == "jog":
            await s.request("JOG", struct.pack("<H", a.pulse))
            print_state(await s.request("GET_STATE"))
        elif a.cmd == "motion":
            m = dict(zip(MOTION_FIELDS, struct.unpack(MOTION_FMT, await s.request("GET_MOTION"))))
            if a.set:
                for kv in a.set:
                    k, v = kv.split("=")
                    m[k] = int(v)
                await s.request("SET_MOTION", struct.pack(MOTION_FMT, *(m[f] for f in MOTION_FIELDS)))
            print(m)
        elif a.cmd == "sched":
            if a.set:
                idx, act, hm, days = a.set
                h, mi = map(int, hm.split(":"))
                mask = sum(1 << i for i, c in enumerate(days) if c == "1")
                await s.request("SET_SCHED", bytes([int(idx), 1, mask, h, mi, ACTIONS[act]]))
            elif a.clear is not None:
                await s.request("SET_SCHED", bytes([a.clear, 0, 0, 0, 0, 2]))
            for i in range(16):
                _, en, days, h, mi, act = await s.request("GET_SCHED", bytes([i]))
                if en or days:
                    d = "".join("1" if days >> b & 1 else "0" for b in range(7))
                    print(f"{i}: {'on ' if en else 'dis'} {'on' if act == 1 else 'off'} {h:02}:{mi:02} {d}")
        elif a.cmd == "reset":
            await s.request("FACTORY_RESET")
            print("reset done")
        elif a.cmd == "log":
            recs, cursor = [], a.from_seq
            while True:
                p = await s.request("GET_LOG", struct.pack("<I", cursor))
                cursor, n = struct.unpack_from("<IB", p)
                recs += [LOG_REC.unpack_from(p, 5 + i * LOG_REC.size) for i in range(n)]
                if n == 0:
                    break
            print_log(recs)
            print(f"next: --from {cursor}  ('~' = dated from the first sync of that boot)")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["scan", "pair", "addkey", "passkey", "state", "motion", "sched", "reset",
                                   "jog", "log", *ACTIONS])
    p.add_argument("name", nargs="?")
    p.add_argument("pulse", nargs="?", type=int, help="jog: pulse width in us (600..2400)")
    p.add_argument("--key", default=os.environ.get("LSF_KEY"), help="32 hex chars")
    p.add_argument("--slot", type=int, default=0)
    p.add_argument("--tz", default=DEFAULT_TZ, help="POSIX TZ sent with the time sync")
    p.add_argument("--set", nargs="+")
    p.add_argument("--clear", type=int)
    p.add_argument("--from", dest="from_seq", type=int, default=0, help="log: first event number")
    a = p.parse_args()
    if a.cmd != "scan" and not a.name:
        p.error("device name required")
    if a.cmd == "jog" and a.pulse is None:
        p.error("jog needs a pulse width in us, e.g. 1500")
    if a.cmd not in ("scan", "pair", "addkey", "passkey") and not a.key:
        p.error("--key (or LSF_KEY) required")
    asyncio.run(run(a))


if __name__ == "__main__":
    main()
