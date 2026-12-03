#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

#include "serial_protocol.h"
#include "servo.h"

int main(void)
{
	printk("light-switch-flipper boot\n");

	if (servo_init() != 0) {
		printk("servo PWM not ready\n");
		return 0;
	}

	serial_protocol_init();
	serial_protocol_run();

	return 0;
}
