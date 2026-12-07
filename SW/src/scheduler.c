#include "scheduler.h"

#include <errno.h>

#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

#include "clock.h"
#include "motion.h"

#define REFIRE_GUARD_S (90 * 60)
#define BUSY_RETRY_MS 1000

static struct k_work_delayable tick_work;
static int64_t last_fired[SCHED_MAX];

bool scheduler_entry_due(const struct sched_entry *e, const struct civil_time *lt)
{
	return e->enabled && (e->days & BIT(lt->wday)) && e->hour == lt->hour &&
	       e->minute == lt->minute;
}

static void tick(struct k_work *work)
{
	ARG_UNUSED(work);
	int64_t now = clock_now();

	if (now < 0) {
		return; /* paused until clock_set() kicks us again */
	}

	struct tz_info tz;
	struct civil_time lt;

	clock_get_tz(&tz);
	tz_localtime(&tz, now, &lt);

	/* The highest matching index wins if several share a minute. */
	int due = -1;

	for (int i = 0; i < SCHED_MAX; i++) {
		struct sched_entry e;

		(void)config_get_sched(i, &e);
		if (scheduler_entry_due(&e, &lt) &&
		    (last_fired[i] == 0 || now - last_fired[i] >= REFIRE_GUARD_S)) {
			due = i;
		}
	}

	if (due >= 0) {
		struct sched_entry e;

		(void)config_get_sched(due, &e);
		int err = motion_request((enum motion_action)e.action);

		if (err == -EBUSY) {
			k_work_reschedule(&tick_work, K_MSEC(BUSY_RETRY_MS));
			return;
		}
		printk("sched: entry %d -> %s (%d)\n", due, e.action == MOTION_ON ? "on" : "off",
		       err);
		/* Mark every entry of this minute as done, not just the winner. */
		for (int i = 0; i < SCHED_MAX; i++) {
			struct sched_entry o;

			(void)config_get_sched(i, &o);
			if (scheduler_entry_due(&o, &lt)) {
				last_fired[i] = now;
			}
		}
	}

	/* Wake just after the next minute boundary. */
	k_work_reschedule(&tick_work, K_MSEC((60 - now % 60) * 1000 + 200));
}

void scheduler_kick(void)
{
	k_work_reschedule(&tick_work, K_NO_WAIT);
}

static void on_tz_or_sched_change(void)
{
	clock_tz_changed();
	scheduler_kick();
}

void scheduler_init(void)
{
	k_work_init_delayable(&tick_work, tick);
	config_set_sched_listener(on_tz_or_sched_change);
	clock_set_listener(scheduler_kick);
}
