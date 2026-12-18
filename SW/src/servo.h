#ifndef SERVO_H_
#define SERVO_H_

#include <stdint.h>

/* Limits of the safety clamp from the devicetree, in microseconds. */
uint32_t servo_min_us(void);
uint32_t servo_max_us(void);

/* Rest (centred) pulse from the devicetree, in microseconds. */
uint32_t servo_home_us(void);

/* Configures the PWM, drives the servo to the rest position for a moment,
 * then leaves the signal off (servo limp).
 */
int servo_init(void);

/* Outputs a pulse of the given width, clamped to the limits.
 * Stores the pulse actually applied in *us.
 * A watchdog stops the pulses 3 s after the last call (no position
 * feedback, so a stall can't be detected otherwise).
 */
int servo_set_us(uint32_t *us);

/* Called from the system work queue when the watchdog has stopped the
 * pulses (not for servo_off()). */
typedef void (*servo_listener_t)(uint32_t released_us);
void servo_set_release_listener(servo_listener_t cb);

/* Stops the pulses; an SG90 then stops holding its position. */
int servo_off(void);

/* Current pulse width in microseconds, or 0 when off. */
uint32_t servo_get_us(void);

#endif
