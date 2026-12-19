#pragma once
/*
 * Board Rev A3: ESP32-S3 pins, analog inputs and the INA228 (A3 netlist, FIRMWARE_ANFORDERUNGEN.md section 3).
 * Inputs are read as raw levels (PMU_IN_* bits, 1 = high); the core interprets them.
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/app.h"

#define PIN_MAIN_HOLD 14
#define PIN_MOTION_REQUEST 11
#define PIN_MOTION_RESET 12
#define PIN_WDI 13
#define PIN_CAN_TX 17
#define PIN_CAN_RX 16
#define PIN_CAN_STB 41
#define PIN_LED_DATA 18
#define PIN_I2C_SDA 9
#define PIN_I2C_SCL 10
#define INA228_ADDR 0x40           /* A0 = A1 = GND */

/* First thing after start: keep ESP_MAIN_HOLD high and release the pin hold set before a restart (FW-83). */
void board_keep_main_hold(void);
void board_init(void);
/* Reads inputs, analog values and the INA228 (about 1.5 ms). */
void board_read(pmu_raw_t *raw);
/* Drives ESP_MAIN_HOLD, ESP_MOTION_REQUEST, ESP_MOTION_RESET and toggles ESP_WDI while allowed. */
void board_write(const pmu_pins_t *pins);
/* Freezes ESP_MAIN_HOLD for a restart (PMU_RESTART, rollback). */
void board_hold_for_restart(void);
uint32_t board_ina_errors(void);
