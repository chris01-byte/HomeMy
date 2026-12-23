#pragma once
/*
 * Restart reason and what must survive a restart of the ESP32 without the flash: a small record in the RTC memory.
 * A cold start (power-on, reset pin, undervoltage) clears it. Crash path: esp_panic_handler is wrapped so that
 * ESP_MOTION_REQUEST and ESP_MOTION_RESET go low before the crash report is printed; since ESP-IDF 5.2 the outputs
 * of the ESP32-S3 otherwise keep their level through a crash and a software restart.
 */
#include <stdbool.h>
#include <stdint.h>

void restart_init(void);                 /* first call in app_main */
uint8_t restart_reason(void);            /* esp_reset_reason_t of this start */
uint8_t restart_crash_count(void);       /* crashes and watchdog resets in a row, including this one */
void restart_stable(void);               /* the firmware has run long enough: forget earlier crashes */
/* The robot was switched off, but the ESP32 is still supplied (bench supply at J11): after the next restart the
 * self-hold must not be taken over again until the button has closed the main switch. */
void restart_set_off(bool off);
bool restart_off(void);
