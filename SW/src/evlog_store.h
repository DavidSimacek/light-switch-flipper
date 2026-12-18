#ifndef EVLOG_STORE_H_
#define EVLOG_STORE_H_

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include <zephyr/storage/flash_map.h>

/*
 * Ring buffer of fixed-size event records on a flash area, no RAM index.
 *
 * The area is split into 4 kB sectors of 32-byte slots. Record `seq` always
 * lives in slot seq % slots, so a reader finds any record directly. Writing
 * the first slot of a sector erases that sector first, dropping the oldest
 * 128 records. Each slot carries a CRC, so a slot torn by a power cut is
 * skipped, and at boot the next record continues after the last good one.
 *
 * Not thread-safe: evlog.c serializes the calls.
 */

#define EVLOG_SECTOR_SIZE 4096
#define EVLOG_SLOT_SIZE 32
#define EVLOG_DATA_LEN 7
#define EVLOG_REC_LEN 20 /* encoded size, also on the wire */

struct evlog_rec {
	uint32_t seq;
	uint32_t time;  /* UTC seconds, or seconds since boot with EV_F_UPTIME */
	uint16_t boot;  /* boot number, counts up from 1 */
	uint8_t type;   /* enum evlog_type */
	uint8_t flags;  /* EV_F_* */
	uint8_t src;    /* EV_SRC_* */
	uint8_t data[EVLOG_DATA_LEN];
};

struct evlog_store {
	const struct flash_area *fa;
	uint32_t slots;      /* capacity in records */
	uint32_t next;       /* seq of the next record */
	uint16_t last_boot;  /* boot number of the newest record, 0 if empty */
};

/* Finds the newest record. 0, or a flash error. */
int evlog_store_init(struct evlog_store *st, const struct flash_area *fa);

/* Writes rec as record st->next (sets rec->seq). The seq is used up even on
 * a flash error, which is returned. */
int evlog_store_append(struct evlog_store *st, struct evlog_rec *rec);

/* Copies up to max records with seq >= from, oldest first, skipping lost
 * ones. Returns the count; *resume is where the next read should start. */
size_t evlog_store_read(struct evlog_store *st, uint32_t from, struct evlog_rec *out,
			size_t max, uint32_t *resume);

/* Little-endian wire/flash layout of the first EVLOG_REC_LEN bytes. */
void evlog_rec_encode(const struct evlog_rec *rec, uint8_t out[EVLOG_REC_LEN]);
void evlog_rec_decode(const uint8_t in[EVLOG_REC_LEN], struct evlog_rec *rec);

#endif
