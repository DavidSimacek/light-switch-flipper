/*
 * Unit tests for the POSIX TZ parser. Expected transition instants come
 * from Python's zoneinfo (IANA data) for 2026.
 */
#include <zephyr/ztest.h>

#include "tz.h"

#define PRAGUE "CET-1CEST,M3.5.0,M10.5.0/3"
#define NEW_YORK "EST5EDT,M3.2.0,M11.1.0"
#define SYDNEY "AEST-10AEDT,M10.1.0,M4.1.0/3"

static void check_transition(const char *s, int64_t at, int32_t before, int32_t after)
{
	struct tz_info t;

	zassert_ok(tz_parse(s, &t), "%s", s);
	zassert_equal(tz_offset(&t, at - 1), before, "%s before %lld", s, at);
	zassert_equal(tz_offset(&t, at), after, "%s at %lld", s, at);
}

ZTEST(tz, test_civil)
{
	int32_t y;
	unsigned int m, d;

	zassert_equal(tz_days_from_civil(1970, 1, 1), 0);
	zassert_equal(tz_days_from_civil(2000, 3, 1), 11017);
	zassert_equal(tz_days_from_civil(1969, 12, 31), -1);

	tz_civil_from_days(11017, &y, &m, &d);
	zassert_true(y == 2000 && m == 3 && d == 1);
	tz_civil_from_days(tz_days_from_civil(2028, 2, 29), &y, &m, &d);
	zassert_true(y == 2028 && m == 2 && d == 29);
}

ZTEST(tz, test_prague)
{
	check_transition(PRAGUE, 1774746000, 3600, 7200);
	check_transition(PRAGUE, 1792890000, 7200, 3600);
}

ZTEST(tz, test_new_york)
{
	check_transition(NEW_YORK, 1772953200, -18000, -14400);
	check_transition(NEW_YORK, 1793512800, -14400, -18000);
}

ZTEST(tz, test_sydney_southern)
{
	check_transition(SYDNEY, 1775318400, 39600, 36000);
	check_transition(SYDNEY, 1791043200, 36000, 39600);
}

ZTEST(tz, test_fixed_and_empty)
{
	struct tz_info t;

	zassert_ok(tz_parse("", &t));
	zassert_equal(tz_offset(&t, 1767225600), 0);
	zassert_ok(tz_parse("UTC0", &t));
	zassert_equal(tz_offset(&t, 1767225600), 0);
	zassert_ok(tz_parse("<+03>-3", &t));
	zassert_equal(tz_offset(&t, 1767225600), 3 * 3600);
	zassert_ok(tz_parse("IST-5:30", &t));
	zassert_equal(tz_offset(&t, 1767225600), 5 * 3600 + 30 * 60);
}

ZTEST(tz, test_invalid)
{
	struct tz_info t;

	zassert_equal(tz_parse("CET", &t), -EINVAL);
	zassert_equal(tz_parse("XX-1", &t), -EINVAL);
	zassert_equal(tz_parse("CET-1CEST", &t), -EINVAL);
	zassert_equal(tz_parse("CET-1CEST,J60,J300", &t), -EINVAL);
	zassert_equal(tz_parse("CET-1CEST,M13.5.0,M10.5.0", &t), -EINVAL);
	zassert_equal(tz_parse("CET-1CEST,M3.5.0,M10.5.0junk", &t), -EINVAL);
	/* A failed parse leaves UTC. */
	zassert_equal(tz_offset(&t, 1767225600), 0);
}

ZTEST(tz, test_localtime)
{
	struct tz_info t;
	struct civil_time lt;

	zassert_ok(tz_parse(PRAGUE, &t));
	/* 2026-01-01 00:00 UTC = 01:00 CET, a Thursday (ISO wday 3). */
	tz_localtime(&t, 1767225600, &lt);
	zassert_true(lt.year == 2026 && lt.month == 1 && lt.day == 1);
	zassert_true(lt.hour == 1 && lt.minute == 0 && lt.second == 0);
	zassert_equal(lt.wday, 3);

	/* Summer: 2026-07-01 12:34:56 UTC = 14:34:56 CEST, a Wednesday. */
	tz_localtime(&t, 1782909296, &lt);
	zassert_true(lt.month == 7 && lt.day == 1 && lt.hour == 14 && lt.minute == 34 &&
		     lt.second == 56);
	zassert_equal(lt.wday, 2);
}

ZTEST_SUITE(tz, NULL, NULL, NULL, NULL, NULL);
