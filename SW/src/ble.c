#include "ble.h"

#include <errno.h>
#include <stdio.h>
#include <string.h>

#include <zephyr/bluetooth/bluetooth.h>
#include <zephyr/bluetooth/conn.h>
#include <zephyr/bluetooth/gatt.h>
#include <zephyr/bluetooth/uuid.h>
#include <zephyr/kernel.h>
#include <zephyr/settings/settings.h>
#include <zephyr/sys/printk.h>

#include "config.h"
#include "evlog.h"
#include "motion.h"
#include "proto.h"

#if !defined(CONFIG_LSF_BLE_OPEN_PAIRING)
#include "keys.h" /* Zephyr host-internal: no public API tells how a bond was made */
#endif

#define PAIRING_WINDOW_MS (3 * 60 * 1000)
#define AUTH_TIMEOUT K_SECONDS(10)
#define PAIRING_TIMEOUT K_SECONDS(60) /* time to type the passkey on the phone */
#define BACKOFF_MAX_S 64
#define REJECT_LOG_INTERVAL_MS (60 * 60 * 1000)

/* Security a link needs for the bonded-link ops (slot 0xFF). Secure build:
 * LESC with passkey (L4). Open pairing (development): any encrypted bond. */
#if defined(CONFIG_LSF_BLE_OPEN_PAIRING)
#define LINK_SEC BT_SECURITY_L2
BUILD_ASSERT(!IS_ENABLED(CONFIG_BT_SMP_SC_ONLY),
	     "LSF_BLE_OPEN_PAIRING needs BT_SMP_SC_ONLY off (it forces passkey pairing)");
#else
#define LINK_SEC BT_SECURITY_L4
BUILD_ASSERT(IS_ENABLED(CONFIG_BT_SMP_SC_ONLY), "secure build needs BT_SMP_SC_ONLY");
BUILD_ASSERT(IS_ENABLED(CONFIG_MCUMGR_TRANSPORT_BT_PERM_RW_AUTHEN),
	     "secure build needs MCUMGR_TRANSPORT_BT_PERM_RW_AUTHEN");
#endif

/* 9e1f000x-6c73-4a66-8a2b-5d3c4f7e1a00 ("lsf") */
#define LSF_UUID(x) BT_UUID_128_ENCODE(0x9e1f0000 + (x), 0x6c73, 0x4a66, 0x8a2b, 0x5d3c4f7e1a00)

static const struct bt_uuid_128 svc_uuid = BT_UUID_INIT_128(LSF_UUID(1));
static const struct bt_uuid_128 session_uuid = BT_UUID_INIT_128(LSF_UUID(2));
static const struct bt_uuid_128 control_uuid = BT_UUID_INIT_128(LSF_UUID(3));
static const struct bt_uuid_128 response_uuid = BT_UUID_INIT_128(LSF_UUID(4));

struct conn_ctx {
	struct bt_conn *conn;
	struct proto_session session;
	struct k_work_delayable timeout;
	struct k_work rx_work;
	uint8_t req[PROTO_MAX_FRAME];
	size_t req_len;
	bool req_pending;
};

static struct conn_ctx ctxs[CONFIG_BT_MAX_CONN];
static K_MUTEX_DEFINE(ctx_lock);

static int64_t boot_ms_pairing_end;
static unsigned int fail_count;
static unsigned int rejects_unlogged;
static int64_t reject_logged_ms;
static bool reject_logged_once;
static struct k_work_delayable adv_work;
static struct k_work notify_work;

/* ---- helpers ------------------------------------------------------------- */

static struct conn_ctx *ctx_find(struct bt_conn *conn)
{
	for (size_t i = 0; i < ARRAY_SIZE(ctxs); i++) {
		if (ctxs[i].conn == conn) {
			return &ctxs[i];
		}
	}
	return NULL;
}

bool ble_pairing_open(void)
{
	if (IS_ENABLED(CONFIG_LSF_BLE_OPEN_PAIRING)) {
		return true;
	}
	return k_uptime_get() < boot_ms_pairing_end && config_get_passkey() != PASSKEY_UNSET;
}

static void count_bond(const struct bt_bond_info *info, void *user_data)
{
	ARG_UNUSED(info);
	(*(int *)user_data)++;
}

int ble_bond_count(void)
{
	int n = 0;

	bt_foreach_bond(BT_ID_DEFAULT, count_bond, &n);
	return n;
}

/* ---- advertising --------------------------------------------------------- */

