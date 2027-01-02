/* Host tests: charging detection, charging station, Hall sensor check, state of charge, capacity measurement, battery
 * record. Sensor values as in the data sheet of the TMCS1108A2U at 3.3 V: 330 mV, 100 mV/A. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "pmu/battery.h"
#include "pmu/events.h"
#include "pmu/params.h"
#include "pmu/proto.h"

static int failures, checks;
#define CHECK(c)                                                                    \
    do {                                                                            \
        checks++;                                                                   \
        if (!(c)) { failures++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } \
    } while (0)

/* ---- fixtures ------------------------------------------------------------------------------------------------ */
#define CAP 8
typedef struct { uint8_t slot[CAP][32]; int writes; } ram_t;
static bool rw(void *c, uint32_t s, const uint8_t e[32]) { ram_t *r = c; memcpy(r->slot[s], e, 32); r->writes++; return true; }
static bool rr(void *c, uint32_t s, uint8_t e[32]) { memcpy(e, ((ram_t *)c)->slot[s], 32); return true; }
static pmu_log_storage_t ram(ram_t *r, bool erase)
{
    if (erase) { memset(r->slot, 0xFF, sizeof r->slot); r->writes = 0; }
    return (pmu_log_storage_t){CAP, rw, rr, r, 0};
}
static bool no_load(void *c, uint8_t *b, size_t cap, size_t *len) { (void)c; (void)b; (void)cap; (void)len; return false; }

typedef struct { uint16_t code[64]; int32_t value[64]; int n; } notes_t;
static void nt(void *c, uint16_t code, uint8_t sev, uint32_t seq, int32_t value)
{
    (void)sev; (void)seq;
    notes_t *n = c;
    if (n->n < 64) { n->code[n->n] = code; n->value[n->n] = value; n->n++; }
}
static int32_t last_value(const notes_t *n, uint16_t code)
{
    for (int i = n->n - 1; i >= 0; i--) if (n->code[i] == code) return n->value[i];
    return INT32_MIN;
}

typedef struct {
    pmu_params_t p;
    pmu_events_t e;
    pmu_battery_t b;
    ram_t log_ram, bat_ram;
    notes_t notes;
    pmu_bat_input_t in;
    uint32_t t;
} fx_t;
static fx_t F;

static void fx_init(void)
{
    memset(&F, 0, sizeof F);
    pmu_params_init(&F.p, (pmu_param_storage_t){no_load, NULL, NULL, NULL}, NULL, NULL);
    pmu_ev_init(&F.e, (pmu_log_storage_t){0, NULL, NULL, NULL, 0}, nt, &F.notes);
    pmu_bat_init(&F.b, ram(&F.bat_ram, true), 0);
    F.in = (pmu_bat_input_t){.hall_mv = 330, .charge_ma = 0, .batt_ma = 3000, .rest_mv = 39000, .uv_stage = 0};
}
static void hall_amps(double a)
{
    F.in.hall_mv = 330 + (int32_t)(a * 100);
    F.in.charge_ma = (int32_t)(a * 1000);
}
static void run(uint32_t ms, uint32_t step)
{
    for (uint32_t end = F.t + ms; F.t < end;) {
        F.t += step;
        pmu_bat_update(&F.b, &F.p, &F.in, &F.e, F.t, step);
    }
}
static void set(uint16_t id, int64_t v) { CHECK(pmu_param_write(&F.p, id, v, true, PMU_SRC_PARAM_ACCESS) == PMU_PS_OK); }

