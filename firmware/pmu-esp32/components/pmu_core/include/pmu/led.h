/* Brightness of the LED strip against the current limiter in its cable (owner decision 2026-12-24).
 * The limiter switches the strip off for good at 1.20 to 1.38 A; a dark strip no longer warns of live drives. The dimming
 * keeps normal pictures below that. It is no protection: against a short circuit only the limiter helps. */
#ifndef PMU_LED_H
#define PMU_LED_H

#include <stdint.h>

#define PMU_LED_MAX_MA 1000u
#define PMU_LED_DARK_MA 1u       /* per LED, also when dark */
#define PMU_LED_FULL_MA 36u      /* per LED: brightest picture is cyan, 455 of 255 per colour, at 20 mA per colour */

static inline uint8_t pmu_led_dim(uint32_t count, uint8_t pct)
{
    uint32_t dark = count * PMU_LED_DARK_MA;
    if (!count) return pct;
    uint32_t most = dark < PMU_LED_MAX_MA ? (PMU_LED_MAX_MA - dark) * 100u / (count * PMU_LED_FULL_MA) : 0;
    return pct < most ? pct : (uint8_t)most;
}

#endif
