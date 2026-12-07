#include "clock.h"

#include <zephyr/kernel.h>

#include "config.h"

static K_MUTEX_DEFINE(lock);
static bool valid;
static int64_t boot_utc_ms; /* UTC milliseconds at uptime 0 */
static struct tz_info tz;
static clock_listener_t listener;

void clock_init(void)
{
	clock_tz_changed();
}

void clock_set(int64_t utc)
{
	k_mutex_lock(&lock, K_FOREVER);
	boot_utc_ms = utc * 1000 - k_uptime_get();
	valid = true;
	k_mutex_unlock(&lock);
	if (listener) {
		listener();
	}
}

bool clock_valid(void)
{
	k_mutex_lock(&lock, K_FOREVER);
	bool v = valid;

	k_mutex_unlock(&lock);
	return v;
}

int64_t clock_now(void)
{
	int64_t now = -1;

	k_mutex_lock(&lock, K_FOREVER);
	if (valid) {
		now = (boot_utc_ms + k_uptime_get()) / 1000;
	}
	k_mutex_unlock(&lock);
	return now;
}

void clock_get_tz(struct tz_info *out)
{
	k_mutex_lock(&lock, K_FOREVER);
	*out = tz;
	k_mutex_unlock(&lock);
}

void clock_tz_changed(void)
{
	char s[TZ_MAX_LEN];
	struct tz_info t;

	config_get_tz(s);
	/* config_set_tz callers validate first; a bad stored value falls back
	 * to UTC inside tz_parse. */
	(void)tz_parse(s, &t);
	k_mutex_lock(&lock, K_FOREVER);
	tz = t;
	k_mutex_unlock(&lock);
}

void clock_set_listener(clock_listener_t cb)
{
	listener = cb;
}
