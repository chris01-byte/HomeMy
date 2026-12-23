#pragma once
/* LED strip on J18 (WS2812B or SK6812 class, GRB, through U14 to 5 V). Patterns per contracts/ros/system-lifecycle.md. */
#include <stdbool.h>
#include <stdint.h>

void led_start(void);
/* From the control task: state to show (PMU_LC_*, PMU_LED_*), whether the drives are live, number of LEDs, brightness
 * in percent. */
void led_set(uint8_t state, bool live, uint16_t count, uint8_t brightness_pct);
