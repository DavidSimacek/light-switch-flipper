#ifndef CONFIG_STORE_H_
#define CONFIG_STORE_H_

#include <stdbool.h>
#include <stdint.h>

/*
 * Persistent configuration, kept in the settings subsystem (NVS on the
 * storage partition) under the "lsf/" subtree. All getters return copies and
 * all setters validate, store and then persist, so callers on any thread
 * never see a half-written value.
 */

/* What the servo does once the toggle has been pushed to its end point. */
enum end_mode {
	END_IDLE_RELEASE = 0, /* back to idle, then stop pulses (default) */
	END_IDLE_HOLD = 1,    /* back to idle and keep driving it */
	END_STAY_RELEASE = 2, /* stay at the end point, stop pulses */
	END_STAY_HOLD = 3,    /* stay at the end point and keep pushing */
	END_MODE_COUNT
};

struct motion_cfg {
	uint16_t on_us;         /* pulse that pushes the toggle to ON */
	uint16_t off_us;        /* pulse that pushes the toggle to OFF */
	uint16_t idle_us;       /* rest position, toggle free for hand use */
	uint16_t kick_on_us;    /* before ON: swing this far from idle towards
				 * the OFF side first (0 = no pre-swing) */
	uint16_t kick_off_us;   /* before OFF: same, towards the ON side */
	uint16_t kick_ms;       /* time spent at the pre-swing position */
	uint16_t travel_ms;     /* time allowed to reach an end point */
	uint16_t return_ms;     /* time allowed to get back to idle */
	uint8_t end_mode;       /* enum end_mode */
};

/* One autonomous action, in local wall-clock time. */
struct sched_entry {
	uint8_t enabled; /* 0 or 1 */
	uint8_t days;    /* bit 0 = Monday ... bit 6 = Sunday */
	uint8_t hour;    /* 0..23 */
	uint8_t minute;  /* 0..59 */
	uint8_t action;  /* enum motion_action: MOTION_ON or MOTION_OFF */
};

#define SCHED_MAX 16
#define KEY_SLOTS 4
#define KEY_LEN 16
#define TZ_MAX_LEN 48
#define PASSKEY_UNSET UINT32_MAX

int config_init(void);

void config_get_motion(struct motion_cfg *out);
/* -EINVAL if on/off are not on opposite sides of idle or a value is out of
 * the servo clamp. */
int config_set_motion(const struct motion_cfg *cfg);
/* True once on_us and off_us have been calibrated (differ from idle). */
bool config_motion_calibrated(void);

int config_get_sched(unsigned int idx, struct sched_entry *out);
int config_set_sched(unsigned int idx, const struct sched_entry *entry);

/* PASSKEY_UNSET when none has been provisioned. */
uint32_t config_get_passkey(void);
/* 0..999999, or PASSKEY_UNSET to clear. */
int config_set_passkey(uint32_t passkey);

/* Fills key with slot's key; -ENOENT if the slot is empty. */
int config_get_key(unsigned int slot, uint8_t key[KEY_LEN]);
int config_set_key(unsigned int slot, const uint8_t key[KEY_LEN]);
int config_clear_key(unsigned int slot);
/* Bitmask of used slots. */
uint8_t config_key_mask(void);

/* POSIX TZ string, "" means UTC. */
void config_get_tz(char out[TZ_MAX_LEN]);
int config_set_tz(const char *tz);

/* Clears controller keys, schedule and TZ. Keeps the motion calibration and
 * the passkey: the passkey can only be provisioned over USB, which the
 * closed enclosure blocks, so clearing it would make pairing impossible. */
int config_reset_security_and_schedule(void);

/* Change listener, called after any schedule or TZ change. */
typedef void (*config_listener_t)(void);
void config_set_sched_listener(config_listener_t cb);

#endif
