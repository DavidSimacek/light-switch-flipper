#ifndef FBL_H
#define FBL_H

#include <stdbool.h>

/*
 * Firmware update over BLE (docs/fbl-over-ble.md): decide whether this
 * image stays.
 *
 * After an update MCUboot starts the new image in test mode. Call this once
 * at boot, after config and BLE are up:
 * - healthy: confirm the image FBL_CONFIRM_DELAY_S seconds later, so a crash
 *   in the first seconds still reverts to the old firmware;
 * - not healthy: reboot at once, and MCUboot puts the old image back.
 * An image that is already confirmed (normal boots, USB installs) is left
 * alone, so a broken config can never cause a boot loop.
 */
void fbl_boot_check(bool healthy);

#endif
