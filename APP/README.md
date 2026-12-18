# Android app

Controls the light switch flipper over Bluetooth LE. It implements the protocol in
[`SW/docs/ble-protocol.md`](../SW/docs/ble-protocol.md); `SW/tools/ble_client.py` is the
reference client it is tested against.

| Tab | What it does |
|---|---|
| Control | ON / OFF / idle / release, switch state, device time, firmware version, warnings (not calibrated, clock not set) |
| Schedule | the 16 weekly entries: add, edit, enable/disable, delete |
| Calibrate | move the servo (slider, ±10/±50 µs), store ON/OFF/idle, kicks, timings, end mode, test flips |
| Log | the device's event log, newest first; only new events are fetched |

Kotlin + Jetpack Compose, Android 13 (API 33) or newer.

## How it talks to the device

- **Setup:** scan for the service UUID, pair (Just Works on the open-pairing firmware, passkey
  otherwise), then ask for a controller key over the bonded link (`LIST_KEYS`, `ADD_KEY` on a
  free slot). The key is stored encrypted with an Android Keystore key.
- **Every connection:** the app connects while it's open and disconnects when it goes to the
  background. The device runs its schedule on its own. Each connection first sends `SET_TIME`
  with the phone's clock and time zone, converted to a POSIX TZ string (`PosixTz.kt`), so the
  schedule follows summer and winter time without the phone. Then it loads state, calibration,
  schedule and new log events. STATE events keep the Control tab live.
- **Event log:** the first fetch takes the newest 300 events, after that only new ones
  (`GET_LOG` from the last cursor). They are cached in the app's files.

Code: `protocol/` (frames, HMAC, payloads, TZ, log decoding; no Android dependencies, unit
tested), `ble/` (GATT as coroutines, scanning, bonding), `data/` (saved device, key, log
cache), `ui/` (ViewModel and screens).

## Build

Needs JDK 17+ and the Android SDK (platform 37.2, build-tools 37). With the command-line
SDK in `~/Android/Sdk`:

```bash
cd APP
echo "sdk.dir=$HOME/Android/Sdk" > local.properties
./gradlew testDebugUnitTest      # protocol and TZ tests
./gradlew assembleDebug          # app/build/outputs/apk/debug/app-debug.apk
./gradlew installDebug           # onto a phone connected with USB debugging
```

Or open `APP/` in Android Studio.

## Notes

- **Factory reset or `unpair` on the device:** the phone still holds the old bond. Remove the
  device in Android's Bluetooth settings, then set it up again in the app.
- **Forget this device** (menu) only clears the phone's side. The key slot stays used on the
  device until a factory reset.
