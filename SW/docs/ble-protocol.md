# BLE control protocol (v1)

This is the spec the Android app and the Home Assistant (HACS) integration are built against. The firmware side is `src/proto.c` (frames) and `src/ble.c` (GATT, pairing policy). `tools/ble_client.py` is a working reference client.

## Security model

> **Development build:** with `CONFIG_LSF_BLE_OPEN_PAIRING=y` (off by default, see `prj.conf`), the device skips the passkey and the 3-minute window, and anyone can pair. The frame HMACs work as described below. Never install such a build for real. The normal build removes bonds made without a passkey at boot; controller keys stay valid.


| Layer | Who | How |
|---|---|---|
| Link | the phone | LE Secure Connections pairing with passkey entry (MITM protection). Pairing is accepted only during the **first 3 minutes after power-on** (flip the breaker), and only if a passkey has been provisioned over USB. The device is DisplayOnly, so the phone asks for the 6-digit passkey printed on the sticker. Up to 4 bonds. |
| App | every controller | Every request carries an HMAC made with a 128-bit **controller key** that the device generated. There are 4 key slots. |

Anyone can open a BLE connection, but without a key they get nothing: no state, no config, no action. The device drops a connection that sends one bad frame, or that hasn't authenticated within 10 s (60 s while pairing). After each failure, advertising pauses for an exponential back-off of 2, 4, ... up to 64 s.

How a controller gets its key:
1. The phone pairs and bonds during the window, then sends `ADD_KEY` on the bonded link (key slot `0xFF`, see below). The device returns a fresh random key in the response, encrypted by the link.
2. For Home Assistant, the app calls `ADD_KEY` for another slot and shows the key as 32 hex characters. The user pastes it into the HA integration's config flow. HA never needs to pair at BLE level, which matters because HA OS and ESPHome proxies can't enter a passkey.

Known limits:
- The link to HA isn't encrypted, so someone nearby can sniff state and schedules (but not change them).
- An attacker can keep both connection slots busy (BLE DoS). The schedule keeps running regardless.

## GATT

Service `9e1f0001-6c73-4a66-8a2b-5d3c4f7e1a00`, also in the advertisement. The device name is `LSF-xxxx`.

| Characteristic | UUID | Props | Content |
|---|---|---|---|
| Session | `9e1f0002-…` | read | 16-byte random nonce, new for every connection |
| Control | `9e1f0003-…` | write (with response) | request frame |
| Response | `9e1f0004-…` | notify | response frames and STATE events |

A second service, MCUmgr **SMP** (`8d53dc1d-1db7-4cd3-868b-8a527460aa84`), handles firmware
updates; see [`fbl-over-ble.md`](fbl-over-ble.md). It is not part of this protocol and
needs no HMAC key. Instead it only works on a link encrypted with the LESC passkey bond, so
only a bonded phone or PC can use it. The bond is OS-wide, so nRF Connect Device Manager on
the same phone uses it too. A bonded link is never dropped by the auth timeout.

Connection procedure:
1. Request an ATT MTU of at least 100. Frames go up to 96 bytes and are never fragmented.
2. Subscribe to Response.
3. Read Session.
4. Send requests one at a time and wait for each response.
5. Send `SET_TIME` first in every session; that is the clock sync.

## Frames

All integers are little-endian. `‖` means concatenation.

```
request : ver=1 | slot u8 | counter u32 | opcode u8 | payload | mac[8]
response: ver=1 | counter u32 | opcode|0x80 | status u8 | payload | mac[8]
event   : ver=1 | evt_counter u32 | 0xC0 | 0 | STATE | mac[8]
mac     = HMAC-SHA256(key[slot], nonce ‖ all bytes before mac)[0:8]
```

- `counter` starts above 0 and must strictly increase within a connection. A replay or reorder drops the connection.
- All frames in one connection must use the same `slot`.
- The response echoes the counter. Responses and events are MACed with the same key, so the client must verify them too.
- **Slot `0xFF`** (bonded link): the MAC is ignored, and is all zeros in replies. It only works on a link encrypted with an LESC+MITM bond, and only for `GET_STATE`, `LIST_KEYS`, `ADD_KEY`, `REMOVE_KEY`, `GET_LOG` and `SET_PASSKEY`.

