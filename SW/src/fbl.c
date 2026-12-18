#include "fbl.h"

#include <string.h>

#include <zephyr/dfu/mcuboot.h>
#include <zephyr/init.h>
#include <zephyr/kernel.h>
#include <zephyr/mgmt/mcumgr/mgmt/callbacks.h>
#include <zephyr/mgmt/mcumgr/mgmt/mgmt_defines.h>
#include <zephyr/mgmt/mcumgr/grp/img_mgmt/img_mgmt.h>
#include <zephyr/mgmt/mcumgr/grp/img_mgmt/img_mgmt_callbacks.h>
#include <zephyr/storage/flash_map.h>
#include <zephyr/sys/printk.h>
#include <zephyr/sys/reboot.h>

#include "evlog.h"

#define FBL_CONFIRM_DELAY_S 30

/* MCUmgr slot numbers of image 0. */
#define SLOT_UPDATE 1

/* ---- no downgrades -------------------------------------------------------
 *
 * MCUboot's own downgrade check needs overwrite-only mode, which has no
 * rollback. We keep rollback and block old images in the app instead, on
 * both ways an image could get booted from slot 1:
 * - upload: the first chunk carries the image header; refuse it unless its
 *   version is higher than the running one;
 * - "test" of an image already in slot 1: after an update, slot 1 holds the
 *   previous version (that's what rollback needs). Once the new image is
 *   confirmed it isn't needed any more, so erase it, whatever its version.
 */

static int running_version(struct image_version *ver)
{
	return img_mgmt_my_version(ver);
}

static void log_fw(uint8_t kind, const struct image_version *v)
{
	uint8_t d[4] = {kind, v->iv_major, v->iv_minor, (uint8_t)v->iv_revision};

	evlog_add(EV_FW, EV_SRC_SYS, 0, d, sizeof(d));
}

static void log_fw_running(uint8_t kind)
{
	struct image_version v = {0};

	(void)running_version(&v);
	log_fw(kind, &v);
}

static enum mgmt_cb_return upload_check(uint32_t event, enum mgmt_cb_return prev_status,
					int32_t *rc, uint16_t *group, bool *abort_more,
					void *data, size_t data_size)
{
	const struct img_mgmt_upload_check *check = data;
	const struct img_mgmt_upload_req *req = check->req;
	struct image_header hdr;
	struct image_version cur;

	ARG_UNUSED(event);
	ARG_UNUSED(prev_status);
	ARG_UNUSED(abort_more);
	ARG_UNUSED(data_size);

	/* MCUmgr only accepts later chunks for an upload whose first chunk
	 * (offset 0) went through here. */
	if (req->off != 0) {
		return MGMT_CB_OK;
	}

	if (req->img_data.len < sizeof(hdr) || running_version(&cur) != 0) {
		*rc = MGMT_ERR_EINVAL;
		return MGMT_CB_ERROR_RC;
	}
	memcpy(&hdr, req->img_data.value, sizeof(hdr));

	if (img_mgmt_vercmp(&hdr.ih_ver, &cur) <= 0) {
		printk("fbl: refused upload %u.%u.%u, running %u.%u.%u\n",
		       hdr.ih_ver.iv_major, hdr.ih_ver.iv_minor, hdr.ih_ver.iv_revision,
		       cur.iv_major, cur.iv_minor, cur.iv_revision);
		log_fw(EV_FW_REFUSED, &hdr.ih_ver);
		*group = MGMT_GROUP_ID_IMAGE;
		*rc = IMG_MGMT_ERR_CURRENT_VERSION_IS_NEWER;
		return MGMT_CB_ERROR_ERR;
	}
	return MGMT_CB_OK;
}

static struct mgmt_callback upload_cb = {
	.callback = upload_check,
	.event_id = MGMT_EVT_OP_IMG_MGMT_DFU_CHUNK,
};

