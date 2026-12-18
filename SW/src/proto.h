#ifndef PROTO_H_
#define PROTO_H_

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

/*
 * Binary control protocol, transport-free (BLE GATT today). The full spec
 * for the Android app and the Home Assistant integration is
 * SW/docs/ble-protocol.md; keep the two in step.
 *
 * Request:   ver | slot | counter u32 | opcode | payload | mac[8]
 * Response:  ver | counter u32 | opcode|0x80 | status | payload | mac[8]
 * Event:     ver | counter u32 | 0xC0 | 0 | state | mac[8]
 * mac = first 8 bytes of HMAC-SHA256(key[slot], nonce || everything before mac)
 * All integers are little-endian.
 */

#define PROTO_VERSION 1
#define PROTO_NONCE_LEN 16
#define PROTO_MAC_LEN 8
#define PROTO_REQ_HDR_LEN 7  /* ver, slot, counter, opcode */
#define PROTO_RSP_HDR_LEN 7  /* ver, counter, opcode, status */
#define PROTO_MAX_FRAME 96
#define PROTO_SLOT_LINK 0xFF /* no key: trusts the bonded, MITM-protected link */

enum proto_op {
	OP_GET_STATE = 0x01,
	OP_ACTION = 0x02,
	OP_JOG = 0x03,
	OP_SET_TIME = 0x04,
	OP_GET_MOTION = 0x05,
	OP_SET_MOTION = 0x06,
	OP_GET_SCHED = 0x07,
	OP_SET_SCHED = 0x08,
	OP_LIST_KEYS = 0x09,
	OP_ADD_KEY = 0x0A,
	OP_REMOVE_KEY = 0x0B,
	OP_FACTORY_RESET = 0x0C,
	OP_GET_LOG = 0x0D,
	OP_SET_PASSKEY = 0x0E,
	OP_RSP_FLAG = 0x80,
	OP_EVT_STATE = 0xC0,
};

enum proto_status {
	ST_OK = 0,
	ST_BAD_FRAME = 1,
	ST_BUSY = 3,
	ST_INVALID = 4,
	ST_NOT_CALIBRATED = 5,
	ST_NEED_BOND = 6,
	ST_NO_KEY = 7,
	ST_UNKNOWN_OP = 8,
	ST_STORAGE = 9,
};

struct proto_session {
	uint8_t nonce[PROTO_NONCE_LEN];
	uint32_t last_counter; /* last request counter accepted */
	uint32_t evt_counter;  /* counter of unsolicited events */
	int16_t slot;          /* key slot proven in this session, -1 none */
	bool bonded_mitm;      /* link encrypted with an LESC+MITM bond */
};

/* What the transport must do after sending the response. */
enum proto_result {
	PROTO_REPLY = 0,      /* send rsp */
	PROTO_DROP = 1,       /* authentication failed: no reply, disconnect */
	PROTO_REPLY_RESET = 2 /* send rsp, then forget bonds and disconnect */
};

/* Fresh random nonce, nothing authenticated yet. */
int proto_session_start(struct proto_session *s, bool bonded_mitm);

/* True once a request in this session has passed the MAC (or link) check. */
bool proto_session_authed(const struct proto_session *s);

enum proto_result proto_handle(struct proto_session *s, const uint8_t *req, size_t req_len,
			       uint8_t *rsp, size_t *rsp_len);

/* Unsolicited state frame for an authenticated session; -EACCES if not. */
int proto_build_state_event(struct proto_session *s, uint8_t *out, size_t *out_len);

/* Exposed for tests: the truncated HMAC used by every frame. */
int proto_mac(const uint8_t key[16], const uint8_t nonce[PROTO_NONCE_LEN], const uint8_t *msg,
	      size_t len, uint8_t mac[PROTO_MAC_LEN]);

#endif
