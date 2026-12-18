#include "crash.h"

#include <string.h>

#include <zephyr/fatal.h>
#include <zephyr/kernel.h>
#include <zephyr/linker/section_tags.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/reboot.h>

#include "evlog.h"

#define CRASH_MAGIC 0x4C534643U /* "LSFC" */

struct crash_info {
	uint32_t magic;
	uint32_t reason;
	uint32_t pc;
	char thread[4];
	uint32_t check; /* ~magic ^ reason ^ pc: tells garbage from a record */
};

static __noinit struct crash_info crash;

static uint32_t checksum(const struct crash_info *c)
{
	uint32_t t;

	memcpy(&t, c->thread, sizeof(t));
	return ~c->magic ^ c->reason ^ c->pc ^ t;
}

void k_sys_fatal_error_handler(unsigned int reason, const struct arch_esf *esf)
{
	const char *name = k_thread_name_get(k_current_get());

	crash.magic = CRASH_MAGIC;
	crash.reason = reason;
	crash.pc = esf ? esf->basic.pc : 0;
	memset(crash.thread, 0, sizeof(crash.thread));
	if (name) {
		strncpy(crash.thread, name, sizeof(crash.thread));
	}
	crash.check = checksum(&crash);

	/* Reboot rather than halt: a halted device behind the cover is lost.
	 * During a test boot MCUboot then reverts to the previous image. */
	sys_reboot(SYS_REBOOT_COLD);
	CODE_UNREACHABLE;
}

void crash_log_previous(void)
{
	if (crash.magic == CRASH_MAGIC && crash.check == checksum(&crash)) {
		uint8_t d[7];

		d[0] = (uint8_t)crash.reason;
		sys_put_le32(crash.pc, d + 1);
		d[5] = (uint8_t)crash.thread[0];
		d[6] = (uint8_t)crash.thread[1];
		evlog_add(EV_CRASH, EV_SRC_SYS, 0, d, sizeof(d));
		printk("crash before this boot: reason %u pc 0x%08x thread %.4s\n", crash.reason,
		       crash.pc, crash.thread);
	}
	crash.magic = 0;
}
