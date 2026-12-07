#ifndef BLE_H_
#define BLE_H_

#include <stdbool.h>

/*
 * BLE peripheral: advertising, pairing policy and the control service.
 *
 * - Pairing (LE Secure Connections, passkey entry, MITM) is accepted only
 *   during the first PAIRING_WINDOW after power-on, and only once a passkey
 *   has been provisioned over USB. Bonds are kept in settings.
 * - Anyone may connect, but every request is authenticated by proto.c
 *   (per-controller key or the bonded link). A connection that has not
 *   authenticated within 10 s, or that sends one bad frame, is dropped, and
 *   advertising pauses for a growing back-off after each failure.
 */

int ble_init(void);

/* True during the pairing window after power-on. */
bool ble_pairing_open(void);

int ble_bond_count(void);

/* Forgets every bond and controller key, clears the schedule and TZ, and
 * drops all connections. */
int ble_reset_security(void);

/* Pushes a STATE event to every authenticated connection. */
void ble_notify_state(void);

#endif
