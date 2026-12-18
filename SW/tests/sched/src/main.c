/* Scheduler against a fake clock, config and motion. */
#include <errno.h>
#include <string.h>

#include <zephyr/kernel.h>
#include <zephyr/ztest.h>

#include "clock.h"
#include "config.h"
#include "evlog.h"
#include "motion.h"
#include "scheduler.h"

#define TZ_DENVER "MST7MDT,M3.2.0,M11.1.0"
#define EVENING 1797567540LL /* Thu 2026-12-17 21:19:00 MST */

static struct sched_entry sched[SCHED_MAX];
static int64_t now;
static int fired;
static int last_action;

int config_get_sched(unsigned int i, struct sched_entry *out)
{
	*out = sched[i];
	return 0;
}
void config_set_sched_listener(config_listener_t cb)
{
	ARG_UNUSED(cb);
}
int64_t clock_now(void)
{
	return now;
}
void clock_get_tz(struct tz_info *out)
{
	zassert_ok(tz_parse(TZ_DENVER, out));
}
void clock_tz_changed(void)
{
}
void clock_set_listener(clock_listener_t cb)
{
	ARG_UNUSED(cb);
}
int motion_request(enum motion_action a, uint8_t src)
{
	ARG_UNUSED(src);
	fired++;
	last_action = a;
	return 0;
}
void evlog_add(uint8_t type, uint8_t src, uint8_t flags, const void *data, size_t len)
{
}

static int run_at(int64_t t)
{
	int before = fired;

	now = t;
	scheduler_kick();
	k_msleep(5);
	return fired - before;
}

static void *setup(void)
{
	scheduler_init();
	return NULL;
}

static void before(void *f)
{
	ARG_UNUSED(f);
	memset(sched, 0, sizeof(sched));
}

/* Seen on the device: tested at 21:19, then set to 21:45, which never ran. */
ZTEST(sched, test_edited_entry_runs_soon_after_old_one)
{
	sched[0] = (struct sched_entry){1, 0x7F, 21, 19, MOTION_OFF};
	zassert_equal(run_at(EVENING), 1);
	sched[0].minute = 45;
	zassert_equal(run_at(EVENING + 25 * 60), 0);
	zassert_equal(run_at(EVENING + 26 * 60), 1);
	zassert_equal(last_action, MOTION_OFF);
	zassert_equal(run_at(EVENING + 26 * 60 + 30), 0, "twice in one minute");
	zassert_equal(run_at(EVENING + 26 * 60 + 86400), 1, "next day");
}

ZTEST(sched, test_dst_end_fires_once)
{
	/* Sun 2026-11-01 01:30 MDT, then 01:30 MST an hour later. */
	const int64_t first = 1793518200LL;

	sched[1] = (struct sched_entry){1, 0x7F, 1, 30, MOTION_ON};
	zassert_equal(run_at(first), 1);
	zassert_equal(run_at(first + 3600), 0);
	zassert_equal(run_at(first + 3600 + 86400), 1);
}

ZTEST_SUITE(sched, NULL, setup, before, NULL, NULL);