static const struct bt_data ad[] = {
	BT_DATA_BYTES(BT_DATA_FLAGS, (BT_LE_AD_GENERAL | BT_LE_AD_NO_BREDR)),
	BT_DATA_BYTES(BT_DATA_UUID128_ALL, LSF_UUID(1)),
};

static void adv_start(struct k_work *work)
{
	ARG_UNUSED(work);
	const char *name = bt_get_name();
	struct bt_data sd[] = {
		BT_DATA(BT_DATA_NAME_COMPLETE, name, strlen(name)),
	};
	int err = bt_le_adv_start(BT_LE_ADV_PARAM(BT_LE_ADV_OPT_CONN, BT_GAP_ADV_FAST_INT_MIN_2,
						  BT_GAP_ADV_FAST_INT_MAX_2, NULL),
				  ad, ARRAY_SIZE(ad), sd, ARRAY_SIZE(sd));

	/* -EALREADY: still advertising; -ENOMEM: every connection slot used,
	 * the next recycled connection restarts it. */
	if (err && err != -EALREADY && err != -ENOMEM) {
		printk("ble: adv start failed %d\n", err);
	}
}

static void adv_schedule(void)
{
	k_timeout_t delay = K_NO_WAIT;

	if (fail_count > 0) {
		unsigned int s = MIN(BIT(MIN(fail_count, 6U)), BACKOFF_MAX_S);

		delay = K_SECONDS(s);
	}
	k_work_reschedule(&adv_work, delay);
}

/* ---- connection lifecycle ------------------------------------------------ */

static void auth_timeout(struct k_work *work)
{
	struct k_work_delayable *dw = k_work_delayable_from_work(work);
	struct conn_ctx *ctx = CONTAINER_OF(dw, struct conn_ctx, timeout);

	k_mutex_lock(&ctx_lock, K_FOREVER);
	if (ctx->conn && !proto_session_authed(&ctx->session)) {
		bt_conn_disconnect(ctx->conn, BT_HCI_ERR_REMOTE_USER_TERM_CONN);
	}
	k_mutex_unlock(&ctx_lock);
}

/* Rejected frames and pairings: at most one log entry an hour, with the
 * count since the last entry, so an attacker can't flood the log. */
static void log_reject(void)
{
	int64_t now = k_uptime_get();

	rejects_unlogged++;
	if (reject_logged_once && now - reject_logged_ms < REJECT_LOG_INTERVAL_MS) {
		return;
	}
	uint8_t d[3] = {EV_SEC_REJECTED, (uint8_t)MIN(rejects_unlogged, UINT16_MAX),
			(uint8_t)(MIN(rejects_unlogged, UINT16_MAX) >> 8)};

	evlog_add(EV_SECURITY, EV_SRC_SYS, 0, d, sizeof(d));
	rejects_unlogged = 0;
	reject_logged_ms = now;
	reject_logged_once = true;
}

static void drop(struct conn_ctx *ctx)
{
	log_reject();
	fail_count++;
	printk("ble: rejected frame, dropping connection (fail %u)\n", fail_count);
	bt_conn_disconnect(ctx->conn, BT_HCI_ERR_AUTH_FAIL);
}

static void send_frame(struct conn_ctx *ctx, const uint8_t *buf, size_t len);

static void rx_process(struct k_work *work)
{
	struct conn_ctx *ctx = CONTAINER_OF(work, struct conn_ctx, rx_work);
	uint8_t rsp[PROTO_MAX_FRAME];
	size_t rsp_len = 0;
	bool reset = false;

	k_mutex_lock(&ctx_lock, K_FOREVER);
	if (!ctx->conn || !ctx->req_pending) {
		k_mutex_unlock(&ctx_lock);
		return;
	}

	enum proto_result r =
		proto_handle(&ctx->session, ctx->req, ctx->req_len, rsp, &rsp_len);

	ctx->req_pending = false;
	switch (r) {
	case PROTO_DROP:
		drop(ctx);
		break;
	case PROTO_REPLY_RESET:
		send_frame(ctx, rsp, rsp_len);
		reset = true;
		break;
	case PROTO_REPLY:
		fail_count = 0;
		k_work_cancel_delayable(&ctx->timeout);
		send_frame(ctx, rsp, rsp_len);
		break;
	}
	k_mutex_unlock(&ctx_lock);

	if (reset) {
		/* Give the response a moment to leave before cutting links. */
		k_msleep(200);
		(void)ble_reset_security();
	}
}

