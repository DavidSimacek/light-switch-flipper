#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

#include "ble.h"
#include "clock.h"
#include "config.h"
#include "crash.h"
#include "evlog.h"
#include "fbl.h"
#include "motion.h"
#include "scheduler.h"
#include "serial_protocol.h"
#include "servo.h"

int main(void)
{
	int err;
	bool healthy = true;

	printk("light-switch-flipper boot\n");
	/* First, so the boot event leads and everything after it is logged. */
	evlog_init();
	crash_log_previous();

	if (servo_init() != 0) {
		printk("servo PWM not ready\n");
		fbl_boot_check(false);
		return 0;
	}

	err = config_init();
	if (err) {
		/* Keep going on defaults: the serial port still works for
		 * diagnosis, and a flip stays refused until calibrated. */
		printk("config load failed %d, using defaults\n", err);
		healthy = false;
	}

	clock_init();
	motion_init();
	scheduler_init();

	err = ble_init();
	if (err) {
		printk("ble init failed %d\n", err);
		healthy = false;
	}

	/* After a BLE update: keep the new image only if all of the above
	 * came up, otherwise go back to the old one. */
	fbl_boot_check(healthy);

	serial_protocol_init();
	serial_protocol_run();

	return 0;
}
