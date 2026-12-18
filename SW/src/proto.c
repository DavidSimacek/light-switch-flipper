#include "proto.h"

#include <errno.h>
#include <string.h>

#include <app_version.h>
#include <psa/crypto.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/util.h>

#include "ble.h"
#include "clock.h"
#include "config.h"
#include "evlog.h"
#include "motion.h"
#include "servo.h"
#include "tz.h"

/* From SW/VERSION, the same version MCUboot and the update tools see. */
#define FW_VERSION ((APP_VERSION_MAJOR << 8) | APP_VERSION_MINOR)

#define STATE_LEN 18
#define MOTION_LEN 17
#define SCHED_LEN 5
#define LOG_PER_FRAME 3 /* u32 resume | u8 count | 3 x 20 bytes */

BUILD_ASSERT(PROTO_RSP_HDR_LEN + 5 + LOG_PER_FRAME * EVLOG_REC_LEN + PROTO_MAC_LEN <=
	     PROTO_MAX_FRAME);

/* ---- crypto ---------------------------------------------------------------*/

int proto_mac(const uint8_t key[16], const uint8_t nonce[PROTO_NONCE_LEN], const uint8_t *msg,
	      size_t len, uint8_t mac[PROTO_MAC_LEN])
{
	psa_key_attributes_t attr = PSA_KEY_ATTRIBUTES_INIT;
	psa_mac_operation_t op = PSA_MAC_OPERATION_INIT;
	psa_key_id_t id;
	uint8_t full[PSA_HASH_LENGTH(PSA_ALG_SHA_256)];
	size_t full_len;
	psa_status_t st;

	psa_set_key_type(&attr, PSA_KEY_TYPE_HMAC);
	psa_set_key_bits(&attr, 128);
	psa_set_key_usage_flags(&attr, PSA_KEY_USAGE_SIGN_MESSAGE);
	psa_set_key_algorithm(&attr, PSA_ALG_HMAC(PSA_ALG_SHA_256));

	st = psa_import_key(&attr, key, 16, &id);
	if (st != PSA_SUCCESS) {
		return -EIO;
	}
	st = psa_mac_sign_setup(&op, id, PSA_ALG_HMAC(PSA_ALG_SHA_256));
	if (st == PSA_SUCCESS) {
		st = psa_mac_update(&op, nonce, PROTO_NONCE_LEN);
	}
	if (st == PSA_SUCCESS) {
		st = psa_mac_update(&op, msg, len);
	}
	if (st == PSA_SUCCESS) {
		st = psa_mac_sign_finish(&op, full, sizeof(full), &full_len);
	} else {
		psa_mac_abort(&op);
	}
	psa_destroy_key(id);
	if (st != PSA_SUCCESS) {
		return -EIO;
	}
	memcpy(mac, full, PROTO_MAC_LEN);
	return 0;
}

static bool mac_equal(const uint8_t *a, const uint8_t *b)
{
	uint8_t diff = 0;

	for (int i = 0; i < PROTO_MAC_LEN; i++) {
		diff |= a[i] ^ b[i];
	}
	return diff == 0;
}

int proto_session_start(struct proto_session *s, bool bonded_mitm)
{
	memset(s, 0, sizeof(*s));
	s->slot = -1;
	s->bonded_mitm = bonded_mitm;

	psa_status_t st = psa_crypto_init();

	if (st == PSA_SUCCESS) {
		st = psa_generate_random(s->nonce, sizeof(s->nonce));
	}
	return st == PSA_SUCCESS ? 0 : -EIO;
}

bool proto_session_authed(const struct proto_session *s)
{
	return s->slot >= 0 || s->bonded_mitm;
}

/* Signs a frame in place: appends the MAC for the session's key, or zeros
 * when the session runs on the bonded link alone. */
static int seal(const struct proto_session *s, uint8_t *frame, size_t len, size_t *out_len)
{
	uint8_t key[KEY_LEN];

	if (s->slot >= 0 && config_get_key(s->slot, key) == 0) {
		int err = proto_mac(key, s->nonce, frame, len, frame + len);

		memset(key, 0, sizeof(key));
		if (err) {
			return err;
		}
	} else {
		memset(frame + len, 0, PROTO_MAC_LEN);
	}
	*out_len = len + PROTO_MAC_LEN;
	return 0;
}

