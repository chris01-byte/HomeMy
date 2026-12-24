/* Host tests of the INA228 driver against a register model with bus faults (FW-30). */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "pmu/ina228.h"
#include "pmu/measure.h"
#include "pmu/monitor.h"
#include "pmu/params.h"

static int failures, checks;
#define CHECK(c)                                                                    \
    do {                                                                            \
        checks++;                                                                   \
        if (!(c)) { failures++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } \
    } while (0)

/* Register model: 16-bit registers, VSHUNT/VBUS/DIETEMP from physical values; the bus can fail. */
typedef struct {
    uint16_t reg[64];
    double volt, amp, celsius;       /* voltage at the VBUS pin side of R225 = battery / 1.015 */
    bool dead;                       /* no acknowledge */
    int error_percent;
    int writes;
} chip_t;
static chip_t CHIP;
static uint32_t rnd = 1;
static bool fails(void)
{
    rnd = rnd * 1103515245u + 12345u;
    return CHIP.dead || (int)(rnd >> 16 & 0x7FFF) % 100 < CHIP.error_percent;
}
static bool rd(void *c, uint8_t reg, uint8_t *b, size_t n)
{
    (void)c;
    static bool cycle_fails;
    if (reg == 0x05) cycle_fails = fails();        /* one decision per measurement cycle (VBUS is read first) */
    if (CHIP.dead || (cycle_fails && (reg == 0x05 || reg == 0x04 || reg == 0x06))) return false;
    if (n == 3) {
        int32_t v = reg == 0x05 ? (int32_t)(CHIP.volt / 1.015 / 195.3125e-6 + 0.5) : (int32_t)(CHIP.amp * 0.0005 / 312.5e-9);
        uint32_t raw = (uint32_t)v << 4;
        b[0] = (uint8_t)(raw >> 16); b[1] = (uint8_t)(raw >> 8); b[2] = (uint8_t)raw;
        return true;
    }
    uint16_t v = reg == 0x06 ? (uint16_t)(int16_t)(CHIP.celsius / 7.8125e-3) : CHIP.reg[reg];
    b[0] = (uint8_t)(v >> 8); b[1] = (uint8_t)v;
    return true;
}
static bool wr(void *c, uint8_t reg, uint16_t v)
{
    (void)c;
    if (CHIP.dead) return false;
    CHIP.reg[reg] = v;
    CHIP.writes++;
    return true;
}
static void chip_reset(void)
{
    memset(&CHIP, 0, sizeof CHIP);
    CHIP.reg[0x3E] = 0x5449;
    CHIP.reg[0x3F] = 0x2281;
    CHIP.reg[0x01] = 0xFB68;                        /* reset value of ADC_CONFIG */
    CHIP.reg[0x0B] = 0x0001;
    CHIP.volt = 40.0;
    CHIP.amp = 12.0;
    CHIP.celsius = 41.5;
}

static pmu_ina_t D;
static int32_t mv, ma, dc;
static void start(uint32_t now) { chip_reset(); pmu_ina_init(&D, (pmu_ina_bus_t){rd, wr, NULL}, now); }

static void test_values_and_setup(void)
{
    start(0);
    CHECK(!pmu_ina_measure(&D, 0, &mv, &ma, &dc) && mv == PMU_MEAS_INVALID);        /* setup cycle */
    CHECK(CHIP.reg[0x01] == 0xF921 && CHIP.reg[0x0C] == 7000 && CHIP.reg[0x0B] == 0x2001);
    CHECK(pmu_ina_measure(&D, 10, &mv, &ma, &dc));
    CHECK(abs(mv - 40000) <= 2 && abs(ma - 12000) <= 1 && abs(dc - 415) <= 1);
    CHIP.amp = -3.0;                                                                 /* reverse current */
    CHECK(pmu_ina_measure(&D, 20, &mv, &ma, &dc) && abs(ma + 3000) <= 1);
    CHIP.amp = 200.0;
    CHECK(pmu_ina_measure(&D, 30, &mv, &ma, &dc) && abs(ma - 200000) <= 1);
    CHECK(!D.memory_fault);
    start(0);
    CHIP.reg[0x0B] = 0;                                                              /* damaged calibration memory */
    pmu_ina_measure(&D, 0, &mv, &ma, &dc);
    CHECK(D.memory_fault);
}