static void connected(struct bt_conn *conn, uint8_t err)
{
	if (err) {
		return;
	}

	k_mutex_lock(&ctx_lock, K_FOREVER);
	struct conn_ctx *ctx = ctx_find(NULL);

	if (ctx == NULL) {
		k_mutex_unlock(&ctx_lock);
		bt_conn_disconnect(conn, BT_HCI_ERR_CONN_LIMIT_EXCEEDED);
		return;
	}
	ctx->conn = bt_conn_ref(conn);
	ctx->req_pending = false;
	(void)proto_session_start(&ctx->session, false);
	k_work_reschedule(&ctx->timeout, AUTH_TIMEOUT);
	k_mutex_unlock(&ctx_lock);

	/* Our characteristics are open at GATT level (the protocol does the
	 * auth), so a bonded phone would never encrypt on its own: ask it to.
	 * Never for unknown peers, as that would start a pairing. */
	const bt_addr_le_t *dst = bt_conn_get_dst(conn);

	if (bt_le_bond_exists(BT_ID_DEFAULT, dst)) {
		(void)bt_conn_set_security(conn, LINK_SEC);
	}

	/* Keep advertising so a second controller can connect. */
	adv_schedule();
}

static void disconnected(struct bt_conn *conn, uint8_t reason)
{
	ARG_UNUSED(reason);

	k_mutex_lock(&ctx_lock, K_FOREVER);
	struct conn_ctx *ctx = ctx_find(conn);

	if (ctx) {
		k_work_cancel_delayable(&ctx->timeout);
		bt_conn_unref(ctx->conn);
		ctx->conn = NULL;
		ctx->req_pending = false;
		memset(&ctx->session, 0, sizeof(ctx->session));
	}
	k_mutex_unlock(&ctx_lock);
}

static void recycled(void)
{
	adv_schedule();
}

static void security_changed(struct bt_conn *conn, bt_security_t level, enum bt_security_err err)
{
	k_mutex_lock(&ctx_lock, K_FOREVER);
	struct conn_ctx *ctx = ctx_find(conn);

	if (ctx && !err && level >= LINK_SEC) {
		ctx->session.bonded_mitm = true;
		k_work_cancel_delayable(&ctx->timeout);
	}
	k_mutex_unlock(&ctx_lock);
}

BT_CONN_CB_DEFINE(conn_cbs) = {
	.connected = connected,
	.disconnected = disconnected,
	.recycled = recycled,
	.security_changed = security_changed,
};

/* ---- pairing policy ------------------------------------------------------ */

static enum bt_security_err pairing_accept(struct bt_conn *conn,
					   const struct bt_conn_pairing_feat *const feat)
{
	ARG_UNUSED(feat);

	if (!ble_pairing_open()) {
		printk("ble: pairing refused (window closed or no passkey)\n");
		return BT_SECURITY_ERR_PAIR_NOT_ALLOWED;
	}

	/* Typing the passkey takes longer than the normal auth timeout. */
	k_mutex_lock(&ctx_lock, K_FOREVER);
	struct conn_ctx *ctx = ctx_find(conn);

	if (ctx) {
		k_work_reschedule(&ctx->timeout, PAIRING_TIMEOUT);
	}
	k_mutex_unlock(&ctx_lock);
	return BT_SECURITY_ERR_SUCCESS;
}

static __maybe_unused uint32_t app_passkey(struct bt_conn *conn)
{
	ARG_UNUSED(conn);
	/* pairing_accept already refused when no passkey is set. */
	return config_get_passkey();
}

static __maybe_unused void passkey_display(struct bt_conn *conn, unsigned int passkey)
{
	ARG_UNUSED(conn);
	ARG_UNUSED(passkey);
	/* No display: the passkey is on the sticker. Registering this
	 * callback is what makes the IO capability DisplayOnly, so the phone
	 * asks the user to type it. */
}

static void auth_cancel(struct bt_conn *conn)
{
	ARG_UNUSED(conn);
}

static void pairing_failed(struct bt_conn *conn, enum bt_security_err reason)
{
	ARG_UNUSED(conn);
	log_reject();
	fail_count++;
	printk("ble: pairing failed %d\n", reason);
	bt_conn_disconnect(conn, BT_HCI_ERR_AUTH_FAIL);
}

