#ifndef SCHEDULER_H_
#define SCHEDULER_H_

#include <stdbool.h>

#include "config.h"
#include "tz.h"

/*
 * Autonomous actions. Wakes at every wall-clock minute while the clock is
 * valid and runs the entries matching the local weekday, hour and minute.
 * An action missed because the clock was invalid (or the device was off) is
 * skipped, never replayed late. An unchanged entry fires at most once per
 * 90 min, so the repeated hour when DST ends does not flip the switch twice;
 * giving it another time or action lifts that at once.
 */

void scheduler_init(void);

/* Re-evaluate now: call after the clock, TZ or schedule changed. */
void scheduler_kick(void);

/* True when the entry should run at this local time. */
bool scheduler_entry_due(const struct sched_entry *e, const struct civil_time *lt);

#endif