### Opcodes

| Op | Name | Request payload | Response payload |
|---|---|---|---|
| 0x01 | GET_STATE | – | STATE |
| 0x02 | ACTION | u8: 1 = ON, 2 = OFF, 3 = IDLE, 4 = RELEASE | – |
| 0x03 | JOG | u16 pulse µs (calibration) | – |
| 0x04 | SET_TIME | i64 unix UTC ‖ u8 flags (bit 0: TZ follows) ‖ POSIX TZ chars (≤ 47, no NUL) | – |
| 0x05 | GET_MOTION | – | MOTION |
| 0x06 | SET_MOTION | MOTION | – |
| 0x07 | GET_SCHED | u8 index (0..15) | u8 index ‖ SCHED |
| 0x08 | SET_SCHED | u8 index ‖ SCHED | – |
| 0x09 | LIST_KEYS | – | u8 slot mask ‖ u8 this session's slot (`0xFF` = link) |
| 0x0A | ADD_KEY | u8 slot (0..3). Bonded link only. | 16-byte key |
| 0x0B | REMOVE_KEY | u8 slot. Bonded link only. | – |
| 0x0C | FACTORY_RESET | – | –, then the device clears bonds, keys, schedule and TZ, and disconnects. Motion calibration and passkey are kept. |
| 0x0D | GET_LOG | u32 first event number | u32 resume ‖ u8 count ‖ count × LOG RECORD (at most 3). Also on the bonded link. |
| 0x0E | SET_PASSKEY | u32 passkey (0..999999). Bonded link only (slot `0xFF`). Existing bonds stay valid. | – |

**STATE** (18 bytes):

| Offset | Field |
|---|---|
| 0 | proto version |
| 1 | switch: 0 = unknown, 1 = ON, 2 = OFF (last commanded; there is no sensor) |
| 2 | busy |
| 3 | flags: bit 0 = time valid, bit 1 = calibrated, bit 2 = passkey set, bit 3 = pairing window open |
| 4 | i64 UTC now (−1 if not synced) |
| 12 | u16 current pulse (0 = limp) |
| 14 | key slot mask |
| 15 | bond count |
| 16 | u16 firmware version (major << 8 \| minor) |

A STATE event is pushed to every authenticated connection when an action starts and when it ends, after a JOG (after its response), and when the 3 s hold watchdog releases the servo.

**MOTION** (17 bytes): eight u16 values, then a u8:
- `on_us`, `off_us`, `idle_us`: positions.
- `kick_on_us`: pre-swing before ON, measured from idle towards the OFF side.
- `kick_off_us`: pre-swing before OFF.
- `kick_ms`, `travel_ms`, `return_ms`: waits.
- `end_mode`: 0 = idle + release, 1 = idle + hold, 2 = stay + release, 3 = stay + hold.

Validation:
- ON and OFF are on opposite sides of idle.
- Each kick is no farther than the opposite end point.
- `kick_ms` ≤ 2000, travel and return ≤ 3000.
- All positions are within the 600–2400 µs clamp.

Hold modes and JOG hold for 3 s at most: the firmware releases (limp) any position held longer, at idle too, because the servo can't report whether it got there. A STATE event is pushed when that happens. Even so, warn the user about the hold modes at an end point: the SG90 can stall against the toggle, which draws more than the 600 mA HLK-PM01 can supply, and it blocks hand use.

**SCHED** (5 bytes): `enabled u8 | days u8 (bit 0 = Mon … bit 6 = Sun) | hour | minute | action (1 ON / 2 OFF)`. Times are local, using the TZ from `SET_TIME`.

How the device runs the schedule:
- Schedules run autonomously, but only while the clock is valid. After a power cut they are paused until the next `SET_TIME`.
- Actions missed while paused are skipped, not replayed.
- An unchanged entry fires at most once per 90 min, so the repeated hour when DST ends doesn't flip twice. An entry set to another time or action isn't held back.

