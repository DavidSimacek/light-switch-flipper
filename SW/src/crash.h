#ifndef CRASH_H_
#define CRASH_H_

/*
 * Fatal errors: Zephyr's default handler halts the CPU, which leaves a
 * device behind a closed cover dead until its power is cut. Ours records
 * the reason in RAM that survives a soft reset, then reboots. At the next
 * boot crash_log_previous() puts it in the event log (EV_CRASH).
 *
 * Best effort: a bootloader may reuse that RAM, then nothing is logged
 * (the boot event's reset cause still says "software").
 */
void crash_log_previous(void);

#endif