/* ---- tests --------------------------------------------------------------------------------------------------- */
static void test_charging_detection(void)
{
    fx_init();
    hall_amps(0.2);                                    /* below charge_threshold_ma (300 mA) */
    run(2000, 10);
    CHECK(!pmu_bat_charging(&F.b));
    hall_amps(2.0);
    F.in.batt_ma = 1500;
    run(400, 10);
    CHECK(!pmu_bat_charging(&F.b));                    /* charge_detect_ms = 500 */
    run(200, 10);
    CHECK(pmu_bat_charging(&F.b) && last_value(&F.notes, PMU_EV_CHARGING_START) >= 1900);
    run(3600000 - 600, 1000);                          /* about one hour at 2 A */
    hall_amps(0.0);
    run(4900, 10);
    CHECK(pmu_bat_charging(&F.b));                     /* charge_release_ms = 5000 */
    run(200, 10);
    CHECK(!pmu_bat_charging(&F.b));
    int32_t mah = last_value(&F.notes, PMU_EV_CHARGING_END);
    CHECK(mah >= 1995 && mah <= 2005);                 /* charged in the session, without the load */
    CHECK(F.bat_ram.writes >= 2);                      /* record at start and end */
}

/* FW-95: the charging station supplies the computer, with and without charging the battery. */
static void test_station_supply(void)
{
    fx_init();
    F.in.batt_ma = 15;                                 /* what the PMU alone takes; the computer is not running */
    run(20000, 10);
    CHECK(!pmu_bat_station(&F.b));
    F.in.linux_alive = true;
    run(2900, 10);
    CHECK(!pmu_bat_station(&F.b));
    run(200, 10);
    CHECK(pmu_bat_station(&F.b) && !pmu_bat_charging(&F.b) && last_value(&F.notes, PMU_EV_STATION_SUPPLY) == 15);
    F.in.linux_alive = false;                          /* the computer restarts at the station */
    run(60000, 10);
    F.in.batt_ma = PMU_MEAS_INVALID;                   /* a missing reading changes nothing */
    run(900, 10);
    CHECK(pmu_bat_station(&F.b));
    F.in.batt_ma = -5;                                 /* leakage of the diodes */
    run(6000, 10);
    CHECK(pmu_bat_station(&F.b));
    F.in.linux_alive = true;
    F.in.batt_ma = 250;                                /* the computer takes more than the station delivers: still docked */
    run(20000, 10);
    CHECK(pmu_bat_station(&F.b));
    F.in.batt_ma = 600;                                /* the station has switched off, the battery takes over */
    run(4900, 10);
    CHECK(pmu_bat_station(&F.b));                      /* charge_release_ms, like charging */
    run(200, 10);
    CHECK(!pmu_bat_station(&F.b) && !pmu_ev_active(&F.e, PMU_EV_STATION_SUPPLY));
    for (int k = 0; k < 20; k++) {                     /* short gaps in the current are no station */
        F.in.batt_ma = k % 2 ? 20 : 700;
        run(2500, 10);
        CHECK(!pmu_bat_station(&F.b));
    }
    set(0x0508, 0);                                    /* set up without the sensor: no station, nothing to lock */
    F.in.batt_ma = 15;
    run(20000, 10);
    CHECK(!pmu_bat_station(&F.b));
}

