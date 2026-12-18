#include "evlog.h"

#include <errno.h>
#include <string.h>

#include <app_version.h>
#include <zephyr/dfu/mcuboot.h>
#include <zephyr/drivers/hwinfo.h>
#include <zephyr/kernel.h>
#include <zephyr/storage/flash_map.h>
#include <zephyr/sys/atomic.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/printk.h>

#include "clock.h"
#include "tz.h"

#define QUEUE_LEN 16
#define WRITER_STACK 1536
#define WRITER_PRIO 10 /* below everything else: flash erases take ~50 ms */

K_MSGQ_DEFINE(ev_queue, sizeof(struct evlog_rec), QUEUE_LEN, 4);
K_THREAD_STACK_DEFINE(writer_stack, WRITER_STACK);
static struct k_thread writer_thread;

static K_MUTEX_DEFINE(lock);
static struct evlog_store store;
static bool ready;
static uint16_t boot;
static atomic_t dropped;

void evlog_add(uint8_t type, uint8_t src, uint8_t flags, const void *data, size_t len)
{
	struct evlog_rec rec = {.type = type, .src = src, .flags = flags};
	int64_t now = clock_now();

	if (now >= 0) {
		rec.time = (uint32_t)now;
	} else {
		rec.time = (uint32_t)(k_uptime_get() / 1000);
		rec.flags |= EV_F_UPTIME;
	}
	memcpy(rec.data, data, MIN(len, sizeof(rec.data)));

	if (k_msgq_put(&ev_queue, &rec, K_NO_WAIT) != 0) {
		atomic_inc(&dropped);
	}
}

static void append(struct evlog_rec *rec)
{
	k_mutex_lock(&lock, K_FOREVER);
	rec->boot = boot;
	int err = evlog_store_append(&store, rec);

	k_mutex_unlock(&lock);
	if (err) {
		printk("evlog: write failed %d\n", err);
	}
}

static void writer(void *a, void *b, void *c)
{
	ARG_UNUSED(a);
	ARG_UNUSED(b);
	ARG_UNUSED(c);
	struct evlog_rec rec;

	while (true) {
		k_msgq_get(&ev_queue, &rec, K_FOREVER);
		append(&rec);

		atomic_val_t lost = atomic_set(&dropped, 0);

		if (lost > 0) {
			uint8_t d[2];

			sys_put_le16((uint16_t)MIN(lost, UINT16_MAX), d);
			evlog_add(EV_LOG_DROPPED, EV_SRC_SYS, 0, d, sizeof(d));
		}
	}
}

static void log_boot(void)
{
	uint32_t cause = 0;
	uint8_t d[7];

	/* The reset reason register is sticky: clear it for the next boot.
	 * All bits clear means a power-on reset. */
	(void)hwinfo_get_reset_cause(&cause);
	(void)hwinfo_clear_reset_cause();

	sys_put_le32(cause, d);
	d[4] = APP_VERSION_MAJOR;
	d[5] = APP_VERSION_MINOR;
	d[6] = APP_PATCHLEVEL;
	evlog_add(EV_BOOT, EV_SRC_SYS, boot_is_img_confirmed() ? 0 : EV_F_X, d, sizeof(d));
}

void evlog_init(void)
{
	const struct flash_area *fa;
	int err = flash_area_open(PARTITION_ID(evlog_partition), &fa);

	if (err == 0) {
		err = evlog_store_init(&store, fa);
	}
	if (err) {
		printk("evlog: flash unavailable (%d), not logging\n", err);
	} else {
		boot = store.last_boot + 1;
		if (boot == 0) {
			boot = 1;
		}
		ready = true;
		printk("evlog: next #%u, boot %u, capacity %u\n", store.next, boot, store.slots);
		k_thread_create(&writer_thread, writer_stack, K_THREAD_STACK_SIZEOF(writer_stack),
				writer, NULL, NULL, NULL, WRITER_PRIO, 0, K_NO_WAIT);
		k_thread_name_set(&writer_thread, "evlog");
	}
	log_boot();
}

int evlog_read(uint32_t from, struct evlog_rec *out, size_t max, uint32_t *resume)
{
	if (!ready) {
		return -ENODEV;
	}
	k_mutex_lock(&lock, K_FOREVER);
	size_t n = evlog_store_read(&store, from, out, max, resume);

	k_mutex_unlock(&lock);
	return (int)n;
}

uint32_t evlog_next_seq(void)
{
	k_mutex_lock(&lock, K_FOREVER);
	uint32_t next = store.next;

	k_mutex_unlock(&lock);
	return next;
}

/* ---- helpers ------------------------------------------------------------- */

void evlog_config_motion(uint8_t src, const struct motion_cfg *c)
{
	uint8_t d[7] = {EV_CFG_MOTION};

	sys_put_le16(c->on_us, d + 1);
	sys_put_le16(c->off_us, d + 3);
	sys_put_le16(c->idle_us, d + 5);
	evlog_add(EV_CONFIG, src, 0, d, sizeof(d));
}

void evlog_config_sched(uint8_t src, unsigned int idx, const struct sched_entry *e)
{
	uint8_t d[7] = {EV_CFG_SCHED, (uint8_t)idx, e->enabled, e->days, e->hour, e->minute,
			e->action};

	evlog_add(EV_CONFIG, src, 0, d, sizeof(d));
}

void evlog_config_tz(uint8_t src)
{
	struct tz_info t;
	uint8_t d[4] = {EV_CFG_TZ};

	clock_get_tz(&t);
	sys_put_le16((uint16_t)(int16_t)(t.std_off / 60), d + 1);
	d[3] = t.has_dst;
	evlog_add(EV_CONFIG, src, 0, d, sizeof(d));
}

void evlog_security(uint8_t src, uint8_t kind, uint8_t arg)
{
	uint8_t d[2] = {kind, arg};

	evlog_add(EV_SECURITY, src, 0, d, sizeof(d));
}
