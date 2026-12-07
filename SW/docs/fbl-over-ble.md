# Firmware update over Bluetooth (FBL / BLE DFU): handoff notes

Status: **discussed, not started.** Nothing in the firmware has changed yet. The next step
is to write an implementation plan and get it approved before touching code.
Source: Claude Code session `4af3846a-ecd5-4681-b06d-afd9cec2f580` (2026-12-07, ~00:22–00:50).

## Approach agreed in principle

Zephyr's standard stack: **MCUboot** (bootloader) + **MCUmgr / SMP over BLE** (update protocol).
Both are in upstream Zephyr 4.4, which the project already uses.

How an update works:
1. The client uploads the new image over BLE into slot 1 while the old firmware keeps running.
2. Reboot: MCUboot checks the image signature and swaps it in.
3. The new image starts in test mode and confirms itself once healthy (config loaded, BLE
   advertising). If it crashes or never confirms, MCUboot rolls back on the next reboot.
4. A power cut during a swap is safe: the swap resumes on the next boot.

## Proposed flash layout (XIAO nRF52840, internal flash only)

```
0x00000  reserved (SoftDevice area, unused)        156 kB
0x27000  MCUboot                                   ~48 kB
         slot 0: running firmware                 ~368 kB
         slot 1: incoming update                  ~368 kB
0xEC000  settings storage (unchanged)               32 kB
0xF4000  UF2 bootloader (unchanged)                 48 kB
```

The firmware was ~190 kB at the time, so the slots have room. The XIAO's stock UF2 bootloader
starts whatever is at 0x27000, so MCUboot sits there. USB/UF2 stays as the recovery path
whenever the cover is off. The 2 MB external flash could hold slot 1 instead; this was judged
not worth the extra MCUboot complexity.

## Security requirements

- **Signed images only**: ECDSA P-256 or Ed25519, with our own key. Never the public MCUboot test key.
- **Signing key outside git**, backed up. Losing it means updates only over USB.
- **Update service only for the bonded phone**: SMP requires an authenticated, encrypted link
  (the LESC passkey pairing from `ble-protocol.md`). Unpaired devices and Home Assistant cannot use it.
- **No downgrades**: MCUboot refuses images older than the running one.
- **Don't use** the stock XIAO bootloader's own BLE DFU: it accepts unsigned images and has no
  access control.

## Firmware changes needed

1. **Build**: enable MCUboot via sysbuild (`sysbuild.conf`); add `mcuboot` to `west.yml`.
   The build then produces `zephyr.signed.bin`.
2. **Flash layout**: board overlay splitting the 788 kB app area as above. Settings storage
   and the UF2 bootloader are untouched.
3. **Signing key**: generate it, keep it out of git, point the build at it.
4. **`prj.conf`**: MCUmgr over BLE (image + OS management), authenticated link required,
   larger BLE buffers for upload speed.
5. **Code (~20 lines)**: self-confirm after a healthy boot; embed the firmware version so
   `GET_STATE` and the update tools agree.
6. **One-time USB install** of the first MCUboot build (UF2), before the cover is closed.

Motion, schedule and the existing BLE protocol don't change. SMP is a second BLE service
next to ours.

## Clients (no custom client needed)

- **Phone**: nRF Connect Device Manager (Nordic, Android/iOS): pick the device and the signed
  image, then upload. It handles test-boot and confirm. Its open-source library can be
  embedded in our Android app later for an "Update firmware" button.
- **PC (Windows)**: `smpmgr` (Python, uses bleak like `tools/ble_client.py`), e.g.
  `smpmgr --ble LSF-1A2B upgrade build/zephyr/zephyr.signed.bin`. AuTerm (GUI, also over USB
  serial). The Go `mcumgr` has poor BLE support on Windows.

## Costs and open risks

- About 50 kB flash for MCUboot, plus 20–30 kB for the update service.
- **Not yet verified**: that the stock UF2 bootloader starts MCUboot cleanly at 0x27000 on
  this board. Test this first.
- Firmware size has grown since (BLE, scheduler): re-check that it fits a ~368 kB slot.
