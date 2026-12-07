#include "config.h"

#include <errno.h>
#include <stdlib.h>
#include <string.h>

#include <zephyr/kernel.h>
#include <zephyr/settings/settings.h>
#include <zephyr/sys/printk.h>

#include "motion.h"
#include "servo.h"

#define CENTRE_US 1500

static const struct motion_cfg motion_defaults = {
	/* Uncalibrated: every position at centre, so a flip does nothing
	 * until on_us/off_us have been set on the real switch. */
	.on_us = CENTRE_US,
	.off_us = CENTRE_US,
	.idle_us = CENTRE_US,
	.kick_on_us = 0,
	.kick_off_us = 0,
	.kick_ms = 250,
	.travel_ms = 450,
	.return_ms = 450,
	.end_mode = END_IDLE_RELEASE,
};

struct key_slot {
	uint8_t used;
	uint8_t key[KEY_LEN];
};

static K_MUTEX_DEFINE(lock);

static struct motion_cfg motion = motion_defaults;
static struct sched_entry sched[SCHED_MAX];
static uint32_t passkey = PASSKEY_UNSET;
static struct key_slot keys[KEY_SLOTS];
static char tz[TZ_MAX_LEN];
static config_listener_t sched_listener;

/* ---- settings backend ---------------------------------------------------- */

static int load_blob(size_t len, settings_read_cb read_cb, void *cb_arg, void *dst,
		     size_t dst_len)
{
	if (len != dst_len) {
		/* Layout changed between firmware versions: keep defaults. */
		return -EINVAL;
	}
	ssize_t n = read_cb(cb_arg, dst, dst_len);

	return n == (ssize_t)dst_len ? 0 : -EIO;
}

static int h_set(const char *name, size_t len, settings_read_cb read_cb, void *cb_arg)
{
	const char *next;

	if (settings_name_steq(name, "motion", &next) && !next) {
		return load_blob(len, read_cb, cb_arg, &motion, sizeof(motion));
	}
	if (settings_name_steq(name, "sched", &next) && !next) {
		return load_blob(len, read_cb, cb_arg, sched, sizeof(sched));
	}
	if (settings_name_steq(name, "pk", &next) && !next) {
		return load_blob(len, read_cb, cb_arg, &passkey, sizeof(passkey));
	}
	if (settings_name_steq(name, "keys", &next) && !next) {
		return load_blob(len, read_cb, cb_arg, keys, sizeof(keys));
	}
	if (settings_name_steq(name, "tz", &next) && !next) {
		if (len >= sizeof(tz)) {
			return -EINVAL;
		}
		memset(tz, 0, sizeof(tz));
		ssize_t n = read_cb(cb_arg, tz, len);

		return n == (ssize_t)len ? 0 : -EIO;
	}
	return -ENOENT;
}

SETTINGS_STATIC_HANDLER_DEFINE(lsf, "lsf", NULL, h_set, NULL, NULL);

static int save(const char *key, const void *value, size_t len)
{
	int err = settings_save_one(key, value, len);

	if (err) {
		printk("settings save %s failed: %d\n", key, err);
	}
	return err;
}

int config_init(void)
{
	int err = settings_subsys_init();

	if (err) {
		return err;
	}
	/* Only our subtree: the "bt/" one must wait until bt_enable(). */
	return settings_load_subtree("lsf");
}

/* ---- motion -------------------------------------------------------------- */

void config_get_motion(struct motion_cfg *out)
{
	k_mutex_lock(&lock, K_FOREVER);
	*out = motion;
	k_mutex_unlock(&lock);
}

static bool in_clamp(uint32_t us)
{
	return us >= servo_min_us() && us <= servo_max_us();
}

static bool motion_valid(const struct motion_cfg *c)
{
	if (!in_clamp(c->on_us) || !in_clamp(c->off_us) || !in_clamp(c->idle_us)) {
		return false;
	}
	if (c->end_mode >= END_MODE_COUNT) {
		return false;
	}
	/* Uncalibrated (both at idle) is allowed; otherwise ON and OFF must
	 * be on opposite sides of idle so "towards OFF" is well defined. */
	bool on_at_idle = c->on_us == c->idle_us;
	bool off_at_idle = c->off_us == c->idle_us;

	if (!on_at_idle && !off_at_idle &&
	    ((c->on_us > c->idle_us) == (c->off_us > c->idle_us))) {
		return false;
	}
	/* The pre-swing must stay on the idle side of the opposite end point,
	 * so it never flips the switch the wrong way. */
	if (c->kick_on_us > (uint16_t)abs((int)c->off_us - (int)c->idle_us) ||
	    c->kick_off_us > (uint16_t)abs((int)c->on_us - (int)c->idle_us)) {
		return false;
	}
	/* Each wait is bounded so a bad value cannot block the motion queue
	 * for minutes. */
	return c->kick_ms <= 2000 && c->travel_ms <= 3000 && c->return_ms <= 3000;
}

int config_set_motion(const struct motion_cfg *cfg)
{
	if (!motion_valid(cfg)) {
		return -EINVAL;
	}
	k_mutex_lock(&lock, K_FOREVER);
	motion = *cfg;
	int err = save("lsf/motion", &motion, sizeof(motion));

	k_mutex_unlock(&lock);
	return err;
}