static void pairing_complete(struct bt_conn *conn, bool bonded)
{
	printk("ble: paired (bonded %d)\n", bonded);
	if (bt_conn_get_security(conn) < LINK_SEC) {
		/* SC-only should make this impossible; never keep a weak bond. */
		bt_unpair(BT_ID_DEFAULT, bt_conn_get_dst(conn));
		bt_conn_disconnect(conn, BT_HCI_ERR_AUTH_FAIL);
		return;
	}
	if (bonded) {
		uint8_t d[7] = {EV_SEC_BONDED};

		memcpy(d + 1, bt_conn_get_dst(conn)->a.val, 6);
		evlog_add(EV_SECURITY, EV_SRC_SYS, 0, d, sizeof(d));
	}
}

static struct bt_conn_auth_cb auth_cb = {
	.pairing_accept = pairing_accept,
#if !defined(CONFIG_LSF_BLE_OPEN_PAIRING)
	/* Open pairing leaves these out: no IO capability means Just Works. */
	.app_passkey = app_passkey,
	.passkey_display = passkey_display,
#endif
	.cancel = auth_cancel,
};

static struct bt_conn_auth_info_cb auth_info_cb = {
	.pairing_failed = pairing_failed,
	.pairing_complete = pairing_complete,
};

/* ---- GATT service -------------------------------------------------------- */

static ssize_t read_session(struct bt_conn *conn, const struct bt_gatt_attr *attr, void *buf,
			    uint16_t len, uint16_t offset)
{
	uint8_t nonce[PROTO_NONCE_LEN];

	k_mutex_lock(&ctx_lock, K_FOREVER);
	struct conn_ctx *ctx = ctx_find(conn);

	if (ctx == NULL) {
		k_mutex_unlock(&ctx_lock);
		return BT_GATT_ERR(BT_ATT_ERR_UNLIKELY);
	}
	memcpy(nonce, ctx->session.nonce, sizeof(nonce));
	k_mutex_unlock(&ctx_lock);

	return bt_gatt_attr_read(conn, attr, buf, len, offset, nonce, sizeof(nonce));
}

static ssize_t write_control(struct bt_conn *conn, const struct bt_gatt_attr *attr,
			     const void *buf, uint16_t len, uint16_t offset, uint8_t flags)
{
	ARG_UNUSED(attr);
	ARG_UNUSED(flags);

	if (offset != 0 || len > PROTO_MAX_FRAME) {
		return BT_GATT_ERR(BT_ATT_ERR_INVALID_ATTRIBUTE_LEN);
	}

	k_mutex_lock(&ctx_lock, K_FOREVER);
	struct conn_ctx *ctx = ctx_find(conn);

	if (ctx == NULL || ctx->req_pending) {
		/* One request at a time: wait for the response. */
		k_mutex_unlock(&ctx_lock);
		return BT_GATT_ERR(BT_ATT_ERR_UNLIKELY);
	}
	memcpy(ctx->req, buf, len);
	ctx->req_len = len;
	ctx->req_pending = true;
	k_mutex_unlock(&ctx_lock);

	/* Flash writes and crypto run on the system work queue, not in the
	 * Bluetooth RX thread. */
	k_work_submit(&ctx->rx_work);
	return len;
}

BT_GATT_SERVICE_DEFINE(lsf_svc,
	BT_GATT_PRIMARY_SERVICE(&svc_uuid),
	BT_GATT_CHARACTERISTIC(&session_uuid.uuid, BT_GATT_CHRC_READ, BT_GATT_PERM_READ,
			       read_session, NULL, NULL),
	BT_GATT_CHARACTERISTIC(&control_uuid.uuid, BT_GATT_CHRC_WRITE, BT_GATT_PERM_WRITE,
			       NULL, write_control, NULL),
	BT_GATT_CHARACTERISTIC(&response_uuid.uuid, BT_GATT_CHRC_NOTIFY, BT_GATT_PERM_NONE,
			       NULL, NULL, NULL),
	BT_GATT_CCC(NULL, BT_GATT_PERM_READ | BT_GATT_PERM_WRITE),
);

/* Attribute index of the Response value inside lsf_svc. */
#define RESPONSE_ATTR (&lsf_svc.attrs[6])

static void send_frame(struct conn_ctx *ctx, const uint8_t *buf, size_t len)
{
	int err = bt_gatt_notify(ctx->conn, RESPONSE_ATTR, buf, len);

	if (err) {
		/* Usually the MTU is too small or notifications are off. */
		printk("ble: notify failed %d (len %u)\n", err, (unsigned int)len);
	}
}

