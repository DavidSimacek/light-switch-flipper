#include "serial_protocol.h"

#include <errno.h>
#include <stdbool.h>
#include <stdlib.h>
#include <string.h>

#include <zephyr/device.h>
#include <zephyr/devicetree.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/byteorder.h>
#include <zephyr/sys/printk.h>

#include "ble.h"
#include "clock.h"
#include "config.h"
#include "evlog.h"
#include "motion.h"
#include "servo.h"
#include "tz.h"

/*
 * Line-based text protocol for bench work and provisioning before the cover
 * goes on (the closed enclosure blocks USB). It can be typed in any serial
 * terminal or sent by tools/servo.py. Each command ends with CR or LF and
 * gets exactly one final reply line starting with "ok" or "err"; "show" and
 * "help" print info lines before it.
 *
 * Calibration (raw pulses, bypass the motion profile):
 *   1500          output a 1500 us pulse (clamped to the devicetree limits)
 *   +10 / -10     move relative to the current pulse
 *   limp          stop the pulses
 *   ?             current pulse
 * Actions (use the stored motion profile):
 *   on | off | idle | release
 * Configuration:
 *   show
 *   set <on|off|idle|kick_on|kick_off|kick_ms|travel_ms|return_ms> <n|.>
 *                 ("." = the current pulse, handy while calibrating)
 *   set end <idle_release|idle_hold|stay_release|stay_hold>
 *   passkey <6 digits> | passkey clear
 *   time <unix seconds>
 *   tz <POSIX TZ>            e.g. tz CET-1CEST,M3.5.0,M10.5.0/3
 *   sched                    list entries
 *   sched <i> <on|off> <hh:mm> <days>    days: 7 chars Mon..Sun, e.g. 1111100
 *   sched <i> clear
 *   unpair                   forget every bonded phone and controller key
 *   log [n]                  last n events (default 20)
 */

#define LINE_MAX_LEN 80
#define LINE_QUEUE_LEN 4

struct line {
	char text[LINE_MAX_LEN];
};

K_MSGQ_DEFINE(line_queue, sizeof(struct line), LINE_QUEUE_LEN, 1);

/* Receive state, only touched from the UART ISR. */
static struct line rx_line;
static size_t rx_len;
static bool rx_overflow;

static const char *const end_names[END_MODE_COUNT] = {
	"idle_release", "idle_hold", "stay_release", "stay_hold"};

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

static bool parse_long(const char *text, long *value)
{
	char *end;

	if (text == NULL) {
		return false;
	}
	*value = strtol(text, &end, 10);
	return end != text && *end == '\0';
}

static void reply_err(int err)
{
	switch (err) {
	case -EBUSY:
		printk("err busy\n");
		break;
	case -EINVAL:
		printk("err invalid value\n");
		break;
	case -EACCES:
		printk("err not calibrated, set on and off first\n");
		break;
	default:
		printk("err %d\n", err);
		break;
	}
}

static void reply_position(void)
{
	uint32_t us = servo_get_us();

	if (us == 0) {
		printk("ok limp\n");
	} else {
		printk("ok %u\n", us);
	}
}

static void move_to(long us)
{
	int err = motion_jog(us < 0 ? 0 : (uint32_t)us);

	if (err) {
		reply_err(err);
	} else {
		reply_position();
	}
}

static void cmd_action(enum motion_action action)
{
	int err = motion_request(action, EV_SRC_SERIAL);

	if (err) {
		reply_err(err);
	} else {
		printk("ok\n");
	}
}

static void print_sched(unsigned int i, const struct sched_entry *e)
{
	char days[8];

	for (int d = 0; d < 7; d++) {
		days[d] = (e->days & BIT(d)) ? '1' : '0';
	}
	days[7] = '\0';
	printk("sched %u %s %s %02u:%02u %s\n", i, e->enabled ? "on " : "dis",
	       e->action == MOTION_ON ? "on" : "off", e->hour, e->minute, days);
}

static void cmd_show(void)
{
	struct motion_cfg c;
	char tz[TZ_MAX_LEN];
	static const char *const states[] = {"unknown", "on", "off"};

	config_get_motion(&c);
	config_get_tz(tz);

	printk("on %u  off %u  idle %u  (%s)\n", c.on_us, c.off_us, c.idle_us,
	       config_motion_calibrated() ? "calibrated" : "NOT calibrated");
	printk("kick_on %u  kick_off %u  kick_ms %u  travel_ms %u  return_ms %u\n",
	       c.kick_on_us, c.kick_off_us, c.kick_ms, c.travel_ms, c.return_ms);
	printk("end %s\n", end_names[c.end_mode]);
	printk("switch %s  pulse %u  busy %d\n", states[motion_switch_state()],
	       servo_get_us(), motion_busy());

	int64_t now = clock_now();

	if (now < 0) {
		printk("time not set (scheduler paused)\n");
	} else {
		struct tz_info t;
		struct civil_time lt;

		clock_get_tz(&t);
		tz_localtime(&t, now, &lt);
		printk("time %lld  local %04d-%02u-%02u %02u:%02u:%02u wday %u\n", now,
		       lt.year, lt.month, lt.day, lt.hour, lt.minute, lt.second, lt.wday);
	}
	printk("tz \"%s\"\n", tz);
	printk("passkey %s  keys 0x%02x  bonds %d\n",
	       config_get_passkey() == PASSKEY_UNSET ? "NOT set" : "set", config_key_mask(),
	       ble_bond_count());
	printk("ok\n");
}