bool config_motion_calibrated(void)
{
	k_mutex_lock(&lock, K_FOREVER);
	bool ok = motion.on_us != motion.idle_us && motion.off_us != motion.idle_us;

	k_mutex_unlock(&lock);
	return ok;
}

/* ---- schedule ------------------------------------------------------------ */

int config_get_sched(unsigned int idx, struct sched_entry *out)
{
	if (idx >= SCHED_MAX) {
		return -EINVAL;
	}
	k_mutex_lock(&lock, K_FOREVER);
	*out = sched[idx];
	k_mutex_unlock(&lock);
	return 0;
}

int config_set_sched(unsigned int idx, const struct sched_entry *e)
{
	if (idx >= SCHED_MAX || e->enabled > 1 || e->days > 0x7f || e->hour > 23 ||
	    e->minute > 59 || (e->action != MOTION_ON && e->action != MOTION_OFF)) {
		return -EINVAL;
	}
	k_mutex_lock(&lock, K_FOREVER);
	sched[idx] = *e;
	int err = save("lsf/sched", sched, sizeof(sched));

	k_mutex_unlock(&lock);
	if (sched_listener) {
		sched_listener();
	}
	return err;
}

void config_set_sched_listener(config_listener_t cb)
{
	sched_listener = cb;
}

/* ---- passkey ------------------------------------------------------------- */

uint32_t config_get_passkey(void)
{
	k_mutex_lock(&lock, K_FOREVER);
	uint32_t pk = passkey;

	k_mutex_unlock(&lock);
	return pk;
}

int config_set_passkey(uint32_t pk)
{
	if (pk > 999999 && pk != PASSKEY_UNSET) {
		return -EINVAL;
	}
	k_mutex_lock(&lock, K_FOREVER);
	passkey = pk;
	int err = save("lsf/pk", &passkey, sizeof(passkey));

	k_mutex_unlock(&lock);
	return err;
}

/* ---- controller keys ----------------------------------------------------- */

int config_get_key(unsigned int slot, uint8_t key[KEY_LEN])
{
	int err = 0;

	if (slot >= KEY_SLOTS) {
		return -EINVAL;
	}
	k_mutex_lock(&lock, K_FOREVER);
	if (keys[slot].used) {
		memcpy(key, keys[slot].key, KEY_LEN);
	} else {
		err = -ENOENT;
	}
	k_mutex_unlock(&lock);
	return err;
}

int config_set_key(unsigned int slot, const uint8_t key[KEY_LEN])
{
	if (slot >= KEY_SLOTS) {
		return -EINVAL;
	}
	k_mutex_lock(&lock, K_FOREVER);
	keys[slot].used = 1;
	memcpy(keys[slot].key, key, KEY_LEN);
	int err = save("lsf/keys", keys, sizeof(keys));

	k_mutex_unlock(&lock);
	return err;
}

int config_clear_key(unsigned int slot)
{
	if (slot >= KEY_SLOTS) {
		return -EINVAL;
	}
	k_mutex_lock(&lock, K_FOREVER);
	memset(&keys[slot], 0, sizeof(keys[slot]));
	int err = save("lsf/keys", keys, sizeof(keys));

	k_mutex_unlock(&lock);
	return err;
}

uint8_t config_key_mask(void)
{
	uint8_t mask = 0;

	k_mutex_lock(&lock, K_FOREVER);
	for (unsigned int i = 0; i < KEY_SLOTS; i++) {
		if (keys[i].used) {
			mask |= BIT(i);
		}
	}
	k_mutex_unlock(&lock);
	return mask;
}

/* ---- time zone ----------------------------------------------------------- */

void config_get_tz(char out[TZ_MAX_LEN])
{
	k_mutex_lock(&lock, K_FOREVER);
	memcpy(out, tz, TZ_MAX_LEN);
	k_mutex_unlock(&lock);
}

int config_set_tz(const char *new_tz)
{
	size_t len = strlen(new_tz);

	if (len >= TZ_MAX_LEN) {
		return -EINVAL;
	}
	k_mutex_lock(&lock, K_FOREVER);
	if (strcmp(tz, new_tz) == 0) {
		/* Sent on every time sync: avoid wearing the flash. */
		k_mutex_unlock(&lock);
		return 0;
	}
	memset(tz, 0, sizeof(tz));
	memcpy(tz, new_tz, len);
	int err = save("lsf/tz", tz, len);

	k_mutex_unlock(&lock);
	if (sched_listener) {
		sched_listener();
	}
	return err;
}

/* ---- reset --------------------------------------------------------------- */

int config_reset_security_and_schedule(void)
{
	int err = 0;

	k_mutex_lock(&lock, K_FOREVER);
	memset(keys, 0, sizeof(keys));
	memset(sched, 0, sizeof(sched));
	memset(tz, 0, sizeof(tz));
	err |= settings_delete("lsf/keys");
	err |= settings_delete("lsf/sched");
	err |= settings_delete("lsf/tz");
	k_mutex_unlock(&lock);
	if (sched_listener) {
		sched_listener();
	}
	return err ? -EIO : 0;
}