### Event log

The device keeps an event log in its QSPI flash: a 1 MB ring of about 32 000 events, where the oldest are overwritten. Firmware updates keep it.

To read it, send `GET_LOG` with the number of the first event you want. Then send it again with the returned `resume` value, until `count` is 0. An app stores the last `resume` it got, so the next time it only fetches new events. Numbers that the ring has already overwritten are skipped. If `resume` is lower than the cursor you sent, the log was erased: start again from 0.

**LOG RECORD** (20 bytes):

| Offset | Field |
|---|---|
| 0 | u32 event number |
| 4 | u32 time: UTC seconds, or seconds since boot when flag bit 0 is set |
| 8 | u16 boot number (counts up at every power-up or reset) |
| 10 | u8 type |
| 11 | u8 flags: bit 0 = time is since boot (clock not synced yet), bit 1 = type-specific |
| 12 | u8 source: `0x00` firmware, `0x01` serial, `0x10`+n BLE key slot n, `0x1F` bonded link, `0x20`+i schedule entry i |
| 13 | 7 bytes data, per type |

Before the first sync after a power-up, the clock is unknown. Events from that period carry seconds since boot. The first `time_sync` of a boot (flag bit 1) carries its own uptime, so `UTC at boot = its time − its uptime`, which dates the earlier events of that boot.

| Type | Name | Data |
|---|---|---|
| 1 | boot | u32 reset cause (Zephyr `RESET_*` bits; 0 = power-on) ‖ major ‖ minor ‖ patch. Bit 1: test boot of a new image. |
| 2 | time_sync | i32 correction in s (new − old). Only logged when it isn't 0. Bit 1: first sync since boot, and then the data is the u32 uptime in s at the sync instead. |
| 3 | switch | action (1 ON, 2 OFF, 3 IDLE, 4 RELEASE) ‖ result (0 done, 1 busy, 2 not calibrated, 3 invalid) ‖ switch state after (0 unknown, 1 ON, 2 OFF). Busy retries of the schedule aren't logged. |
| 4 | servo_release | u16 pulse µs that the 3 s hold watchdog cut off. It says the servo was powered for too long, not whether it reached the target: there is no position feedback. |
| 5 | fw | kind ‖ major ‖ minor ‖ patch. Kinds: 1 upload refused (not newer), 2 upload complete (boots in test mode next), 3 test boot, 4 confirmed, 5 test boot unhealthy (rebooting to the old image), 6 rolled back (version of the failed image), 7 confirm failed. |
| 6 | config | kind ‖ … Kinds: 1 motion (u16 on ‖ u16 off ‖ u16 idle), 2 schedule (index ‖ enabled ‖ days ‖ hour ‖ minute ‖ action), 3 TZ (i16 standard offset, minutes east ‖ has DST). |
| 7 | security | kind ‖ … Kinds: 1 bonded (6-byte peer address, little-endian), 2 rejected (u16 rejected frames and pairings since the last entry; at most one entry per hour), 3 key added (slot), 4 key removed (slot), 5 factory reset, 6 passkey set, 7 passkey cleared. |
| 8 | sched_skipped | u16 count ‖ last entry ‖ its action. Entries that fell due between boot and the first sync, and so didn't run. Logged at the first sync, looking back at most 7 days. The time the device was without power is unknown and isn't covered. |
| 9 | log_dropped | u16 events lost because the write queue was full. |
| 10 | crash | Fatal error before this boot, logged at the next boot (the device reboots instead of halting): reason (Zephyr `K_ERR_*`) ‖ u32 PC ‖ first 2 characters of the thread name. Best effort: kept in RAM over the reset. |

### Status codes

| Code | Meaning |
|---|---|
| 0 | OK |
| 1 | bad frame (wrong length) |
| 3 | busy (a flip is running) |
| 4 | invalid value |
| 5 | not calibrated (`on_us`/`off_us` still at idle) |
| 6 | needs the bonded link |
| 7 | no such key |
| 8 | unknown opcode |
| 9 | storage error |

An authentication failure gets no status at all: the connection is dropped.