/* FW-96: a battery charged while the PMU was off. */
static void test_switched_on(void)
{
    static const struct { int32_t rest_mv, soc; } CURVE[] = {        /* voltage without load drop -> 10 % below the curve */
        {33000, -1}, {35300, 100}, {36100, 250}, {36900, 400}, {38100, 550}, {39300, 700}, {40050, 775}, {42000, 850}};
    for (size_t k = 0; k < sizeof CURVE / sizeof CURVE[0]; k++) {
        fx_init();
        set(0x010B, 17500);
        F.in.rest_mv = 41500;
        run(11000, 100);
        F.in.rest_mv = 35000;
        F.in.batt_ma = 20000;
        run(2835000, 1000);                                          /* 15750 mAh -> 5 % */
        CHECK(pmu_bat_soc(&F.b) >= 48 && pmu_bat_soc(&F.b) <= 51 && !F.b.raised);
        pmu_bat_switched_on(&F.b, &F.p, CURVE[k].rest_mv, &F.e, F.t);
        int32_t soc = pmu_bat_soc(&F.b), want = CURVE[k].soc < 50 ? 50 : CURVE[k].soc;
        CHECK(soc >= want - 2 && soc <= want + 1 && F.b.raised == (CURVE[k].soc > 50));
        CHECK(!F.b.raised || (last_value(&F.notes, PMU_EV_SOC_RAISED) >= 48 && last_value(&F.notes, PMU_EV_SOC_RAISED) <= 51));
        int32_t rel = pmu_bat_rel_mah(&F.b);
        pmu_bat_switched_on(&F.b, &F.p, CURVE[k].rest_mv, &F.e, F.t);    /* switched on again: no second rise ... */
        pmu_bat_switched_on(&F.b, &F.p, 34000, &F.e, F.t);               /* ... and never down */
        CHECK(pmu_bat_rel_mah(&F.b) == rel);
    }
    /* The raised count is in the record, and no capacity is measured from this cycle: part of the charge was not counted. */
    pmu_battery_t b2;
    pmu_bat_init(&b2, ram(&F.bat_ram, false), 0);
    CHECK(b2.raised && b2.ref && pmu_bat_rel_mah(&b2) == pmu_bat_rel_mah(&F.b));
    F.in.batt_ma = 15000;
    run(1800000, 1000);                                              /* 7500 mAh */
    F.in.uv_stage = 3;
    run(1000, 1000);
    CHECK(F.b.capacity_measured_mah == 0 && pmu_bat_soc(&F.b) == 0);
    F.in.uv_stage = 0;
    F.in.batt_ma = 0;
    F.in.rest_mv = 41500;
    run(11000, 100);
    CHECK(!F.b.raised && pmu_bat_soc(&F.b) == 950);                  /* the next full point ends that */
    /* Without a known full point or capacity there is nothing to raise. */
    fx_init();
    pmu_bat_switched_on(&F.b, &F.p, 40000, &F.e, 0);
    set(0x010B, 17500);
    pmu_bat_switched_on(&F.b, &F.p, 40000, &F.e, 0);
    pmu_bat_switched_on(&F.b, &F.p, PMU_MEAS_INVALID, &F.e, 0);
    CHECK(!F.b.raised && pmu_bat_soc(&F.b) == PMU_INVALID_U16 && last_value(&F.notes, PMU_EV_SOC_RAISED) == INT32_MIN);
}

static void test_hall_invalid(void)
{
    fx_init();
    F.in.hall_mv = 0;                                  /* cable pulled: pull-down reads 0 V */
    F.in.charge_ma = PMU_MEAS_INVALID;
    run(150, 10);
    CHECK(!pmu_ev_active(&F.e, PMU_EV_HALL_NO_SIGNAL));
    run(100, 10);
    CHECK(pmu_ev_active(&F.e, PMU_EV_HALL_NO_SIGNAL) && F.b.no_signal && F.b.hall_avg_mv == PMU_MEAS_INVALID);
    CHECK(pmu_ev_stop(&F.e) == PMU_STOP_PLANNED && !pmu_ev_active(&F.e, PMU_EV_HALL_SIGNAL_INVALID));
    F.in.hall_mv = PMU_ADC_OVERRANGE;                  /* short to 3.3 V, or a foreign voltage */
    run(500, 10);
    CHECK(pmu_ev_active(&F.e, PMU_EV_HALL_SIGNAL_INVALID) && !pmu_bat_charging(&F.b) && !F.b.no_signal);
    CHECK(pmu_ev_stop(&F.e) == PMU_STOP_PLANNED && last_value(&F.notes, PMU_EV_HALL_SIGNAL_INVALID) == 3300);
    hall_amps(0.0);
    run(300, 10);
    CHECK(!pmu_ev_active(&F.e, PMU_EV_HALL_SIGNAL_INVALID) && !pmu_ev_active(&F.e, PMU_EV_CHARGE_SENSOR_OFF));

    /* Set up without a sensor: the open input is no fault, but the warning stays. */
    CHECK(pmu_param_write(&F.p, 0x0508, 0, true, 0) == PMU_PS_OK);
    F.in.hall_mv = 0;
    F.in.charge_ma = PMU_MEAS_INVALID;
    run(500, 10);
    CHECK(!F.b.no_signal && pmu_ev_stop(&F.e) == PMU_STOP_NONE && pmu_ev_active(&F.e, PMU_EV_CHARGE_SENSOR_OFF));
    CHECK(pmu_param_write(&F.p, 0x0508, 1, true, 0) == PMU_PS_OK);
    hall_amps(0.0);
    run(300, 10);
    F.in.hall_mv = 342;                                /* zero point a little off: the average follows */
    run(5000, 10);
    CHECK(F.b.hall_avg_mv >= 341 && F.b.hall_avg_mv <= 342);
}

