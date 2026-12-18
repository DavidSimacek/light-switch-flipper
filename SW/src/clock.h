#ifndef CLOCK_H_
#define CLOCK_H_

#include <stdbool.h>
#include <stdint.h>

#include "tz.h"

/*
 * Wall clock: UTC epoch seconds = boot offset + uptime. The board has no
 * battery-backed RTC, so after every power-up the clock is invalid until a
 * controller sends the time; the scheduler stays paused until then.
 * Drift comes from the 32.768 kHz crystal, a couple of seconds per day,
 * corrected at every sync.
 */

/* Unix time (UTC) from a controller (src: EV_SRC_*). Logs the correction
 * and calls the listener. */
void clock_set(int64_t utc, uint8_t src);

bool clock_valid(void);

/* Current UTC seconds, or -1 when not synced since boot. */
int64_t clock_now(void);

/* Parsed copy of the stored TZ (reparsed when it changes). */
void clock_get_tz(struct tz_info *out);

/* Reload the TZ from config after it changed. */
void clock_tz_changed(void);

typedef void (*clock_listener_t)(void);
void clock_set_listener(clock_listener_t cb);

void clock_init(void);

#endif