static void cmd_set(char *field, char *value)
{
	struct motion_cfg c;
	long v;

	if (field == NULL || value == NULL) {
		printk("err usage: set <field> <value>\n");
		return;
	}
	config_get_motion(&c);

	if (strcmp(field, "end") == 0) {
		int mode = -1;

		for (int i = 0; i < END_MODE_COUNT; i++) {
			if (strcmp(value, end_names[i]) == 0) {
				mode = i;
			}
		}
		if (mode < 0) {
			printk("err end: idle_release|idle_hold|stay_release|stay_hold\n");
			return;
		}
		c.end_mode = (uint8_t)mode;
	} else {
		if (strcmp(value, ".") == 0) {
			v = servo_get_us();
			if (v == 0) {
				printk("err servo limp, move it first\n");
				return;
			}
		} else if (!parse_long(value, &v) || v < 0 || v > UINT16_MAX) {
			printk("err bad number\n");
			return;
		}

		uint16_t u = (uint16_t)v;

		if (strcmp(field, "on") == 0) {
			c.on_us = u;
		} else if (strcmp(field, "off") == 0) {
			c.off_us = u;
		} else if (strcmp(field, "idle") == 0) {
			c.idle_us = u;
		} else if (strcmp(field, "kick_on") == 0) {
			c.kick_on_us = u;
		} else if (strcmp(field, "kick_off") == 0) {
			c.kick_off_us = u;
		} else if (strcmp(field, "kick_ms") == 0) {
			c.kick_ms = u;
		} else if (strcmp(field, "travel_ms") == 0) {
			c.travel_ms = u;
		} else if (strcmp(field, "return_ms") == 0) {
			c.return_ms = u;
		} else {
			printk("err unknown field\n");
			return;
		}
	}

	int err = config_set_motion(&c);

	if (err) {
		reply_err(err);
	} else {
		evlog_config_motion(EV_SRC_SERIAL, &c);
		printk("ok\n");
	}
}

static void cmd_passkey(char *arg)
{
	long v;
	int err;

	uint8_t kind;

	if (arg != NULL && strcmp(arg, "clear") == 0) {
		err = config_set_passkey(PASSKEY_UNSET);
		kind = EV_SEC_PASSKEY_CLEARED;
	} else if (arg != NULL && strlen(arg) == 6 && parse_long(arg, &v) && v >= 0) {
		err = config_set_passkey((uint32_t)v);
		kind = EV_SEC_PASSKEY_SET;
	} else {
		printk("err usage: passkey <6 digits> | passkey clear\n");
		return;
	}
	if (err) {
		reply_err(err);
	} else {
		evlog_security(EV_SRC_SERIAL, kind, 0);
		printk("ok\n");
	}
}

static void cmd_time(char *arg)
{
	char *end;
	long long v;

	if (arg == NULL) {
		printk("err usage: time <unix seconds>\n");
		return;
	}
	v = strtoll(arg, &end, 10);
	if (*end != '\0' || v < 1600000000LL) {
		printk("err bad time\n");
		return;
	}
	clock_set(v, EV_SRC_SERIAL);
	printk("ok\n");
}

static void cmd_tz(char *arg)
{
	struct tz_info t;
	const char *s = arg ? arg : "";
	char old[TZ_MAX_LEN];

	if (tz_parse(s, &t) != 0) {
		printk("err bad POSIX TZ\n");
		return;
	}
	config_get_tz(old);
	int err = config_set_tz(s);

	if (err) {
		reply_err(err);
	} else {
		if (strcmp(old, s) != 0) {
			evlog_config_tz(EV_SRC_SERIAL);
		}
		printk("ok\n");
	}
}