static void test_soc_full_count_dock(void)
{
    fx_init();
    run(20000, 100);
    CHECK(pmu_bat_soc(&F.b) == PMU_INVALID_U16 && !F.b.ref);       /* nothing known yet */
    F.in.rest_mv = 41200;                                           /* above soc_full_mv (40800) */
    run(9900, 100);
    CHECK(!F.b.ref);                                                /* filter 10 s */
    run(200, 100);
    CHECK(F.b.ref && F.b.full_count == 1 && last_value(&F.notes, PMU_EV_SOC_SET_FULL) == PMU_INVALID_U16);
    CHECK(pmu_bat_soc(&F.b) == PMU_INVALID_U16);                    /* capacity not learned: voltage stages only */
    set(0x010B, 17500);
    run(100, 100);
    CHECK(pmu_bat_soc(&F.b) == 949 || pmu_bat_soc(&F.b) == 950);

    /* Discharge 10 A for 630 s = 1750 mAh = 10 % of 17.5 Ah. Voltage still high: no second full point. */
    F.in.batt_ma = 10000;
    run(630000, 1000);
    CHECK(F.b.full_count == 1 && pmu_bat_soc(&F.b) >= 848 && pmu_bat_soc(&F.b) <= 851);

    /* Partial charge: 3 A in, 1 A load for 1 h = +2000 mAh, while voltage is high it counts, no new full point. */
    hall_amps(3.0);
    F.in.batt_ma = 1000;
    run(3600000, 1000);
    CHECK(pmu_bat_charging(&F.b) && pmu_bat_soc(&F.b) >= 960 && pmu_bat_soc(&F.b) <= 966);
    hall_amps(0.0);
    run(6000, 100);
    CHECK(!pmu_bat_charging(&F.b));
    run(11000, 100);
    CHECK(F.b.full_count == 2 && pmu_bat_soc(&F.b) == 950);         /* charge ended high: full point again */
    int32_t before = last_value(&F.notes, PMU_EV_SOC_SET_FULL);
    CHECK(before >= 960 && before <= 966);                          /* logged estimate shows the counting error */

    /* Discharge to below soc_dock_permille (20 %): GO_TO_DOCK, clears only 1 % above. */
    F.in.rest_mv = 36000;
    F.in.batt_ma = 20000;
    run(2205000, 1000);                                             /* 12250 mAh -> 950 - 700 = 250 */
    CHECK(!pmu_bat_dock(&F.b) && pmu_bat_soc(&F.b) >= 248 && pmu_bat_soc(&F.b) <= 251);
    run(180000, 1000);                                              /* 1000 mAh more -> about 193 */
    CHECK(pmu_bat_dock(&F.b) && pmu_ev_active(&F.e, PMU_EV_SOC_DOCK));
    F.in.batt_ma = 0;
    hall_amps(1.0);
    run(30000, 1000);                                               /* +8 mAh: still below 20 % + 1 % */
    CHECK(pmu_bat_dock(&F.b));
    run(600000, 1000);                                              /* +167 mAh more -> about 203..204 */
    CHECK(pmu_bat_dock(&F.b));
    run(900000, 1000);                                              /* +250 mAh more -> above 21 % */
    CHECK(!pmu_bat_dock(&F.b) && !pmu_ev_active(&F.e, PMU_EV_SOC_DOCK));
}

