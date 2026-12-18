#include "servo.h"

#include <zephyr/devicetree.h>
#include <zephyr/drivers/pwm.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>
#include <zephyr/sys/util.h>

#define SERVO_NODE DT_ALIAS(servo0)

static const struct pwm_dt_spec servo = PWM_DT_SPEC_GET(SERVO_NODE);

/* Devicetree values are in ns (PWM_USEC), the API here works in us. */
#define MIN_US (DT_PROP(SERVO_NODE, min_pulse) / 1000U)
#define MAX_US (DT_PROP(SERVO_NODE, max_pulse) / 1000U)
#define HOME_US (DT_PROP(SERVO_NODE, home_pulse) / 1000U)

BUILD_ASSERT(HOME_US >= MIN_US && HOME_US <= MAX_US,
	     "home-pulse must be inside min-pulse..max-pulse");

/* Long enough for a full 153 deg swing of an SG90 (about 0.3 s) plus margin. */
#define HOME_HOLD_MS 700

/* Watchdog: a pulse held this long is stopped, whoever set it. The servo
 * can't report its position, so this is what keeps a stalled SG90 (blocked
 * toggle, bad calibration, a hold mode, a forgotten jog) from cooking. Above
 * the 3 s travel_ms maximum, so a normal flip never trips it. */
#define HOLD_MAX_MS 3000

static uint32_t current_us;
static int64_t set_ms;
static K_MUTEX_DEFINE(lock);

static servo_listener_t release_listener;

static void hold_expired(struct k_work *work);
static K_WORK_DELAYABLE_DEFINE(hold_work, hold_expired);

static void hold_expired(struct k_work *work)
{
	ARG_UNUSED(work);
	uint32_t released = 0;

	k_mutex_lock(&lock, K_FOREVER);
	/* A new pulse set while this was waiting for the lock rearmed it. */
	if (current_us != 0 && k_uptime_get() - set_ms >= HOLD_MAX_MS &&
	    pwm_set_pulse_dt(&servo, 0) == 0) {
		printk("servo: held %u us for %d ms, released\n", current_us, HOLD_MAX_MS);
		released = current_us;
		current_us = 0;
	}
	k_mutex_unlock(&lock);

	/* Outside the lock: the listener may read the servo state. */
	if (released && release_listener) {
		release_listener(released);
	}
}

void servo_set_release_listener(servo_listener_t cb)
{
	release_listener = cb;
}

uint32_t servo_min_us(void)
{
	return MIN_US;
}

uint32_t servo_max_us(void)
{
	return MAX_US;
}

uint32_t servo_home_us(void)
{
	return HOME_US;
}

int servo_init(void)
{
	uint32_t us = HOME_US;
	int err;

	if (!pwm_is_ready_dt(&servo)) {
		return -ENODEV;
	}

	/* The servo can creep on power-up (floating signal line during reset,
	 * SG90 start-up kick), and it adds up over many resets. Drive it to the
	 * rest position once so it never walks towards an end stop.
	 */
	err = servo_set_us(&us);
	if (err == 0) {
		k_msleep(HOME_HOLD_MS);
	}

	/* Off even if homing failed, so the servo never stays driven. */
	int off_err = servo_off();

	return err != 0 ? err : off_err;
}

int servo_set_us(uint32_t *us)
{
	uint32_t clamped = CLAMP(*us, MIN_US, MAX_US);

	k_mutex_lock(&lock, K_FOREVER);
	int err = pwm_set_pulse_dt(&servo, PWM_USEC(clamped));

	if (err == 0) {
		current_us = clamped;
		set_ms = k_uptime_get();
		*us = clamped;
		k_work_reschedule(&hold_work, K_MSEC(HOLD_MAX_MS));
	}
	k_mutex_unlock(&lock);
	return err;
}

int servo_off(void)
{
	k_mutex_lock(&lock, K_FOREVER);
	int err = pwm_set_pulse_dt(&servo, 0);

	if (err == 0) {
		current_us = 0;
		k_work_cancel_delayable(&hold_work);
	}
	k_mutex_unlock(&lock);
	return err;
}

uint32_t servo_get_us(void)
{
	return current_us;
}