/* ---- payload encoders ---------------------------------------------------- */

static size_t put_state(uint8_t *p)
{
	struct motion_cfg c;
	uint8_t flags = 0;

	config_get_motion(&c);
	if (clock_valid()) {
		flags |= BIT(0);
	}
	if (config_motion_calibrated()) {
		flags |= BIT(1);
	}
	if (config_get_passkey() != PASSKEY_UNSET) {
		flags |= BIT(2);
	}
	if (ble_pairing_open()) {
		flags |= BIT(3);
	}

	p[0] = PROTO_VERSION;
	p[1] = (uint8_t)motion_switch_state();
	p[2] = motion_busy();
	p[3] = flags;
	sys_put_le64((uint64_t)clock_now(), p + 4);
	sys_put_le16((uint16_t)servo_get_us(), p + 12);
	p[14] = config_key_mask();
	p[15] = (uint8_t)ble_bond_count();
	sys_put_le16(FW_VERSION, p + 16);
	return STATE_LEN;
}

static size_t put_motion(uint8_t *p, const struct motion_cfg *c)
{
	sys_put_le16(c->on_us, p + 0);
	sys_put_le16(c->off_us, p + 2);
	sys_put_le16(c->idle_us, p + 4);
	sys_put_le16(c->kick_on_us, p + 6);
	sys_put_le16(c->kick_off_us, p + 8);
	sys_put_le16(c->kick_ms, p + 10);
	sys_put_le16(c->travel_ms, p + 12);
	sys_put_le16(c->return_ms, p + 14);
	p[16] = c->end_mode;
	return MOTION_LEN;
}

static void get_motion(const uint8_t *p, struct motion_cfg *c)
{
	c->on_us = sys_get_le16(p + 0);
	c->off_us = sys_get_le16(p + 2);
	c->idle_us = sys_get_le16(p + 4);
	c->kick_on_us = sys_get_le16(p + 6);
	c->kick_off_us = sys_get_le16(p + 8);
	c->kick_ms = sys_get_le16(p + 10);
	c->travel_ms = sys_get_le16(p + 12);
	c->return_ms = sys_get_le16(p + 14);
	c->end_mode = p[16];
}

static uint8_t status_from_err(int err)
{
	switch (err) {
	case 0:
		return ST_OK;
	case -EBUSY:
		return ST_BUSY;
	case -EACCES:
		return ST_NOT_CALIBRATED;
	case -ENOENT:
		return ST_NO_KEY;
	case -EINVAL:
		return ST_INVALID;
	default:
		return ST_STORAGE;
	}
}

/* ---- dispatch ------------------------------------------------------------ */

/* Executes one authenticated request. Writes the response payload to out
 * and returns its status. */
