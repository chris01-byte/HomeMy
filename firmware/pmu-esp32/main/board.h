#pragma once
/*
 * Board Rev A5: ESP32-S3 pins, analog inputs and the INA228 (A5 netlist, FIRMWARE_PLATINENDATEN.md).
 * Inputs are read as raw levels (PMU_IN_* bits, 1 = high); the core interprets them.
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/app.h"

#define PIN_MAIN_HOLD 14
#define PIN_MOTION_REQUEST 11
#define PIN_MOTION_RESET 12
#define PIN_DRIVE_REQUEST 46       /* strapping pin: low at a reset (inside the ESP32 and R619), so wheels and lift are off */
#define PIN_WDI 13
#define PIN_CAN_TX 17
#define PIN_CAN_RX 16
#define PIN_CAN_STB 41
#define PIN_LED_DATA 18
#define PIN_I2C_SDA 9
#define PIN_I2C_SCL 10
#define INA228_ADDR 0x40           /* A0 = A1 = GND */

/* First thing after start: ESP_MOTION_REQUEST, ESP_DRIVE_REQUEST, ESP_MOTION_RESET and ESP_WDI low (after a crash they may
 * still be high), then ESP_MAIN_HOLD as given, and release the pin hold set before a restart (FW-83). */
void board_safe_outputs(bool main_hold);
void board_init(void);
/* Reads inputs, analog values and the INA228 (about 3 ms). */
void board_read(pmu_raw_t *raw);
/* Drives ESP_MAIN_HOLD, ESP_MOTION_REQUEST, ESP_DRIVE_REQUEST, ESP_MOTION_RESET and toggles ESP_WDI while allowed. */
void board_write(const pmu_pins_t *pins);
/* Motion outputs low and ESP_MAIN_HOLD frozen for a restart (PMU_RESTART, rollback). */
void board_hold_for_restart(void);