/* The uploaded image was marked for test: it boots at the next reset. */
static enum mgmt_cb_return pending_hook(uint32_t event, enum mgmt_cb_return prev_status,
					int32_t *rc, uint16_t *group, bool *abort_more,
					void *data, size_t data_size)
{
	struct image_version v = {0};

	ARG_UNUSED(event);
	ARG_UNUSED(prev_status);
	ARG_UNUSED(rc);
	ARG_UNUSED(group);
	ARG_UNUSED(abort_more);
	ARG_UNUSED(data);
	ARG_UNUSED(data_size);

	(void)img_mgmt_read_info(SLOT_UPDATE, &v, NULL, NULL);
	log_fw(EV_FW_PENDING, &v);
	return MGMT_CB_OK;
}

static struct mgmt_callback pending_cb = {
	.callback = pending_hook,
	.event_id = MGMT_EVT_OP_IMG_MGMT_DFU_PENDING,
};

static int fbl_hooks_init(void)
{
	/* Before main(), so before BLE (and the SMP service) is up. */
	mgmt_callback_register(&upload_cb);
	mgmt_callback_register(&pending_cb);
	return 0;
}

SYS_INIT(fbl_hooks_init, APPLICATION, CONFIG_APPLICATION_INIT_PRIORITY);

/* Only on a confirmed image: until then slot 1 is the way back.
 * at_boot: found on a normal boot, not right after confirming. */
static void drop_old_image(bool at_boot)
{
	struct image_version old, cur;
	int err;

	/* Nothing complete in slot 1 (empty, or an upload in progress). */
	if (img_mgmt_read_info(SLOT_UPDATE, &old, NULL, NULL) != 0) {
		return;
	}
	/* An image marked for test (the next update) stays. Anything else in
	 * slot 1 is the image we came from: erase it even if it is newer, which
	 * it is after a one-off downgrade, so it can't be started again. */
	if (img_mgmt_state_flags(SLOT_UPDATE) & IMG_MGMT_STATE_F_PENDING) {
		return;
	}

	/* A newer image left in slot 1 at boot is one that failed its test
	 * boot: MCUboot just put the old one back. */
	if (at_boot && running_version(&cur) == 0 && img_mgmt_vercmp(&old, &cur) > 0) {
		log_fw(EV_FW_ROLLED_BACK, &old);
	}
	err = boot_erase_img_bank(PARTITION_ID(slot1_partition));
	printk("fbl: old image %u.%u.%u erased from slot 1 (%d)\n",
	       old.iv_major, old.iv_minor, old.iv_revision, err);
}

/* ---- test boot after an update ------------------------------------------ */

static void confirm(struct k_work *work)
{
	int err = boot_write_img_confirmed();

	ARG_UNUSED(work);
	if (err) {
		/* Stays in test mode: the next reboot reverts. */
		printk("fbl: confirm failed %d\n", err);
		log_fw_running(EV_FW_CONFIRM_FAILED);
		return;
	}
	printk("fbl: new firmware confirmed\n");
	log_fw_running(EV_FW_CONFIRMED);
	drop_old_image(false);
}

static K_WORK_DELAYABLE_DEFINE(confirm_work, confirm);

void fbl_boot_check(bool healthy)
{
	if (boot_is_img_confirmed()) {
		/* Normally a no-op; finishes the erase if a power cut hit it. */
		drop_old_image(true);
		return;
	}
	if (!healthy) {
		printk("fbl: test boot unhealthy, reverting\n");
		log_fw_running(EV_FW_UNHEALTHY);
		k_msleep(200); /* let the log thread write it */
		sys_reboot(SYS_REBOOT_COLD);
	}
	log_fw_running(EV_FW_TEST_BOOT);
	printk("fbl: test boot, confirming in %d s\n", FBL_CONFIRM_DELAY_S);
	k_work_schedule(&confirm_work, K_SECONDS(FBL_CONFIRM_DELAY_S));
}