static void cmd_sched(char *idx_s, char *action, char *hm, char *days)
{
	long idx;
	struct sched_entry e = {0};

	if (idx_s == NULL) {
		for (unsigned int i = 0; i < SCHED_MAX; i++) {
			(void)config_get_sched(i, &e);
			if (e.days != 0 || e.enabled) {
				print_sched(i, &e);
			}
		}
		printk("ok\n");
		return;
	}
	if (!parse_long(idx_s, &idx) || idx < 0 || idx >= SCHED_MAX || action == NULL) {
		printk("err usage: sched <0..%d> <on|off|clear> <hh:mm> <days>\n", SCHED_MAX - 1);
		return;
	}
	if (strcmp(action, "clear") != 0) {
		unsigned int h, m;

		if (hm == NULL || days == NULL || strlen(hm) != 5 || hm[2] != ':' ||
		    strlen(days) != 7) {
			printk("err usage: sched <i> <on|off> <hh:mm> <1111100>\n");
			return;
		}
		h = (unsigned int)atoi(hm);
		m = (unsigned int)atoi(hm + 3);
		for (int d = 0; d < 7; d++) {
			if (days[d] == '1') {
				e.days |= BIT(d);
			} else if (days[d] != '0') {
				printk("err days are 7 chars of 0/1, Monday first\n");
				return;
			}
		}
		e.enabled = 1;
		e.hour = (uint8_t)h;
		e.minute = (uint8_t)m;
		if (strcmp(action, "on") == 0) {
			e.action = MOTION_ON;
		} else if (strcmp(action, "off") == 0) {
			e.action = MOTION_OFF;
		} else {
			printk("err action is on, off or clear\n");
			return;
		}
		if (h > 23 || m > 59) {
			printk("err bad time\n");
			return;
		}
	} else {
		e.action = MOTION_OFF; /* any valid action; the entry is disabled */
	}

	int err = config_set_sched((unsigned int)idx, &e);

	if (err) {
		reply_err(err);
	} else {
		evlog_config_sched(EV_SRC_SERIAL, (unsigned int)idx, &e);
		printk("ok\n");
	}
}

static void cmd_unpair(void)
{
	evlog_security(EV_SRC_SERIAL, EV_SEC_RESET, 0);
	int err = ble_reset_security();

	if (err) {
		reply_err(err);
	} else {
		printk("ok\n");
	}
}

static const char *const ev_names[] = {
	"?", "boot", "time_sync", "switch", "servo_release", "fw", "config", "security",
	"sched_skipped", "log_dropped", "crash"};

static void print_src(uint8_t src)
{
	if (src == EV_SRC_SYS) {
		printk("fw");
	} else if (src == EV_SRC_SERIAL) {
		printk("serial");
	} else if (src == EV_SRC_BLE_LINK) {
		printk("ble-link");
	} else if ((src & 0xF0) == 0x10) {
		printk("ble-key%u", src & 0x0F);
	} else if (EV_SRC_IS_SCHED(src)) {
		printk("sched%u", src & 0x0F);
	} else {
		printk("src%02x", src);
	}
}

static void print_event(const struct evlog_rec *r, const struct tz_info *tz)
{
	const uint8_t *d = r->data;

	printk("#%u b%u ", r->seq, r->boot);
	if (r->flags & EV_F_UPTIME) {
		printk("+%us ", r->time);
	} else {
		struct civil_time lt;

		tz_localtime(tz, r->time, &lt);
		printk("%04d-%02u-%02u %02u:%02u:%02u ", lt.year, lt.month, lt.day, lt.hour,
		       lt.minute, lt.second);
	}
	printk("%s ", r->type < ARRAY_SIZE(ev_names) ? ev_names[r->type] : "?");
	print_src(r->src);

	switch (r->type) {
	case EV_BOOT:
		printk(" cause 0x%x%s v%u.%u.%u%s", sys_get_le32(d),
		       sys_get_le32(d) == 0 ? " (power-on)" : "", d[4], d[5], d[6],
		       (r->flags & EV_F_X) ? " test" : "");
		break;
	case EV_TIME_SYNC:
		if (r->flags & EV_F_X) {
			printk(" first, at uptime %us", sys_get_le32(d));
		} else {
			printk(" delta %ds", (int32_t)sys_get_le32(d));
		}
		break;
	case EV_SWITCH:
		printk(" action %u result %u state %u", d[0], d[1], d[2]);
		break;
	case EV_SERVO_RELEASE:
		printk(" %u us", sys_get_le16(d));
		break;
	case EV_FW:
		printk(" kind %u v%u.%u.%u", d[0], d[1], d[2], d[3]);
		break;
	case EV_CONFIG:
		printk(" kind %u", d[0]);
		if (d[0] == EV_CFG_MOTION) {
			printk(" on %u off %u idle %u", sys_get_le16(d + 1), sys_get_le16(d + 3),
			       sys_get_le16(d + 5));
		} else if (d[0] == EV_CFG_SCHED) {
			printk(" entry %u en %u days 0x%02x %02u:%02u action %u", d[1], d[2], d[3],
			       d[4], d[5], d[6]);
		} else if (d[0] == EV_CFG_TZ) {
			printk(" std %d min dst %u", (int16_t)sys_get_le16(d + 1), d[3]);
		}
		break;
	case EV_SECURITY:
		printk(" kind %u", d[0]);
		if (d[0] == EV_SEC_BONDED) {
			printk(" %02X:%02X:%02X:%02X:%02X:%02X", d[6], d[5], d[4], d[3], d[2], d[1]);
		} else if (d[0] == EV_SEC_REJECTED) {
			printk(" count %u", sys_get_le16(d + 1));
		} else if (d[0] == EV_SEC_KEY_ADDED || d[0] == EV_SEC_KEY_REMOVED) {
			printk(" slot %u", d[1]);
		}
		break;
	case EV_SCHED_SKIPPED:
		printk(" count %u last entry %u action %u", sys_get_le16(d), d[2], d[3]);
		break;
	case EV_LOG_DROPPED:
		printk(" count %u", sys_get_le16(d));
		break;
	case EV_CRASH:
		printk(" reason %u pc 0x%08x thread %c%c", d[0], sys_get_le32(d + 1),
		       d[5] ? d[5] : '?', d[6] ? d[6] : '?');
		break;
	default:
		break;
	}
	printk("\n");
}

