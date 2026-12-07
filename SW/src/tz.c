#include "tz.h"

#include <ctype.h>
#include <errno.h>
#include <stddef.h>

/* Days since 1970-01-01 for a proleptic Gregorian date
 * (H. Hinnant's algorithm, valid for any year). */
int64_t tz_days_from_civil(int32_t y, unsigned int m, unsigned int d)
{
	y -= m <= 2;
	const int64_t era = (y >= 0 ? y : y - 399) / 400;
	const unsigned int yoe = (unsigned int)(y - era * 400);
	const unsigned int doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
	const unsigned int doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;

	return era * 146097 + (int64_t)doe - 719468;
}

void tz_civil_from_days(int64_t z, int32_t *y, unsigned int *m, unsigned int *d)
{
	z += 719468;
	const int64_t era = (z >= 0 ? z : z - 146096) / 146097;
	const unsigned int doe = (unsigned int)(z - era * 146097);
	const unsigned int yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
	const unsigned int doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
	const unsigned int mp = (5 * doy + 2) / 153;

	*d = doy - (153 * mp + 2) / 5 + 1;
	*m = mp < 10 ? mp + 3 : mp - 9;
	*y = (int32_t)(yoe + era * 400 + (*m <= 2));
}

/* 0 = Sunday, like POSIX rules. 1970-01-01 was a Thursday. */
static unsigned int weekday_sun0(int64_t days)
{
	int64_t w = (days + 4) % 7;

	return (unsigned int)(w < 0 ? w + 7 : w);
}

static int64_t floor_div(int64_t a, int64_t b)
{
	int64_t q = a / b;

	return (a % b != 0 && ((a < 0) != (b < 0))) ? q - 1 : q;
}

/* ---- parser -------------------------------------------------------------- */

static const char *parse_name(const char *p)
{
	const char *start;

	if (*p == '<') {
		start = ++p;
		while (*p && *p != '>') {
			p++;
		}
		if (*p != '>' || p - start < 3) {
			return NULL;
		}
		return p + 1;
	}
	start = p;
	while (isalpha((unsigned char)*p)) {
		p++;
	}
	return p - start >= 3 ? p : NULL;
}

static const char *parse_uint(const char *p, int max, int *out)
{
	int v = 0;

	if (!isdigit((unsigned char)*p)) {
		return NULL;
	}
	while (isdigit((unsigned char)*p)) {
		v = v * 10 + (*p++ - '0');
		if (v > max) {
			return NULL;
		}
	}
	*out = v;
	return p;
}

/* [+-]hh[:mm[:ss]], returned in seconds. */
static const char *parse_hms(const char *p, int max_hours, int32_t *out)
{
	int sign = 1;
	int h, m = 0, s = 0;

	if (*p == '+' || *p == '-') {
		sign = *p == '-' ? -1 : 1;
		p++;
	}
	p = parse_uint(p, max_hours, &h);
	if (!p) {
		return NULL;
	}
	if (*p == ':') {
		p = parse_uint(p + 1, 59, &m);
		if (!p) {
			return NULL;
		}
		if (*p == ':') {
			p = parse_uint(p + 1, 59, &s);
			if (!p) {
				return NULL;
			}
		}
	}
	*out = sign * (h * 3600 + m * 60 + s);
	return p;
}

static const char *parse_rule(const char *p, struct tz_rule *r)
{
	int month, week, wday;

	if (*p++ != 'M') {
		return NULL;
	}
	p = parse_uint(p, 12, &month);
	if (!p || month < 1 || *p++ != '.') {
		return NULL;
	}
	p = parse_uint(p, 5, &week);
	if (!p || week < 1 || *p++ != '.') {
		return NULL;
	}
	p = parse_uint(p, 6, &wday);
	if (!p) {
		return NULL;
	}
	r->month = (uint8_t)month;
	r->week = (uint8_t)week;
	r->wday = (uint8_t)wday;
	r->time_s = 2 * 3600;
	if (*p == '/') {
		/* Extended POSIX allows -167..167 hours. */
		p = parse_hms(p + 1, 167, &r->time_s);
	}
	return p;
}

int tz_parse(const char *s, struct tz_info *out)
{
	struct tz_info t = {0};
	const char *p = s;
	int32_t off;

	*out = t;
	if (s == NULL || *s == '\0') {
		return 0;
	}

	p = parse_name(p);
	if (!p) {
		return -EINVAL;
	}
	p = parse_hms(p, 24, &off);
	if (!p) {
		return -EINVAL;
	}
	t.std_off = -off;

	if (*p == '\0') {
		*out = t;
		return 0;
	}

	p = parse_name(p);
	if (!p) {
		return -EINVAL;
	}
	t.has_dst = true;
	t.dst_off = t.std_off + 3600;
	if (*p != ',' && *p != '\0') {
		p = parse_hms(p, 24, &off);
		if (!p) {
			return -EINVAL;
		}
		t.dst_off = -off;
	}
	if (*p != ',') {
		/* A DST name without rules: POSIX leaves the dates
		 * implementation-defined; refuse rather than guess. */
		return -EINVAL;
	}
	p = parse_rule(p + 1, &t.start);
	if (!p || *p != ',') {
		return -EINVAL;
	}
	p = parse_rule(p + 1, &t.end);
	if (!p || *p != '\0') {
		return -EINVAL;
	}
	*out = t;
	return 0;
}

/* ---- conversion ---------------------------------------------------------- */

static bool is_leap(int32_t y)
{
	return (y % 4 == 0 && y % 100 != 0) || y % 400 == 0;
}

static unsigned int days_in_month(int32_t y, unsigned int m)
{
	static const uint8_t dim[12] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};

	return m == 2 && is_leap(y) ? 29 : dim[m - 1];
}

/* Local seconds since the epoch at which the rule fires in year y. */
static int64_t rule_local(const struct tz_rule *r, int32_t y)
{
	int64_t first = tz_days_from_civil(y, r->month, 1);
	unsigned int first_wday = weekday_sun0(first);
	unsigned int day = 1 + (r->wday + 7 - first_wday) % 7 + (r->week - 1) * 7;

	while (day > days_in_month(y, r->month)) {
		day -= 7; /* week 5 = last occurrence */
	}
	return (first + day - 1) * 86400 + r->time_s;
}

int32_t tz_offset(const struct tz_info *tz, int64_t utc)
{
	if (!tz->has_dst) {
		return tz->std_off;
	}

	int32_t y;
	unsigned int m, d;

	tz_civil_from_days(floor_div(utc + tz->std_off, 86400), &y, &m, &d);

	/* Start is in standard time, end in daylight time. */
	int64_t start = rule_local(&tz->start, y) - tz->std_off;
	int64_t end = rule_local(&tz->end, y) - tz->dst_off;
	bool dst;

	if (start < end) {
		dst = utc >= start && utc < end; /* northern hemisphere */
	} else {
		dst = !(utc >= end && utc < start); /* southern */
	}
	return dst ? tz->dst_off : tz->std_off;
}

void tz_localtime(const struct tz_info *tz, int64_t utc, struct civil_time *out)
{
	int64_t local = utc + tz_offset(tz, utc);
	int64_t days = floor_div(local, 86400);
	int64_t secs = local - days * 86400;
	unsigned int m, d;

	tz_civil_from_days(days, &out->year, &m, &d);
	out->month = (uint8_t)m;
	out->day = (uint8_t)d;
	out->hour = (uint8_t)(secs / 3600);
	out->minute = (uint8_t)(secs / 60 % 60);
	out->second = (uint8_t)(secs % 60);
	out->wday = (uint8_t)((weekday_sun0(days) + 6) % 7);
}
