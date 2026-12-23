#pragma once
/*
 * Battery monitor INA228 (FW-30): setup, reading and fault handling over a register interface of the platform.
 *
 * - A failed read is repeated in the next cycle; the last good value stands in for up to PMU_INA_HOLD_MS.
 * - After PMU_INA_FAILS failed cycles in a row the chip is set up again, at most every PMU_INA_SETUP_MS.
 * - Every PMU_INA_CHECK_MS the configuration is read back. A changed register would freeze or falsify the values,
 *   so they are discarded until the setup has run again.
 * - The share of failed cycles over PMU_INA_WINDOW_MS is reported (pmu_ina_error_permille).
 */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define PMU_INA_HOLD_MS 50u
#define PMU_INA_FAILS 5u
#define PMU_INA_SETUP_MS 100u
#define PMU_INA_CHECK_MS 1000u
#define PMU_INA_WINDOW_MS 10000u
#define PMU_INA_VBUS_PPM 1015000     /* R225 (15 kOhm) in front of the 1 MOhm VBUS input, board Rev A4 */
#define PMU_INA_ALERT_MA 70000       /* INA_ALERT_N: averaged current above this (above every hardware limit) */

typedef struct {
    bool (*read)(void *ctx, uint8_t reg, uint8_t *buf, size_t n);   /* big endian, as on the bus */
    bool (*write16)(void *ctx, uint8_t reg, uint16_t value);
    void *ctx;
} pmu_ina_bus_t;

typedef struct {
    pmu_ina_bus_t bus;
    bool ready;                    /* set up and answering */
    bool tried;                    /* setup_ms is valid */
    bool memory_fault;             /* the chip reports a damaged calibration memory */
    uint8_t fails;                 /* failed cycles in a row */
    uint32_t setup_ms, check_ms;
    bool good;                     /* mv, ma and dc hold a value read at good_ms */
    uint32_t good_ms;
    int32_t mv, ma, dc;
    uint32_t window_ms, cycles, errors;
    uint16_t error_permille;       /* of the last complete window */
    uint32_t total_errors;
} pmu_ina_t;

void pmu_ina_init(pmu_ina_t *d, pmu_ina_bus_t bus, uint32_t now_ms);
/* One measurement cycle. mV with PMU_INA_VBUS_PPM, mA for PMU_SHUNT_NOMINAL_UOHM (positive = out of the battery),
 * 0.1 degC. Returns false and PMU_MEAS_INVALID in all three if there is no value younger than PMU_INA_HOLD_MS. */
bool pmu_ina_measure(pmu_ina_t *d, uint32_t now_ms, int32_t *mv, int32_t *ma, int32_t *dc);
static inline uint16_t pmu_ina_error_permille(const pmu_ina_t *d) { return d->error_permille; }