static void test_capacity_measurement_and_record(void)
{
    fx_init();
    F.in.rest_mv = 41500;
    run(11000, 100);
    CHECK(F.b.ref && F.b.full_count == 1);
    F.in.rest_mv = 36000;
    F.in.batt_ma = 15000;                                           /* 15 A for 3990 s = 16625 mAh */
    run(3990000, 1000);
    F.in.batt_ma = 0;
    F.in.uv_stage = 3;                                              /* undervoltage stage 3 = empty */
    run(1000, 1000);
    uint32_t expected = 16625u * 1000u / 950u;                      /* 17500 mAh */
    CHECK(F.b.capacity_measured_mah >= expected - 2 && F.b.capacity_measured_mah <= expected + 2);
    CHECK(last_value(&F.notes, PMU_EV_BATTERY_CAPACITY_MEASURED) == (int32_t)F.b.capacity_measured_mah);
    CHECK(pmu_bat_soc(&F.b) == PMU_INVALID_U16);                    /* not adopted automatically */

    /* The record survives a restart. */
    int32_t rel = pmu_bat_rel_mah(&F.b);
    uint32_t meas = F.b.capacity_measured_mah;
    pmu_battery_t b2;
    pmu_bat_init(&b2, ram(&F.bat_ram, false), 0);
    CHECK(b2.ref && pmu_bat_rel_mah(&b2) == rel && b2.capacity_measured_mah == meas && b2.full_count == 1);

    /* Owner adopts the measurement: at stage 3 the state of charge is 0 %, then it counts up while charging. */
    set(0x010B, (int64_t)meas);
    F.in.uv_stage = 2;
    run(1000, 1000);
    F.in.uv_stage = 3;
    run(1000, 1000);
    CHECK(pmu_bat_soc(&F.b) == 0);
    F.in.uv_stage = 0;
    F.in.batt_ma = 0;
    hall_amps(5.0);
    run(3600000, 1000);                                             /* 5000 mAh of 17500 = 28.6 % */
    CHECK(pmu_bat_soc(&F.b) >= 284 && pmu_bat_soc(&F.b) <= 287);

    /* A damaged newest record is skipped: the one before it is used. */
    pmu_bat_save(&F.b, true);
    uint32_t newest = F.b.next_seq - 1;
    F.bat_ram.slot[newest % CAP][9] ^= 0x55;
    pmu_bat_init(&b2, ram(&F.bat_ram, false), 0);
    CHECK(b2.next_seq == newest);                                   /* restored from newest - 1, overwrites newest */

    /* Battery current missing for more than 1 s: state of charge unknown until the next full point. */
    F.in.batt_ma = PMU_MEAS_INVALID;
    run(900, 100);
    CHECK(F.b.ref);
    run(200, 100);
    CHECK(!F.b.ref && pmu_bat_soc(&F.b) == PMU_INVALID_U16);
}

static void test_record_wear(void)
{
    /* Records are written in steps of PMU_BAT_SAVE_STEP_MAH, not every cycle. */
    fx_init();
    F.in.rest_mv = 41500;
    run(11000, 100);
    int w0 = F.bat_ram.writes;
    F.in.rest_mv = 38000;
    F.in.batt_ma = 10000;
    run(360000, 10);                                                /* 1000 mAh in 36 000 cycles */
    int w = F.bat_ram.writes - w0;
    CHECK(w >= 9 && w <= 11);
}

int main(void)
{
    test_charging_detection();
    test_station_supply();
    test_hall_invalid();
    test_switched_on();
    test_soc_full_count_dock();
    test_capacity_measurement_and_record();
    test_record_wear();
    printf("%d checks, %d failures\n", checks, failures);
    return failures ? EXIT_FAILURE : EXIT_SUCCESS;
}
