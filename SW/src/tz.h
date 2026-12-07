#ifndef TZ_H_
#define TZ_H_

#include <stdbool.h>
#include <stdint.h>

/*
 * Minimal POSIX TZ support, enough to keep schedules in local wall-clock
 * time across DST changes without a phone. Accepted form:
 *
 *   std offset [dst [offset] [,Mm.w.d[/time],Mm.w.d[/time]]]
 *
 * e.g. "CET-1CEST,M3.5.0,M10.5.0/3" or "EST5EDT,M3.2.0,M11.1.0" or "UTC0".
 * Names are 3+ letters or <...>-quoted ("<+03>-3"). Only the M rule form is
 * supported (the Jn / n forms are not used by real zone data). As in POSIX,
 * offsets are west-positive; tz_info stores them east-positive.
 * An empty string means UTC.
 */

struct tz_rule {
	uint8_t month;  /* 1..12 */
	uint8_t week;   /* 1..5, 5 = last */
	uint8_t wday;   /* 0 = Sunday .. 6 */
	int32_t time_s; /* local time of the change, seconds after midnight */
};

struct tz_info {
	int32_t std_off; /* seconds east of UTC */
	int32_t dst_off;
	bool has_dst;
	struct tz_rule start; /* given in standard time */
	struct tz_rule end;   /* given in daylight time */
};

struct civil_time {
	int32_t year;
	uint8_t month;  /* 1..12 */
	uint8_t day;    /* 1..31 */
	uint8_t hour;
	uint8_t minute;
	uint8_t second;
	uint8_t wday;   /* 0 = Monday .. 6 = Sunday (ISO, matches sched days) */
};

/* 0 or -EINVAL. On error *out is set to UTC. */
int tz_parse(const char *s, struct tz_info *out);

/* Seconds east of UTC in effect at the given UTC time. */
int32_t tz_offset(const struct tz_info *tz, int64_t utc);

/* Local wall-clock time for a UTC time. */
void tz_localtime(const struct tz_info *tz, int64_t utc, struct civil_time *out);

/* Helpers, exposed for tests. */
int64_t tz_days_from_civil(int32_t y, unsigned int m, unsigned int d);
void tz_civil_from_days(int64_t z, int32_t *y, unsigned int *m, unsigned int *d);

#endif
