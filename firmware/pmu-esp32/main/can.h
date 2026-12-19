#pragma once
/* CAN on the TWAI controller: 1 Mbit/s classical CAN, only standard data frames 0x300-0x33F are passed on. */
#include <stdint.h>

#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"

typedef struct {
    uint16_t id;
    uint8_t dlc;
    uint8_t data[8];
} can_frame_t;

/* Starts the controller and a receive task that puts PMU frames into the returned queue. */
QueueHandle_t can_start(void);
/* Sends without waiting; counts a full transmit queue as an error. Callback for pmu_app_init. */
void can_send(void *ctx, uint16_t id, const uint8_t data[8]);
/* Every 100 ms from the control task: recovers from bus-off. Returns errors since the last call. */
uint32_t can_supervise(void);
