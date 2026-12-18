#include "evlog_store.h"

#include <errno.h>
#include <string.h>

#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/crc.h>
#include <zephyr/sys/util.h>

#define SLOTS_PER_SECTOR (EVLOG_SECTOR_SIZE / EVLOG_SLOT_SIZE)
#define CRC_OFF EVLOG_REC_LEN
#define SEQ_ERASED 0xFFFFFFFFU

BUILD_ASSERT(EVLOG_REC_LEN + 2 <= EVLOG_SLOT_SIZE);

void evlog_rec_encode(const struct evlog_rec *rec, uint8_t out[EVLOG_REC_LEN])
{
	sys_put_le32(rec->seq, out + 0);
	sys_put_le32(rec->time, out + 4);
	sys_put_le16(rec->boot, out + 8);
	out[10] = rec->type;
	out[11] = rec->flags;
	out[12] = rec->src;
	memcpy(out + 13, rec->data, EVLOG_DATA_LEN);
}

void evlog_rec_decode(const uint8_t in[EVLOG_REC_LEN], struct evlog_rec *rec)
{
	rec->seq = sys_get_le32(in + 0);
	rec->time = sys_get_le32(in + 4);
	rec->boot = sys_get_le16(in + 8);
	rec->type = in[10];
	rec->flags = in[11];
	rec->src = in[12];
	memcpy(rec->data, in + 13, EVLOG_DATA_LEN);
}

static uint16_t slot_crc(const uint8_t *buf)
{
	return crc16_ccitt(0xFFFF, buf, EVLOG_REC_LEN);
}

/* 1: a good record for this slot, 0: not (erased, torn, stale), <0 error. */
static int read_slot(struct evlog_store *st, uint32_t pos, struct evlog_rec *rec,
		     bool *erased)
{
	uint8_t buf[EVLOG_SLOT_SIZE];
	int err = flash_area_read(st->fa, (off_t)pos * EVLOG_SLOT_SIZE, buf, sizeof(buf));

	if (err) {
		return err;
	}
	if (erased) {
		*erased = true;
		for (size_t i = 0; i < sizeof(buf); i++) {
			if (buf[i] != 0xFF) {
				*erased = false;
				break;
			}
		}
	}
	evlog_rec_decode(buf, rec);
	if (rec->seq == SEQ_ERASED || sys_get_le16(buf + CRC_OFF) != slot_crc(buf) ||
	    rec->seq % st->slots != pos) {
		return 0;
	}
	return 1;
}

int evlog_store_init(struct evlog_store *st, const struct flash_area *fa)
{
	uint32_t sectors = fa->fa_size / EVLOG_SECTOR_SIZE;
	struct evlog_rec rec, last = {0};
	bool found = false;
	bool erased;
	int r;

	if (sectors < 2) {
		return -EINVAL;
	}
	st->fa = fa;
	st->slots = sectors * SLOTS_PER_SECTOR;
	st->next = 0;
	st->last_boot = 0;

	/* The newest sector is the one whose first record has the highest seq. */
	for (uint32_t s = 0; s < sectors; s++) {
		r = read_slot(st, s * SLOTS_PER_SECTOR, &rec, NULL);
		if (r < 0) {
			return r;
		}
		if (r == 1 && (!found || rec.seq > last.seq)) {
			last = rec;
			found = true;
		}
	}
	if (!found) {
		return 0;
	}

	/* Then the last good record in a row inside it. */
	uint32_t pos = last.seq % st->slots;

	for (uint32_t i = 1; i < SLOTS_PER_SECTOR; i++) {
		r = read_slot(st, pos + i, &rec, NULL);
		if (r < 0) {
			return r;
		}
		if (r == 0 || rec.seq != last.seq + 1) {
			break;
		}
		last = rec;
	}
	st->next = last.seq + 1;
	st->last_boot = last.boot;

	/* NOR flash can't be rewritten without an erase: if the next slot isn't
	 * blank (a write torn by a power cut), start over in a fresh sector. */
	if (st->next % SLOTS_PER_SECTOR != 0) {
		r = read_slot(st, st->next % st->slots, &rec, &erased);
		if (r < 0) {
			return r;
		}
		if (!erased) {
			st->next = ROUND_UP(st->next, SLOTS_PER_SECTOR);
		}
	}
	return 0;
}

int evlog_store_append(struct evlog_store *st, struct evlog_rec *rec)
{
	uint8_t buf[EVLOG_SLOT_SIZE];
	uint32_t pos = st->next % st->slots;
	int err = 0;

	rec->seq = st->next++;

	if (pos % SLOTS_PER_SECTOR == 0) {
		err = flash_area_erase(st->fa, (off_t)pos * EVLOG_SLOT_SIZE, EVLOG_SECTOR_SIZE);
		if (err) {
			return err;
		}
	}
	memset(buf, 0xFF, sizeof(buf));
	evlog_rec_encode(rec, buf);
	sys_put_le16(slot_crc(buf), buf + CRC_OFF);
	err = flash_area_write(st->fa, (off_t)pos * EVLOG_SLOT_SIZE, buf, sizeof(buf));
	if (err == 0) {
		st->last_boot = rec->boot;
	}
	return err;
}

size_t evlog_store_read(struct evlog_store *st, uint32_t from, struct evlog_rec *out,
			size_t max, uint32_t *resume)
{
	uint32_t oldest = st->next > st->slots ? st->next - st->slots : 0;
	uint32_t seq = MAX(from, oldest);
	size_t n = 0;

	if (seq > st->next) {
		/* A cursor from before the log was reset: nothing newer. */
		seq = st->next;
	}
	for (; seq < st->next && n < max; seq++) {
		if (read_slot(st, seq % st->slots, &out[n], NULL) == 1 && out[n].seq == seq) {
			n++;
		}
	}
	*resume = seq;
	return n;
}
