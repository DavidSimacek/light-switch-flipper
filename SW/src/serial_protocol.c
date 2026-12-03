#include "serial_protocol.h"

#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

#include <zephyr/device.h>
#include <zephyr/devicetree.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/printk.h>

#include "servo.h"

/*
 * Line-based text protocol, so it can be typed in any serial terminal as well
 * as sent by tools/servo.py. Each command ends with CR or LF and gets exactly
 * one reply line starting with "ok" or "err".
 *
 *   1500    output a 1500 us pulse (clamped to the devicetree limits)
 *   +10     move 10 us from the current pulse (-10 the other way)
 *   off     stop the pulses, the servo goes limp
 *   ?       report the current pulse
 *   help    list the commands
 */

#define LINE_MAX_LEN 32
#define LINE_QUEUE_LEN 4

struct line {
	char text[LINE_MAX_LEN];
};

K_MSGQ_DEFINE(line_queue, sizeof(struct line), LINE_QUEUE_LEN, 1);

/* Receive state, only touched from the UART ISR. */
static struct line rx_line;
static size_t rx_len;
static bool rx_overflow;

static void rx_byte(uint8_t byte)
{
	if (byte == '\r' || byte == '\n') {
		if (rx_len > 0 && !rx_overflow) {
			rx_line.text[rx_len] = '\0';
			/* If the queue is full the line is dropped (no reply). */
			(void)k_msgq_put(&line_queue, &rx_line, K_NO_WAIT);
		}
		rx_len = 0;
		rx_overflow = false;
		return;
	}

	if (rx_len < LINE_MAX_LEN - 1) {
		rx_line.text[rx_len++] = (char)byte;
	} else {
		rx_overflow = true;
	}
}

static void uart_cb(const struct device *dev, void *user_data)
{
	ARG_UNUSED(user_data);

	if (!uart_irq_update(dev) || !uart_irq_rx_ready(dev)) {
		return;
	}

	uint8_t byte;

	while (uart_fifo_read(dev, &byte, 1) == 1) {
		rx_byte(byte);
	}
}

static bool parse_int(const char *text, long *value)
{
	char *end;

	*value = strtol(text, &end, 10);
	return end != text && *end == '\0';
}

static void reply_position(void)
{
	uint32_t us = servo_get_us();

	if (us == 0) {
		printk("ok off\n");
	} else {
		printk("ok %u\n", us);
	}
}

static void move_to(long us)
{
	if (us < 0) {
		us = 0;
	}

	uint32_t target = (uint32_t)us;
	int err = servo_set_us(&target);

	if (err != 0) {
		printk("err pwm %d\n", err);
		return;
	}
	reply_position();
}

static void handle_line(char *text)
{
	long value;

	/* Ignore surrounding spaces. */
	while (*text == ' ' || *text == '\t') {
		text++;
	}
	for (size_t n = strlen(text); n > 0 && (text[n - 1] == ' ' || text[n - 1] == '\t');
	     n--) {
		text[n - 1] = '\0';
	}

	if (text[0] == '\0') {
		return;
	}

	if (strcmp(text, "?") == 0) {
		reply_position();
	} else if (strcmp(text, "off") == 0) {
		int err = servo_off();

		if (err != 0) {
			printk("err pwm %d\n", err);
		} else {
			reply_position();
		}
	} else if (strcmp(text, "help") == 0) {
		printk("commands: <us> (%u..%u), +<us>, -<us>, off, ?, help\n",
		       servo_min_us(), servo_max_us());
		printk("ok\n");
	} else if (text[0] == '+' || text[0] == '-') {
		if (!parse_int(text, &value)) {
			printk("err bad number\n");
		} else if (servo_get_us() == 0) {
			printk("err servo off, send an absolute value first\n");
		} else {
			move_to((long)servo_get_us() + value);
		}
	} else if (parse_int(text, &value)) {
		move_to(value);
	} else {
		printk("err unknown command, try help\n");
	}
}

void serial_protocol_init(void)
{
	const struct device *uart_dev = DEVICE_DT_GET(DT_CHOSEN(zephyr_console));

	uart_irq_callback_user_data_set(uart_dev, uart_cb, NULL);
	uart_irq_rx_enable(uart_dev);
}

void serial_protocol_run(void)
{
	struct line line;

	while (true) {
		k_msgq_get(&line_queue, &line, K_FOREVER);
		handle_line(line.text);
	}
}
