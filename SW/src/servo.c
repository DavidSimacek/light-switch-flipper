#include "servo.h"

#include <zephyr/devicetree.h>
#include <zephyr/drivers/pwm.h>
#include <zephyr/sys/util.h>

#define SERVO_NODE DT_ALIAS(servo0)

static const struct pwm_dt_spec servo = PWM_DT_SPEC_GET(SERVO_NODE);

/* Devicetree values are in ns (PWM_USEC), the API here works in us. */
#define MIN_US (DT_PROP(SERVO_NODE, min_pulse) / 1000U)
#define MAX_US (DT_PROP(SERVO_NODE, max_pulse) / 1000U)

static uint32_t current_us;

uint32_t servo_min_us(void)
{
	return MIN_US;
}

uint32_t servo_max_us(void)
{
	return MAX_US;
}

int servo_init(void)
{
	if (!pwm_is_ready_dt(&servo)) {
		return -ENODEV;
	}

	return servo_off();
}

int servo_set_us(uint32_t *us)
{
	uint32_t clamped = CLAMP(*us, MIN_US, MAX_US);
	int err = pwm_set_pulse_dt(&servo, PWM_USEC(clamped));

	if (err == 0) {
		current_us = clamped;
		*us = clamped;
	}
	return err;
}

int servo_off(void)
{
	int err = pwm_set_pulse_dt(&servo, 0);

	if (err == 0) {
		current_us = 0;
	}
	return err;
}

uint32_t servo_get_us(void)
{
	return current_us;
}