static uint8_t execute(struct proto_session *s, uint8_t op, const uint8_t *p, size_t n,
		       uint8_t *out, size_t *out_n, bool *reset)
{
	struct motion_cfg c;
	struct sched_entry e;
	int err;
	uint8_t src = s->slot >= 0 ? EV_SRC_BLE(s->slot) : EV_SRC_BLE_LINK;

	*out_n = 0;

	switch (op) {
	case OP_GET_STATE:
		*out_n = put_state(out);
		return ST_OK;

	case OP_ACTION:
		if (n != 1) {
			return ST_BAD_FRAME;
		}
		return status_from_err(motion_request((enum motion_action)p[0], src));

	case OP_JOG:
		if (n != 2) {
			return ST_BAD_FRAME;
		}
		return status_from_err(motion_jog(sys_get_le16(p)));

	case OP_SET_TIME: {
		/* i64 utc | u8 flags (bit0: TZ follows) | TZ chars */
		if (n < 9) {
			return ST_BAD_FRAME;
		}
		int64_t utc = (int64_t)sys_get_le64(p);

		if (utc < 1600000000LL) {
			return ST_INVALID;
		}
		if (p[8] & BIT(0)) {
			char tz[TZ_MAX_LEN];
			char old[TZ_MAX_LEN];
			struct tz_info t;
			size_t tz_len = n - 9;

			if (tz_len >= TZ_MAX_LEN) {
				return ST_INVALID;
			}
			memcpy(tz, p + 9, tz_len);
			tz[tz_len] = '\0';
			if (tz_parse(tz, &t) != 0) {
				return ST_INVALID;
			}
			config_get_tz(old);
			err = config_set_tz(tz);
			if (err) {
				return status_from_err(err);
			}
			if (strcmp(old, tz) != 0) {
				evlog_config_tz(src);
			}
		}
		clock_set(utc, src);
		return ST_OK;
	}

	case OP_GET_MOTION:
		config_get_motion(&c);
		*out_n = put_motion(out, &c);
		return ST_OK;

	case OP_SET_MOTION:
		if (n != MOTION_LEN) {
			return ST_BAD_FRAME;
		}
		get_motion(p, &c);
		err = config_set_motion(&c);
		if (err == 0) {
			evlog_config_motion(src, &c);
		}
		return status_from_err(err);

	case OP_GET_SCHED:
		if (n != 1 || p[0] >= SCHED_MAX) {
			return ST_INVALID;
		}
		(void)config_get_sched(p[0], &e);
		out[0] = p[0];
		out[1] = e.enabled;
		out[2] = e.days;
		out[3] = e.hour;
		out[4] = e.minute;
		out[5] = e.action;
		*out_n = 1 + SCHED_LEN;
		return ST_OK;

	case OP_SET_SCHED:
		if (n != 1 + SCHED_LEN) {
			return ST_BAD_FRAME;
		}
		e.enabled = p[1];
		e.days = p[2];
		e.hour = p[3];
		e.minute = p[4];
		e.action = p[5];
		err = config_set_sched(p[0], &e);
		if (err == 0) {
			evlog_config_sched(src, p[0], &e);
		}
		return status_from_err(err);

	case OP_LIST_KEYS:
		out[0] = config_key_mask();
		out[1] = s->slot >= 0 ? (uint8_t)s->slot : PROTO_SLOT_LINK;
		*out_n = 2;
		return ST_OK;

	case OP_ADD_KEY: {
		/* The device makes the key, so its quality never depends on the
		 * controller. Only over the bonded MITM link: the key travels in
		 * the response, which the link encrypts. */
		uint8_t key[KEY_LEN];

		if (!s->bonded_mitm) {
			return ST_NEED_BOND;
		}
		if (n != 1 || p[0] >= KEY_SLOTS) {
			return ST_INVALID;
		}
		if (psa_generate_random(key, sizeof(key)) != PSA_SUCCESS) {
			return ST_STORAGE;
		}
		err = config_set_key(p[0], key);
		if (err == 0) {
			memcpy(out, key, KEY_LEN);
			*out_n = KEY_LEN;
			evlog_security(src, EV_SEC_KEY_ADDED, p[0]);
		}
		memset(key, 0, sizeof(key));
		return status_from_err(err);
	}

	case OP_REMOVE_KEY:
		if (!s->bonded_mitm) {
			return ST_NEED_BOND;
		}
		if (n != 1 || p[0] >= KEY_SLOTS) {
			return ST_INVALID;
		}
		err = config_clear_key(p[0]);
		if (err == 0) {
			evlog_security(src, EV_SEC_KEY_REMOVED, p[0]);
		}
		return status_from_err(err);

	case OP_SET_PASSKEY:
		/* Only for a peer that paired with the current passkey, on the
		 * link itself: a controller key isn't enough, and neither is the
		 * Just Works bond of an open-pairing build. No way to clear it
		 * here, that would lock out every new phone. */
		if (IS_ENABLED(CONFIG_LSF_BLE_OPEN_PAIRING) || !s->bonded_mitm || s->slot >= 0) {
			return ST_NEED_BOND;
		}
		if (n != 4) {
			return ST_BAD_FRAME;
		}
		if (sys_get_le32(p) > 999999) {
			return ST_INVALID;
		}
		err = config_set_passkey(sys_get_le32(p));
		if (err == 0) {
			evlog_security(src, EV_SEC_PASSKEY_SET, 0);
		}
		return status_from_err(err);

	case OP_FACTORY_RESET:
		evlog_security(src, EV_SEC_RESET, 0);
		*reset = true;
		return ST_OK;

	case OP_GET_LOG: {
		/* u32 from seq -> u32 resume | u8 count | count records */
		struct evlog_rec recs[LOG_PER_FRAME];
		uint32_t resume;

		if (n != 4) {
			return ST_BAD_FRAME;
		}
		int cnt = evlog_read(sys_get_le32(p), recs, LOG_PER_FRAME, &resume);

		if (cnt < 0) {
			return ST_STORAGE;
		}
		sys_put_le32(resume, out);
		out[4] = (uint8_t)cnt;
		for (int i = 0; i < cnt; i++) {
			evlog_rec_encode(&recs[i], out + 5 + i * EVLOG_REC_LEN);
		}
		*out_n = 5 + cnt * EVLOG_REC_LEN;
		return ST_OK;
	}

	default:
		return ST_UNKNOWN_OP;
	}
}

