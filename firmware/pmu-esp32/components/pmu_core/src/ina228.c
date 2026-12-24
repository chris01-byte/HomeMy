#include "pmu/ina228.h"

#include <string.h>

#include "pmu/measure.h"

enum { R_CONFIG = 0x00, R_ADC_CONFIG = 0x01, R_VSHUNT = 0x04, R_VBUS = 0x05, R_DIETEMP = 0x06, R_DIAG_ALRT = 0x0B,
       R_SOVL = 0x0C, R_MANUFACTURER_ID = 0x3E, R_DEVICE_ID = 0x3F };
#define CONFIG_VALUE 0x0000u         /* +-163.84 mV, with 0.5 mOhm +-327.68 A */
#define ADC_CONFIG_VALUE 0xF921u     /* continuous bus, shunt and temperature; 540 us each, 4 averages: 6.5 ms per set */
#define DIAG_SLOWALERT 0x2000u       /* INA_ALERT_N compares the averaged value */
#define DIAG_MEMSTAT 0x0001u         /* 1: calibration memory intact */
#define SOVL_VALUE (PMU_INA_ALERT_MA / 1000 * PMU_SHUNT_NOMINAL_UOHM / 5)   /* 5 uV per step */

static bool read16(pmu_ina_t *d, uint8_t reg, uint16_t *v)
{
    uint8_t b[2];
    if (!d->bus.read(d->bus.ctx, reg, b, 2)) return false;
    *v = (uint16_t)(b[0] << 8 | b[1]);
    return true;
}

static bool setup(pmu_ina_t *d)
{
    uint16_t maker, device, diag;
    if (!read16(d, R_MANUFACTURER_ID, &maker) || !read16(d, R_DEVICE_ID, &device) || maker != 0x5449 ||
        device >> 4 != 0x228 || !read16(d, R_DIAG_ALRT, &diag))
        return false;
    d->memory_fault = !(diag & DIAG_MEMSTAT);
    return d->bus.write16(d->bus.ctx, R_CONFIG, CONFIG_VALUE) &&
           d->bus.write16(d->bus.ctx, R_ADC_CONFIG, ADC_CONFIG_VALUE) &&
           d->bus.write16(d->bus.ctx, R_SOVL, SOVL_VALUE) &&
           d->bus.write16(d->bus.ctx, R_DIAG_ALRT, DIAG_SLOWALERT | DIAG_MEMSTAT);
}

static bool config_ok(pmu_ina_t *d, bool *answered)
{
    uint16_t c, a;
    *answered = read16(d, R_CONFIG, &c) && read16(d, R_ADC_CONFIG, &a);
    return *answered && c == CONFIG_VALUE && a == ADC_CONFIG_VALUE;
}

static bool read_values(pmu_ina_t *d)
{
    uint8_t v[3], s[3], t[2];
    if (!d->bus.read(d->bus.ctx, R_VBUS, v, 3) || !d->bus.read(d->bus.ctx, R_VSHUNT, s, 3) ||
        !d->bus.read(d->bus.ctx, R_DIETEMP, t, 2))
        return false;
    uint32_t vbus = ((uint32_t)v[0] << 16 | (uint32_t)v[1] << 8 | v[2]) >> 4;               /* 195.3125 uV */
    int32_t vsh = (int32_t)((uint32_t)s[0] << 24 | (uint32_t)s[1] << 16 | (uint32_t)s[2] << 8) / 4096;  /* 312.5 nV */
    int16_t temp = (int16_t)(t[0] << 8 | t[1]);                                               /* 7.8125 m degC */
    d->mv = (int32_t)((uint64_t)vbus * 25u * PMU_INA_VBUS_PPM / 128u / 1000000u);
    d->ma = vsh * 5 / 8;                                                                     /* 0.625 mA */
    d->dc = temp * 5 / 64;
    return true;
}

void pmu_ina_init(pmu_ina_t *d, pmu_ina_bus_t bus, uint32_t now)
{
    memset(d, 0, sizeof *d);
    d->bus = bus;
    d->window_ms = now;
}

static bool cycle(pmu_ina_t *d, uint32_t now)
{
    if (!d->ready) {
        if (d->tried && (uint32_t)(now - d->setup_ms) < PMU_INA_SETUP_MS) return false;
        d->tried = true;
        d->setup_ms = d->check_ms = now;
        if (!setup(d)) return false;
        d->ready = true;
        d->fails = 0;
        return false;                /* the first set of values is ready in the next cycle */
    }
    if ((uint32_t)(now - d->check_ms) >= PMU_INA_CHECK_MS) {
        d->check_ms = now;
        bool answered;
        if (!config_ok(d, &answered)) {
            if (answered) {          /* the chip runs with other settings: its values are worthless */
                d->ready = d->good = d->tried = false;
            }
            return false;
        }
    }
    return read_values(d);
}

bool pmu_ina_measure(pmu_ina_t *d, uint32_t now, int32_t *mv, int32_t *ma, int32_t *dc)
{
    bool ok = cycle(d, now);
    d->cycles++;
    if (ok) {
        d->good = true;
        d->good_ms = now;
        d->fails = 0;
    } else {
        d->errors++;
        d->total_errors++;
        if (d->fails < 255) d->fails++;
        if (d->ready && d->fails >= PMU_INA_FAILS) d->ready = false;
    }
    if ((uint32_t)(now - d->window_ms) >= PMU_INA_WINDOW_MS) {
        d->error_permille = (uint16_t)(d->errors * 1000u / d->cycles);
        d->cycles = d->errors = 0;
        d->window_ms = now;
    }
    if (d->good && (uint32_t)(now - d->good_ms) <= PMU_INA_HOLD_MS) {
        *mv = d->mv;
        *ma = d->ma;
        *dc = d->dc;
        return true;
    }
    d->good = false;
    *mv = *ma = *dc = PMU_MEAS_INVALID;
    return false;
}
