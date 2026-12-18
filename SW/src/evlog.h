#ifndef EVLOG_H_
#define EVLOG_H_

#include <stddef.h>
#include <stdint.h>

#include "config.h"
#include "evlog_store.h"

/*
 * Event log on the QSPI flash (1 MB ring, about 32 000 events, the oldest
 * overwritten). evlog_add() only stamps the event and queues it, so it never
 * waits for flash and can be called from any thread (not from an ISR). A
 * low-priority thread writes the queue out.
 *
 * Time: UTC seconds once the clock is synced. Before the first sync after a
 * power-up the time is seconds since boot, with EV_F_UPTIME set; the first
 * EV_TIME_SYNC of that boot carries its own uptime, so a reader can date the
 * earlier events. Record layout and payloads: docs/ble-protocol.md.
 */

enum evlog_type {
	EV_BOOT = 1,          /* u32 reset cause (hwinfo RESET_*, 0 = power-on) | maj | min | patch;
			       * EV_F_X: test boot of a new image */
	EV_TIME_SYNC = 2,     /* i32 correction s (new - old); EV_F_X: first sync since boot,
			       * then u32 uptime s at the sync instead */
	EV_SWITCH = 3,        /* action (enum motion_action) | result (EV_SW_*) | switch state */
	EV_SERVO_RELEASE = 4, /* u16 pulse us the 3 s hold watchdog cut off */
	EV_FW = 5,            /* kind (EV_FW_*) | maj | min | patch */
	EV_CONFIG = 6,        /* kind (EV_CFG_*) | payload */
	EV_SECURITY = 7,      /* kind (EV_SEC_*) | payload */
	EV_SCHED_SKIPPED = 8, /* u16 count | last entry | its action: due between boot and the
			       * first sync, so not run */
	EV_LOG_DROPPED = 9,   /* u16 events lost because the queue was full */
	EV_CRASH = 10,        /* fatal error before this boot: reason (K_ERR_*) | u32 pc |
			       * first 2 chars of the thread name */
};

#define EV_F_UPTIME BIT(0) /* time is seconds since boot, the clock wasn't synced */
#define EV_F_X BIT(1)      /* type-specific, see enum evlog_type */

/* Who caused the event. */
#define EV_SRC_SYS 0x00 /* the firmware itself */
#define EV_SRC_SERIAL 0x01
#define EV_SRC_BLE(slot) (0x10 | (slot)) /* controller key slot 0..3 */
#define EV_SRC_BLE_LINK 0x1F             /* bonded link, no key */
#define EV_SRC_SCHED(i) (0x20 | (i))     /* schedule entry 0..15 */
#define EV_SRC_IS_SCHED(s) (((s) & 0xF0) == 0x20)

enum ev_switch_result { EV_SW_DONE = 0, EV_SW_BUSY = 1, EV_SW_NOT_CALIBRATED = 2,
			EV_SW_INVALID = 3 };

enum ev_fw_kind {
	EV_FW_REFUSED = 1,    /* upload refused, not newer (its version) */
	EV_FW_PENDING = 2,    /* upload complete, boots in test mode next (its version) */
	EV_FW_TEST_BOOT = 3,  /* running a new image in test mode */
	EV_FW_CONFIRMED = 4,  /* the new image confirmed itself */
	EV_FW_UNHEALTHY = 5,  /* test boot failed, rebooting to the old image */
	EV_FW_ROLLED_BACK = 6, /* booted after a rollback (the failed image's version) */
	EV_FW_CONFIRM_FAILED = 7,
};

enum ev_cfg_kind {
	EV_CFG_MOTION = 1, /* u16 on | u16 off | u16 idle */
	EV_CFG_SCHED = 2,  /* index | enabled | days | hour | minute | action */
	EV_CFG_TZ = 3,     /* i16 standard offset minutes east | has DST */
};

enum ev_sec_kind {
	EV_SEC_BONDED = 1,        /* peer address, 6 bytes, little-endian */
	EV_SEC_REJECTED = 2,      /* u16 rejected connections/pairings since the last entry;
				   * logged at most once an hour */
	EV_SEC_KEY_ADDED = 3,     /* slot */
	EV_SEC_KEY_REMOVED = 4,   /* slot */
	EV_SEC_RESET = 5,         /* bonds, keys, schedule and TZ cleared */
	EV_SEC_PASSKEY_SET = 6,
	EV_SEC_PASSKEY_CLEARED = 7,
};

/* Opens the log and queues the EV_BOOT event. Call first in main(). */
void evlog_init(void);

void evlog_add(uint8_t type, uint8_t src, uint8_t flags, const void *data, size_t len);

/* Up to max records with seq >= from. Count, or -ENODEV if the flash is
 * unavailable. *resume: where the next read starts. */
int evlog_read(uint32_t from, struct evlog_rec *out, size_t max, uint32_t *resume);

/* Seq the next event will get. */
uint32_t evlog_next_seq(void);

/* Shared by the serial and BLE handlers. */
void evlog_config_motion(uint8_t src, const struct motion_cfg *c);
void evlog_config_sched(uint8_t src, unsigned int idx, const struct sched_entry *e);
void evlog_config_tz(uint8_t src);
void evlog_security(uint8_t src, uint8_t kind, uint8_t arg);

#endif
