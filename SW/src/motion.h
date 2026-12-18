#ifndef MOTION_H_
#define MOTION_H_

#include <stdbool.h>
#include <stdint.h>

/*
 * Runs flip sequences on a dedicated work queue, so callers (serial, BLE,
 * scheduler) never block on servo timing. One sequence at a time: a request
 * made while busy is refused with -EBUSY.
 *
 * ON sequence (OFF is the mirror image), using the stored motion_cfg:
 *   1. pre-swing: idle + kick_on_us towards the OFF side, wait kick_ms
 *      (skipped when kick_on_us is 0)
 *   2. on_us, wait travel_ms
 *   3. end mode: back to idle (wait return_ms) or stay; then stop pulses or
 *      keep holding.
 * Holding is capped: servo.c releases any position after 3 s.
 */

enum motion_action {
	MOTION_NONE = 0,
	MOTION_ON = 1,
	MOTION_OFF = 2,
	MOTION_IDLE = 3,    /* go to idle; hold only with END_IDLE_HOLD */
	MOTION_RELEASE = 4, /* stop pulses where it is */
};

/* Last switch state commanded; the device has no sensor to read it back. */
enum switch_state {
	SWITCH_UNKNOWN = 0,
	SWITCH_ON = 1,
	SWITCH_OFF = 2,
};

void motion_init(void);

/* 0 if queued; -EBUSY, -EINVAL, or -EACCES when ON/OFF is requested but
 * the end points have not been calibrated yet. src (EV_SRC_*) goes into the
 * event log, with the outcome. */
int motion_request(enum motion_action action, uint8_t src);

/* Calibration: move straight to a pulse width. Refused while busy. */
int motion_jog(uint32_t us);

bool motion_busy(void);
enum switch_state motion_switch_state(void);

/* Called when the servo state changes: from the motion queue when a
 * sequence starts and ends, from the jog caller after a jog, and from the
 * system work queue when the servo watchdog releases. */
typedef void (*motion_listener_t)(void);
void motion_set_listener(motion_listener_t cb);

#endif
