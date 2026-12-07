#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

#include "ble.h"
#include "clock.h"
#include "config.h"
#include "motion.h"
#include "scheduler.h"
#include "serial_protocol.h"
#include "servo.h"

int main(void)
{
	int err;

	printk("light-switch-flipper boot\n");

	if (servo_init() != 0) {
		printk("servo PWM not ready\n");
		return 0;
	}

	err = config_init();
	if (err) {
		/* Keep going on defaults: the serial port still works for
		 * diagnosis, and a flip stays refused until calibrated. */
		printk("config load failed %d, using defaults\n", err);
	}

	clock_init();
	motion_init();
	scheduler_init();

	err = ble_init();
	if (err) {
		printk("ble init failed %d\n", err);
	}

	serial_protocol_init();
	serial_protocol_run();

	return 0;
}
