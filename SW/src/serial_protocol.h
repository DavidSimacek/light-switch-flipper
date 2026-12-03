#ifndef SERIAL_PROTOCOL_H_
#define SERIAL_PROTOCOL_H_

/* Starts receiving command lines on the console UART (USB CDC-ACM). */
void serial_protocol_init(void);

/* Executes received commands; never returns. */
void serial_protocol_run(void);

#endif