/* Opcodes allowed with PROTO_SLOT_LINK (no key) on a bonded MITM link. */
static bool link_op_allowed(uint8_t op)
{
	return op == OP_GET_STATE || op == OP_LIST_KEYS || op == OP_ADD_KEY ||
	       op == OP_REMOVE_KEY || op == OP_GET_LOG || op == OP_SET_PASSKEY;
}

enum proto_result proto_handle(struct proto_session *s, const uint8_t *req, size_t req_len,
			       uint8_t *rsp, size_t *rsp_len)
{
	if (req_len < PROTO_REQ_HDR_LEN + PROTO_MAC_LEN || req_len > PROTO_MAX_FRAME ||
	    req[0] != PROTO_VERSION) {
		return PROTO_DROP;
	}

	uint8_t slot = req[1];
	uint32_t counter = sys_get_le32(req + 2);
	uint8_t op = req[6];
	size_t body_len = req_len - PROTO_MAC_LEN;
	const uint8_t *payload = req + PROTO_REQ_HDR_LEN;
	size_t payload_len = body_len - PROTO_REQ_HDR_LEN;

	/* Authenticate before looking at anything else. */
	if (slot == PROTO_SLOT_LINK) {
		if (!s->bonded_mitm || !link_op_allowed(op)) {
			return PROTO_DROP;
		}
	} else {
		uint8_t key[KEY_LEN];
		uint8_t mac[PROTO_MAC_LEN];

		if (slot >= KEY_SLOTS || config_get_key(slot, key) != 0) {
			return PROTO_DROP;
		}
		int err = proto_mac(key, s->nonce, req, body_len, mac);

		memset(key, 0, sizeof(key));
		if (err || !mac_equal(mac, req + body_len)) {
			return PROTO_DROP;
		}
		/* One key per session: switching keys mid-session is refused. */
		if (s->slot >= 0 && s->slot != slot) {
			return PROTO_DROP;
		}
	}

	/* Replay protection: the nonce is fresh per connection and the
	 * counter must grow within it. */
	if (counter <= s->last_counter) {
		return PROTO_DROP;
	}
	s->last_counter = counter;
	if (slot != PROTO_SLOT_LINK) {
		s->slot = slot;
	}

	bool reset = false;
	size_t out_n;

	rsp[0] = PROTO_VERSION;
	sys_put_le32(counter, rsp + 1);
	rsp[5] = op | OP_RSP_FLAG;
	rsp[6] = execute(s, op, payload, payload_len, rsp + PROTO_RSP_HDR_LEN, &out_n, &reset);

	if (seal(s, rsp, PROTO_RSP_HDR_LEN + out_n, rsp_len) != 0) {
		return PROTO_DROP;
	}
	return reset ? PROTO_REPLY_RESET : PROTO_REPLY;
}

int proto_build_state_event(struct proto_session *s, uint8_t *out, size_t *out_len)
{
	if (!proto_session_authed(s)) {
		return -EACCES;
	}
	out[0] = PROTO_VERSION;
	sys_put_le32(++s->evt_counter, out + 1);
	out[5] = OP_EVT_STATE;
	out[6] = ST_OK;

	size_t n = put_state(out + PROTO_RSP_HDR_LEN);

	return seal(s, out, PROTO_RSP_HDR_LEN + n, out_len);
}
