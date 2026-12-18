#include "scheduler.h"

#include <errno.h>

#include <zephyr/kernel.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/printk.h>

#include "clock.h"
#include "evlog.h"
#include "motion.h"

#define REFIRE_GUARD_S (90 * 60)
#define BUSY_RETRY_MS 1000
#define SKIP_LOOKBACK_S (7 * 24 * 3600) /* older misses aren't worth the CPU */

static struct k_work_delayable tick_work;
static int64_t last_fired[SCHED_MAX];
static struct sched_entry fired_entry[SCHED_MAX]; /* as it was when it fired */
static bool synced;

bool scheduler_entry_due(const struct sched_entry *e, const struct civil_time *lt)
{
	return e->enabled && (e->days & BIT(lt->wday)) && e->hour == lt->hour &&
	       e->minute == lt->minute;
}

/* The entry already ran for this wall-clock time: DST end repeats the hour, a
 * sync can step the clock back. An entry edited to another time or action is
 * a new one and must run, however recently the old one did. */
static bool already_fired(int i, const struct sched_entry *e, int64_t now)
{
	const struct sched_entry *f = &fired_entry[i];

	return last_fired[i] != 0 && now - last_fired[i] < REFIRE_GUARD_S &&
	       e->hour == f->hour && e->minute == f->minute && e->action == f->action;
}

/* At the first sync after boot: log the entries that fell due while the
 * clock was unknown and so didn't run. Minutes from boot up to, not
 * including, the current one (that one still runs normally). */
static void log_skipped(const struct tz_info *tz, int64_t now)
{
	int64_t from = now - k_uptime_get() / 1000;
	int64_t to = now - now % 60;
	unsigned int count = 0;
	uint8_t last = 0, last_action = 0;

	from = MAX(from, to - SKIP_LOOKBACK_S);
	for (int64_t t = ROUND_UP(from, 60); t < to; t += 60) {
		struct civil_time lt;

		tz_localtime(tz, t, &lt);
		for (int i = 0; i < SCHED_MAX; i++) {
			struct sched_entry e;

			(void)config_get_sched(i, &e);
			if (scheduler_entry_due(&e, &lt)) {
				count++;
				last = (uint8_t)i;
				last_action = e.action;
			}
		}
	}
	if (count > 0) {
		uint8_t d[4];

		sys_put_le16((uint16_t)MIN(count, UINT16_MAX), d);
		d[2] = last;
		d[3] = last_action;
		evlog_add(EV_SCHED_SKIPPED, EV_SRC_SYS, 0, d, sizeof(d));
		printk("sched: %u entries skipped before the first time sync\n", count);
	}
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

	if (!synced) {
		synced = true;
		log_skipped(&tz, now);
	}

	/* The highest matching index wins if several share a minute. */
	int due = -1;

	for (int i = 0; i < SCHED_MAX; i++) {
		struct sched_entry e;

		(void)config_get_sched(i, &e);
		if (scheduler_entry_due(&e, &lt) && !already_fired(i, &e, now)) {
			due = i;
		}
	}

	if (due >= 0) {
		struct sched_entry e;

		(void)config_get_sched(due, &e);
		int err = motion_request((enum motion_action)e.action, EV_SRC_SCHED(due));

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
				fired_entry[i] = o;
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