static void cmd_log(char *arg)
{
	long n = 20;
	struct evlog_rec recs[4];
	struct tz_info tz;

	if (arg != NULL && (!parse_long(arg, &n) || n <= 0)) {
		printk("err usage: log [count]\n");
		return;
	}
	clock_get_tz(&tz);

	uint32_t next = evlog_next_seq();
	uint32_t from = (uint32_t)n < next ? next - (uint32_t)n : 0;

	while (from < next) {
		uint32_t resume;
		int cnt = evlog_read(from, recs, ARRAY_SIZE(recs), &resume);

		if (cnt < 0) {
			reply_err(cnt);
			return;
		}
		for (int i = 0; i < cnt; i++) {
			print_event(&recs[i], &tz);
		}
		if (resume <= from) {
			break;
		}
		from = resume;
	}
	printk("ok\n");
}

static void cmd_help(void)
{
	printk("calibrate: <us> (%u..%u), +<us>, -<us>, limp, ?\n", servo_min_us(),
	       servo_max_us());
	printk("actions:   on, off, idle, release\n");
	printk("config:    show, set <field> <n|.>, set end <mode>, passkey <6 digits>,\n");
	printk("           time <unix>, tz <POSIX TZ>, sched [<i> <on|off|clear> <hh:mm> "
	       "<days>], unpair\n");
	printk("log:       log [count]\n");
	printk("ok\n");
}

static void handle_line(char *text)
{
	char *argv[6] = {0};
	int argc = 0;
	char *save;
	long value;

	for (char *tok = strtok_r(text, " \t", &save); tok && argc < (int)ARRAY_SIZE(argv);
	     tok = strtok_r(NULL, " \t", &save)) {
		argv[argc++] = tok;
	}
	if (argc == 0) {
		return;
	}

	const char *cmd = argv[0];

	if (strcmp(cmd, "?") == 0) {
		reply_position();
	} else if (strcmp(cmd, "limp") == 0) {
		cmd_action(MOTION_RELEASE);
	} else if (strcmp(cmd, "on") == 0) {
		cmd_action(MOTION_ON);
	} else if (strcmp(cmd, "off") == 0) {
		cmd_action(MOTION_OFF);
	} else if (strcmp(cmd, "idle") == 0) {
		cmd_action(MOTION_IDLE);
	} else if (strcmp(cmd, "release") == 0) {
		cmd_action(MOTION_RELEASE);
	} else if (strcmp(cmd, "show") == 0) {
		cmd_show();
	} else if (strcmp(cmd, "set") == 0) {
		cmd_set(argv[1], argv[2]);
	} else if (strcmp(cmd, "passkey") == 0) {
		cmd_passkey(argv[1]);
	} else if (strcmp(cmd, "time") == 0) {
		cmd_time(argv[1]);
	} else if (strcmp(cmd, "tz") == 0) {
		cmd_tz(argv[1]);
	} else if (strcmp(cmd, "sched") == 0) {
		cmd_sched(argv[1], argv[2], argv[3], argv[4]);
	} else if (strcmp(cmd, "unpair") == 0) {
		cmd_unpair();
	} else if (strcmp(cmd, "log") == 0) {
		cmd_log(argv[1]);
	} else if (strcmp(cmd, "help") == 0) {
		cmd_help();
	} else if (cmd[0] == '+' || cmd[0] == '-') {
		if (!parse_long(cmd, &value)) {
			printk("err bad number\n");
		} else if (servo_get_us() == 0) {
			printk("err servo limp, send an absolute value first\n");
		} else {
			move_to((long)servo_get_us() + value);
		}
	} else if (parse_long(cmd, &value)) {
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
