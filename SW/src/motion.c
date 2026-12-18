#include "motion.h"

#include <errno.h>

#include <zephyr/kernel.h>
#include <zephyr/sys/atomic.h>
#include <zephyr/sys/printk.h>

#include "config.h"
#include "evlog.h"
#include "servo.h"

#define MOTION_STACK_SIZE 1024
#define MOTION_PRIORITY 5

K_THREAD_STACK_DEFINE(motion_stack, MOTION_STACK_SIZE);
static struct k_work_q motion_q;
static struct k_work motion_work;

static atomic_t busy;
static enum motion_action pending;
static uint8_t pending_src;
static atomic_t state = ATOMIC_INIT(SWITCH_UNKNOWN);
static motion_listener_t listener;

static void go(uint32_t us)
{
	int err = servo_set_us(&us);

	if (err) {
		printk("motion: pwm error %d\n", err);
	}
}

static void release(void)
{
	(void)servo_off();
}

/* Position on the far side of idle from `target`, `dist` away from idle. */
static uint32_t kick_position(const struct motion_cfg *c, uint32_t target, uint32_t dist)
{
	return target > c->idle_us ? c->idle_us - dist : c->idle_us + dist;
}

static void run_flip(const struct motion_cfg *c, bool on)
{
	uint32_t target = on ? c->on_us : c->off_us;
	uint32_t kick = on ? c->kick_on_us : c->kick_off_us;

	if (kick > 0) {
		go(kick_position(c, target, kick));
		k_msleep(c->kick_ms);
	}

	go(target);
	k_msleep(c->travel_ms);
	atomic_set(&state, on ? SWITCH_ON : SWITCH_OFF);

	switch (c->end_mode) {
	case END_IDLE_RELEASE:
		go(c->idle_us);
		k_msleep(c->return_ms);
		release();
		break;
	case END_IDLE_HOLD:
		go(c->idle_us);
		break;
	case END_STAY_RELEASE:
		release();
		break;
	case END_STAY_HOLD:
	default:
		break;
	}
}

static void run_idle(const struct motion_cfg *c)
{
	go(c->idle_us);
	if (c->end_mode != END_IDLE_HOLD) {
		k_msleep(c->return_ms);
		release();
	}
}

static void notify(void)
{
	if (listener) {
		listener();
	}
}

static void log_switch(enum motion_action action, uint8_t src, uint8_t result)
{
	uint8_t d[3] = {(uint8_t)action, result, (uint8_t)atomic_get(&state)};

	evlog_add(EV_SWITCH, src, 0, d, sizeof(d));
}

static void on_servo_release(uint32_t us)
{
	uint8_t d[2] = {(uint8_t)us, (uint8_t)(us >> 8)};

	evlog_add(EV_SERVO_RELEASE, EV_SRC_SYS, 0, d, sizeof(d));
	notify();
}

static void motion_handler(struct k_work *work)
{
	ARG_UNUSED(work);
	struct motion_cfg c;

	config_get_motion(&c);
	notify();

	switch (pending) {
	case MOTION_ON:
		run_flip(&c, true);
		break;
	case MOTION_OFF:
		run_flip(&c, false);
		break;
	case MOTION_IDLE:
		run_idle(&c);
		break;
	case MOTION_RELEASE:
		release();
		break;
	default:
		break;
	}

	log_switch(pending, pending_src, EV_SW_DONE);
	atomic_clear(&busy);
	notify();
}

void motion_init(void)
{
	k_work_queue_init(&motion_q);
	k_work_queue_start(&motion_q, motion_stack, K_THREAD_STACK_SIZEOF(motion_stack),
			   MOTION_PRIORITY, NULL);
	k_thread_name_set(&motion_q.thread, "motion");
	k_work_init(&motion_work, motion_handler);
	/* The watchdog changes the pulse in STATE: tell the controllers. */
	servo_set_release_listener(on_servo_release);
}

int motion_request(enum motion_action action, uint8_t src)
{
	if (action < MOTION_ON || action > MOTION_RELEASE) {
		log_switch(action, src, EV_SW_INVALID);
		return -EINVAL;
	}
	if ((action == MOTION_ON || action == MOTION_OFF) && !config_motion_calibrated()) {
		log_switch(action, src, EV_SW_NOT_CALIBRATED);
		return -EACCES;
	}
	if (!atomic_cas(&busy, 0, 1)) {
		/* The scheduler retries every second: log only its final run. */
		if (!EV_SRC_IS_SCHED(src)) {
			log_switch(action, src, EV_SW_BUSY);
		}
		return -EBUSY;
	}
	pending = action;
	pending_src = src;
	k_work_submit_to_queue(&motion_q, &motion_work);
	return 0;
}

int motion_jog(uint32_t us)
{
	if (!atomic_cas(&busy, 0, 1)) {
		return -EBUSY;
	}
	int err = servo_set_us(&us);

	atomic_clear(&busy);
	if (err == 0) {
		notify();
	}
	return err;
}

bool motion_busy(void)
{
	return atomic_get(&busy) != 0;
}

enum switch_state motion_switch_state(void)
{
	return (enum switch_state)atomic_get(&state);
}

void motion_set_listener(motion_listener_t cb)
{
	listener = cb;
}