static void notify_all(struct k_work *work)
{
	ARG_UNUSED(work);
	uint8_t frame[PROTO_MAX_FRAME];
	size_t len;

	k_mutex_lock(&ctx_lock, K_FOREVER);
	for (size_t i = 0; i < ARRAY_SIZE(ctxs); i++) {
		struct conn_ctx *ctx = &ctxs[i];

		if (ctx->conn && bt_gatt_is_subscribed(ctx->conn, RESPONSE_ATTR,
						       BT_GATT_CCC_NOTIFY) &&
		    proto_build_state_event(&ctx->session, frame, &len) == 0) {
			send_frame(ctx, frame, len);
		}
	}
	k_mutex_unlock(&ctx_lock);
}

void ble_notify_state(void)
{
	k_work_submit(&notify_work);
}

/* ---- bonds from an open-pairing build ------------------------------------ */

#if !defined(CONFIG_LSF_BLE_OPEN_PAIRING)
struct weak_bonds {
	bt_addr_le_t addr[CONFIG_BT_MAX_PAIRED];
	size_t n;
};

static void find_weak_bond(const struct bt_bond_info *info, void *user_data)
{
	struct weak_bonds *w = user_data;
	const struct bt_keys *keys = bt_keys_find_addr(BT_ID_DEFAULT, &info->addr);

	if (keys && (keys->flags & (BT_KEYS_AUTHENTICATED | BT_KEYS_SC)) !=
			    (BT_KEYS_AUTHENTICATED | BT_KEYS_SC) &&
	    w->n < ARRAY_SIZE(w->addr)) {
		bt_addr_le_copy(&w->addr[w->n++], &info->addr);
	}
}

/* Bonds made without a passkey are useless here, and harmful: connected()
 * would ask such a peer for L4, and the refused re-pairing drops its link.
 * Its controller key (HMAC) keeps working without a bond. */
static void drop_weak_bonds(void)
{
	struct weak_bonds w = {0};

	bt_foreach_bond(BT_ID_DEFAULT, find_weak_bond, &w);
	for (size_t i = 0; i < w.n; i++) {
		int err = bt_unpair(BT_ID_DEFAULT, &w.addr[i]);

		printk("ble: removed a bond made without passkey (%d)\n", err);
	}
}
#endif

/* ---- reset & init -------------------------------------------------------- */

static void disconnect_one(struct bt_conn *conn, void *data)
{
	ARG_UNUSED(data);
	bt_conn_disconnect(conn, BT_HCI_ERR_REMOTE_USER_TERM_CONN);
}

int ble_reset_security(void)
{
	int err = bt_unpair(BT_ID_DEFAULT, BT_ADDR_LE_ANY);
	int err2 = config_reset_security_and_schedule();

	bt_conn_foreach(BT_CONN_TYPE_LE, disconnect_one, NULL);
	printk("ble: bonds, keys and schedule cleared\n");
	return err ? err : err2;
}

int ble_init(void)
{
	int err;
	bt_addr_le_t addr;
	size_t count = 1;
	char name[CONFIG_BT_DEVICE_NAME_MAX];

	for (size_t i = 0; i < ARRAY_SIZE(ctxs); i++) {
		k_work_init_delayable(&ctxs[i].timeout, auth_timeout);
		k_work_init(&ctxs[i].rx_work, rx_process);
	}
	k_work_init_delayable(&adv_work, adv_start);
	k_work_init(&notify_work, notify_all);

	err = bt_conn_auth_cb_register(&auth_cb);
	if (!err) {
		err = bt_conn_auth_info_cb_register(&auth_info_cb);
	}
	if (!err) {
		err = bt_enable(NULL);
	}
	if (err) {
		return err;
	}
	/* Bonds and the identity load only after bt_enable(). */
	err = settings_load_subtree("bt");
	if (err) {
		return err;
	}

#if !defined(CONFIG_LSF_BLE_OPEN_PAIRING)
	drop_weak_bonds();
#endif

	/* "LSF-xxxx" from the static identity address, stable across boots. */
	bt_id_get(&addr, &count);
	snprintf(name, sizeof(name), "LSF-%02X%02X", addr.a.val[1], addr.a.val[0]);
	bt_set_name(name);

	boot_ms_pairing_end = k_uptime_get() + PAIRING_WINDOW_MS;
	motion_set_listener(ble_notify_state);
	adv_schedule();
	if (IS_ENABLED(CONFIG_LSF_BLE_OPEN_PAIRING)) {
		printk("ble: %s advertising, OPEN PAIRING (no passkey, dev build)\n", name);
	} else {
		printk("ble: %s advertising, pairing %s\n", name,
		       ble_pairing_open() ? "open for 3 min" : "closed (no passkey)");
	}
	return 0;
}
