#pragma once
/* LED strip on J18 (WS2812B or SK6812 class, GRB, through U14 to 5 V). Patterns per contracts/ros/system-lifecycle.md. */
#include <stdint.h>

void led_start(void);
/* From the control task: lifecycle state to show (PMU_LC_*), number of LEDs, brightness in percent. */
void led_set(uint8_t state, uint16_t count, uint8_t brightness_pct);