static void test_gap(uint32_t gap_ms, uint32_t base, uint32_t *invalid_ms)
{
    start(base);
    uint32_t t = base;
    for (int i = 0; i < 30; i++, t += 10) pmu_ina_measure(&D, t, &mv, &ma, &dc);
    CHIP.dead = true;
    *invalid_ms = 0;
    for (uint32_t e = 0; e < gap_ms; e += 10, t += 10)
        if (!pmu_ina_measure(&D, t, &mv, &ma, &dc)) *invalid_ms += 10;
    CHIP.dead = false;
    uint32_t back = 0;
    while (!pmu_ina_measure(&D, t, &mv, &ma, &dc) && back < 1000) { t += 10; back += 10; }
    *invalid_ms += back;
}

static void test_faults(void)
{
    uint32_t inv;
    /* Up to 50 ms the last value stands in; afterwards the chip answers again within one setup interval. */
    test_gap(40, 0, &inv);
    CHECK(inv == 0);
    test_gap(200, 0, &inv);
    CHECK(inv >= 150 && inv <= 300);
    test_gap(900, 0, &inv);
    CHECK(inv >= 850 && inv <= 970);                                                 /* stays below the 1 s limit */
    test_gap(200, 0x7FFFFF00u, &inv);                                                /* clock passes 2^31 and 2^32 */
    CHECK(inv >= 150 && inv <= 300);
    test_gap(200, 0xFFFFFF00u, &inv);
    CHECK(inv >= 150 && inv <= 300);

    /* A flipped configuration bit freezes or falsifies the readings: found within a second, set up again. */
    start(0);
    uint32_t t = 0;
    for (int i = 0; i < 20; i++, t += 10) pmu_ina_measure(&D, t, &mv, &ma, &dc);
    CHIP.reg[0x01] = 0x7921;
    int seen_invalid = 0;
    for (int i = 0; i < 130; i++, t += 10) seen_invalid += !pmu_ina_measure(&D, t, &mv, &ma, &dc);
    CHECK(seen_invalid >= 1 && seen_invalid <= 3 && CHIP.reg[0x01] == 0xF921 && mv != PMU_MEAS_INVALID);
}

/* The 50 A stop and undervoltage stage 3 must come in time although single readings fail. */
static bool no_load(void *c, uint8_t *b, size_t cap, size_t *len) { (void)c; (void)b; (void)cap; (void)len; return false; }
static void run_disturbed(int percent, double volt, double amp, uint32_t *t_i, uint32_t *t_uv, bool *meas_invalid)
{
    pmu_params_t p;
    pmu_params_init(&p, (pmu_param_storage_t){no_load, NULL, NULL, NULL}, NULL, NULL);
    pmu_events_t e;
    pmu_ev_init(&e, (pmu_log_storage_t){0, NULL, NULL, NULL, 0}, NULL, NULL);
    pmu_monitor_t m;
    pmu_monitor_init(&m, 0);
    start(0);
    CHIP.volt = volt;
    CHIP.amp = amp;
    CHIP.error_percent = percent;
    *t_i = *t_uv = 0;
    *meas_invalid = false;
    for (uint32_t t = 0; t < 30000; t += 10) {
        pmu_meas_t x = {.sys_mv = (int32_t)(volt * 1000), .motion_mv = (int32_t)(volt * 1000), .motion_ma = 0,
                        .charge_ma = 0, .th20_dc = 350, .th21_dc = 350, .j15_dc = 300};
        pmu_ina_measure(&D, t, &x.batt_mv, &x.batt_ma, &x.ina_dc);
        x.rest_mv = pmu_rest_mv(x.batt_mv, x.batt_ma, 80);
        x.ina_error_permille = pmu_ina_error_permille(&D);
        pmu_monitor_update(&m, &p, &x, &e, t);
        if (m.i_stage == 2 && !*t_i) *t_i = t;
        if (m.uv_stage == 3 && !*t_uv) *t_uv = t;
        if (m.meas_invalid) *meas_invalid = true;
    }
}

static void test_monitor_with_faults(void)
{
    uint32_t ti, tu;
    bool mi;
    for (int percent = 0; percent <= 5; percent++) {
        run_disturbed(percent, 40.0, 52.0, &ti, &tu, &mi);
        CHECK(ti >= 1990 && ti <= 2060 && !mi);
        run_disturbed(percent, 31.0, 3.0, &ti, &tu, &mi);                            /* 31.24 V without load */
        CHECK(tu >= 4990 && tu <= 5060 && !mi);
    }
    run_disturbed(30, 40.0, 5.0, &ti, &tu, &mi);                                     /* 30 % errors: not usable */
    CHECK(mi && ti == 0 && tu == 0);
}

int main(void)
{
    test_values_and_setup();
    test_faults();
    test_monitor_with_faults();
    printf("%d checks, %d failures\n", checks, failures);
    return failures ? EXIT_FAILURE : EXIT_SUCCESS;
}
