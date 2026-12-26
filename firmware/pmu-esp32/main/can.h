#pragma once
/* CAN on the TWAI controller: 1 Mbit/s classical CAN, only standard data frames 0x300-0x33F are passed on. */
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    uint16_t id;
    uint8_t dlc;
    uint8_t data[8];
} can_frame_t;

/* Starts the controller and a receive task. */
void can_start(void);
/* Next received frame without waiting. Heartbeat, commands and time come before parameter access and bulk data, so
 * that a flood of the latter cannot hold up a stop. */
bool can_next(can_frame_t *f);
/* Sends without waiting; counts a full transmit queue as an error. Callback for the core. */
void can_send(void *ctx, uint16_t id, const uint8_t data[8]);
/* Every 100 ms from the control task: recovers from bus-off. Returns how often the bus went off since the last call
 * and adds other errors to *errors. */
uint32_t can_supervise(uint32_t *errors);
