/*
 * Unit tests for the event log ring (src/evlog_store.c) on the flash
 * simulator. The 16 kB storage partition gives 4 sectors of 128 slots, so
 * wrapping around takes only 512 records.
 */
#include <zephyr/storage/flash_map.h>
#include <zephyr/ztest.h>

#include "evlog_store.h"

#define SPS (EVLOG_SECTOR_SIZE / EVLOG_SLOT_SIZE)

static const struct flash_area *fa;
static struct evlog_store st;

static void append_n(uint32_t n, uint16_t boot)
{
	for (uint32_t i = 0; i < n; i++) {
		struct evlog_rec r = {.time = 1000 + st.next, .boot = boot, .type = 3,
				      .src = 0x21, .data = {(uint8_t)st.next, 0xAB}};

		zassert_ok(evlog_store_append(&st, &r));
	}
}

/* Reads everything from `from` in small chunks; checks order and content. */
static uint32_t read_all(uint32_t from, uint32_t *first, uint32_t *last)
{
	struct evlog_rec recs[3];
	uint32_t count = 0, resume;
	size_t n;

	*first = UINT32_MAX;
	do {
		n = evlog_store_read(&st, from, recs, ARRAY_SIZE(recs), &resume);
		for (size_t i = 0; i < n; i++) {
			if (*first == UINT32_MAX) {
				*first = recs[i].seq;
			} else {
				zassert_equal(recs[i].seq, *last + 1, "gap after %u", *last);
			}
			zassert_equal(recs[i].time, 1000 + recs[i].seq);
			zassert_equal(recs[i].data[0], (uint8_t)recs[i].seq);
			zassert_equal(recs[i].data[1], 0xAB);
			*last = recs[i].seq;
			count++;
		}
		zassert_true(resume >= from);
		from = resume;
	} while (n > 0);
	return count;
}

static void *setup(void)
{
	zassert_ok(flash_area_open(PARTITION_ID(storage_partition), &fa));
	return NULL;
}

static void before(void *f)
{
	ARG_UNUSED(f);
	zassert_ok(flash_area_erase(fa, 0, fa->fa_size));
	zassert_ok(evlog_store_init(&st, fa));
}

ZTEST(evlog, test_empty)
{
	uint32_t first, last;

	zassert_equal(st.slots, 4 * SPS);
	zassert_equal(st.next, 0);
	zassert_equal(st.last_boot, 0);
	zassert_equal(read_all(0, &first, &last), 0);
}

ZTEST(evlog, test_append_and_reopen)
{
	uint32_t first, last;

	append_n(10, 7);
	zassert_ok(evlog_store_init(&st, fa));
	zassert_equal(st.next, 10);
	zassert_equal(st.last_boot, 7);
	zassert_equal(read_all(0, &first, &last), 10);
	zassert_equal(first, 0);
	zassert_equal(last, 9);
	zassert_equal(read_all(4, &first, &last), 6);
	zassert_equal(first, 4);
}

ZTEST(evlog, test_wrap)
{
	uint32_t first, last;
	uint32_t total = 2 * st.slots + 276; /* mid-sector, third lap */

	append_n(total, 1);
	/* The current sector holds 20 new records, the other three are intact. */
	uint32_t written_in_cur = total % SPS;
	uint32_t expect_first = total - st.slots + (SPS - written_in_cur);

	zassert_equal(read_all(0, &first, &last), total - expect_first);
	zassert_equal(first, expect_first);
	zassert_equal(last, total - 1);

	zassert_ok(evlog_store_init(&st, fa));
	zassert_equal(st.next, total);
	append_n(5, 2);
	zassert_ok(evlog_store_init(&st, fa));
	zassert_equal(st.next, total + 5);
	zassert_equal(st.last_boot, 2);
}

ZTEST(evlog, test_wrap_on_sector_boundary)
{
	uint32_t first, last;

	append_n(st.slots + SPS, 1); /* next write erases sector 1 */
	zassert_ok(evlog_store_init(&st, fa));
	zassert_equal(st.next, st.slots + SPS);
	zassert_equal(read_all(0, &first, &last), st.slots);
	zassert_equal(first, SPS);
}

ZTEST(evlog, test_torn_write)
{
	uint32_t first, last;
	uint8_t junk[8] = {0x12, 0x34, 0x00, 0x00, 0x55, 0x66, 0x77, 0x88};

	append_n(40, 3);
	/* A power cut in the middle of writing record 40. */
	zassert_ok(flash_area_write(fa, 40 * EVLOG_SLOT_SIZE, junk, sizeof(junk)));

	zassert_ok(evlog_store_init(&st, fa));
	zassert_equal(st.next, SPS, "continues in a fresh sector");
	append_n(3, 4);

	/* Everything before the tear, then a jump to the fresh sector. */
	struct evlog_rec recs[50];
	uint32_t resume;

	zassert_equal(evlog_store_read(&st, 0, recs, ARRAY_SIZE(recs), &resume), 43);
	zassert_equal(recs[39].seq, 39);
	zassert_equal(recs[40].seq, SPS);
	zassert_equal(recs[40].boot, 4);
	zassert_equal(resume, SPS + 3);
	zassert_equal(read_all(SPS, &first, &last), 3);
}

ZTEST(evlog, test_corrupt_record_skipped)
{
	struct evlog_rec recs[10];
	uint32_t resume;
	uint8_t zero[4] = {0};

	append_n(10, 1);
	/* Clear bits in record 5's time field: its CRC fails, readers skip it. */
	zassert_ok(flash_area_write(fa, 5 * EVLOG_SLOT_SIZE + 4, zero, sizeof(zero)));
	zassert_equal(evlog_store_read(&st, 0, recs, ARRAY_SIZE(recs), &resume), 9);
	zassert_equal(recs[4].seq, 4);
	zassert_equal(recs[5].seq, 6);
	zassert_equal(resume, 10);
}

ZTEST(evlog, test_cursor_past_end)
{
	struct evlog_rec r;
	uint32_t resume;

	append_n(5, 1);
	zassert_equal(evlog_store_read(&st, 100, &r, 1, &resume), 0);
	zassert_equal(resume, 5);
}

ZTEST_SUITE(evlog, NULL, setup, before, NULL, NULL);
