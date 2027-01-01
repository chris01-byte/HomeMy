/* Host tests: events and log, measurement conversion, threshold monitor, power lifecycle. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "pmu/events.h"
#include "pmu/led.h"
#include "pmu/lifecycle.h"
#include "pmu/measure.h"
#include "pmu/monitor.h"
#include "pmu/params.h"
#include "pmu/proto.h"

static int failures, checks;
#define CHECK(c)                                                                    \
    do {                                                                            \
        checks++;                                                                   \
        if (!(c)) { failures++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } \
    } while (0)

/* ---- fixtures --------------------------------------------------------------------------------------------- */
#define LOG_CAP 8
typedef struct { uint8_t slot[LOG_CAP][PMU_LOG_ENTRY_SIZE]; } ram_log_t;
static bool lw(void *c, uint32_t s, const uint8_t e[32]) { memcpy(((ram_log_t *)c)->slot[s], e, 32); return true; }
static bool lr(void *c, uint32_t s, uint8_t e[32]) { memcpy(e, ((ram_log_t *)c)->slot[s], 32); return true; }
static pmu_log_storage_t ram_log(ram_log_t *l)
{
    memset(l->slot, 0xFF, sizeof l->slot);          /* erased flash */
    return (pmu_log_storage_t){LOG_CAP, lw, lr, l, 0};
}
typedef struct { int n; uint16_t code; uint8_t sev; uint32_t seq; int32_t value; } note_t;
static void nt(void *c, uint16_t code, uint8_t sev, uint32_t seq, int32_t value)
{
    note_t *n = c;
    n->n++; n->code = code; n->sev = sev; n->seq = seq; n->value = value;
}
static bool no_load(void *c, uint8_t *b, size_t cap, size_t *len) { (void)c; (void)b; (void)cap; (void)len; return false; }
static void params(pmu_params_t *p) { pmu_params_init(p, (pmu_param_storage_t){no_load, NULL, NULL, NULL}, NULL, NULL); }
static uint32_t g32(const uint8_t *b) { return (uint32_t)(b[0] | b[1] << 8 | b[2] << 16 | (uint32_t)b[3] << 24); }

static pmu_meas_t normal(void)
{
    pmu_meas_t x = {.batt_mv = 40000, .batt_ma = 5000, .sys_mv = 39900, .motion_mv = 39800, .motion_ma = 2000,
                    .charge_ma = 0, .th20_dc = 350, .th21_dc = 360, .j15_dc = 300, .ina_dc = 400};
    x.rest_mv = pmu_rest_mv(x.batt_mv, x.batt_ma, 80);
    return x;
}

/* ---- events and log ---------------------------------------------------------------------------------------- */
static void test_events(void)
{
    ram_log_t l;
    note_t n = {0};
    pmu_events_t e;
    pmu_ev_init(&e, ram_log(&l), nt, &n);
    CHECK(pmu_log_newest(&e) == 0 && pmu_log_oldest(&e) == 0);

    CHECK(pmu_ev_set(&e, PMU_EV_I_STOP, true, 51000, 100));                 /* stop, cleared by acknowledgement */
    CHECK(n.n == 1 && n.code == PMU_EV_I_STOP && n.sev == PMU_SEV_STOP && n.seq == 1 && n.value == 51000);
    CHECK(!pmu_ev_set(&e, PMU_EV_I_STOP, true, 52000, 110) && n.n == 1);   /* still active: no new entry */
    CHECK(pmu_ev_acknowledge(&e, 0) == 0);                                  /* cause still present */
    pmu_ev_set(&e, PMU_EV_I_STOP, false, 0, 120);
    CHECK(pmu_ev_active(&e, PMU_EV_I_STOP) && pmu_ev_waiting_for_ack(&e));
    CHECK(pmu_ev_acknowledge(&e, PMU_EV_I_STOP) == 1 && !pmu_ev_active(&e, PMU_EV_I_STOP));

    pmu_ev_set(&e, PMU_EV_UV_WARN, true, 33000, 130);                        /* auto */
    pmu_ev_set(&e, PMU_EV_UV_WARN, false, 34000, 140);
    CHECK(!pmu_ev_active(&e, PMU_EV_UV_WARN));
    pmu_ev_set(&e, PMU_EV_UV_SHUTDOWN, true, 31000, 150);                    /* until restart */
    pmu_ev_set(&e, PMU_EV_UV_SHUTDOWN, false, 0, 160);
    CHECK(pmu_ev_active(&e, PMU_EV_UV_SHUTDOWN) && pmu_ev_acknowledge(&e, 0) == 0);
    pmu_ev_set(&e, PMU_EV_T_SENSOR_INVALID, true, 1, 170);
    CHECK(pmu_ev_count(&e, PMU_SEV_FAULT) == 2 && pmu_ev_count(&e, PMU_SEV_STOP) == 2);   /* shutdown counts too */
    CHECK(pmu_ev_set(&e, PMU_EV_CHARGING_START, true, 2000, 180) && !pmu_ev_active(&e, PMU_EV_CHARGING_START));

    /* Log entry layout with snapshot and time. */
    pmu_snapshot_t s = {.batt_mv = 41000, .batt_10ma = -250, .sys_mv = 40900, .motion_mv = 40800,
                        .motion_10ma = 120, .th20_dc = 351, .th21_dc = 352, .j15_dc = PMU_INVALID_S16,
                        .pmu_state = PMU_ST_RUN, .led_state = PMU_LC_READY};
    pmu_ev_set_snapshot(&e, &s);
    pmu_ev_set_time(&e, 1766000000000ull, 1000);
    pmu_ev_log(&e, PMU_EV_POWER_ON, 3, 3500);
    uint8_t b[32];
    uint32_t seq = pmu_log_newest(&e);
    CHECK(pmu_log_read(&e, seq, b));
    CHECK(g32(b) == seq && g32(b + 4) == 1766000002u && g32(b + 8) == 3500);
    CHECK(b[12] == 0x05 && b[13] == 0x05 && b[14] == PMU_SEV_INFO && b[15] == (PMU_ST_RUN | PMU_LC_READY << 4));
    CHECK(b[16] == (41000 & 0xFF) && b[18] == 0x06 && b[19] == 0xFF && b[30] == 0xFF && b[31] == 0x7F);

    pmu_ev_log_param(&e, 0x0301, 600, 550, 0, true, 4000);
    CHECK(pmu_log_read(&e, pmu_log_newest(&e), b));
    CHECK(b[12] == 0x01 && b[13] == 0x07 && b[16] == 0x01 && b[17] == 0x03 && g32(b + 18) == 600 && g32(b + 22) == 550);
    CHECK(n.code == PMU_EV_PARAM_CHANGED && n.value == 0x0301);

    /* Ring buffer: older entries are overwritten; numbering continues after a restart. */
    for (int i = 0; i < 10; i++) pmu_ev_log(&e, PMU_EV_POWER_ON, i, 5000u + (uint32_t)i);
    uint32_t newest = pmu_log_newest(&e);
    CHECK(newest == 17 && pmu_log_oldest(&e) == newest - LOG_CAP + 1);
    CHECK(!pmu_log_read(&e, pmu_log_oldest(&e) - 1, b) && pmu_log_read(&e, pmu_log_oldest(&e), b));
    pmu_events_t e2;
    pmu_ev_init(&e2, (pmu_log_storage_t){LOG_CAP, lw, lr, &l, 0}, NULL, NULL);
    CHECK(pmu_log_newest(&e2) == newest);
    pmu_ev_log(&e2, PMU_EV_POWER_ON, 0, 0);
    CHECK(pmu_log_newest(&e2) == newest + 1 && pmu_log_read(&e2, newest + 1, b));
}

/* ---- measurement conversion -------------------------------------------------------------------------------- */
static void test_measure(void)
{
    CHECK(pmu_bus_mv(1327, 1000000, 0) == 42003);               /* 42 V over 100 k + 100 k to 6.98 k parallel 100 k */
    CHECK(pmu_bus_mv(1327, 1010000, -100) == 42423 - 100);
    CHECK(pmu_bus_mv(PMU_MEAS_INVALID, 1000000, 0) == PMU_MEAS_INVALID);
    CHECK(pmu_bus_mv(PMU_ADC_OVERRANGE, 1000000, 0) == PMU_MEAS_INVALID);
    CHECK(pmu_imon_ma(17, 17, 9995) == 0);
    CHECK(pmu_imon_ma(17 + 150, 17, 9995) == 15007);            /* 15 A: limit of the start check */
    CHECK(pmu_imon_ma(PMU_ADC_OVERRANGE, 17, 9995) > 105000);   /* above the range: high, never "no current" */
    CHECK(pmu_hall_ma(1122 + 90, 1122, 89800) == 1002 && pmu_hall_ma(PMU_ADC_OVERRANGE, 1122, 89800) == PMU_MEAS_INVALID);
    CHECK(pmu_rest_mv(36000, 20000, 80) == 37600);
    CHECK(abs(pmu_ntc_dc(579, 3300, 47000, 10000, 3380) - 250) <= 1);         /* 10 kOhm at 47 kOhm */
    CHECK(abs(pmu_ntc_dc(268, 3300, 47000, 10000, 3380) - 500) <= 5);         /* about 4.16 kOhm */
    CHECK(abs(pmu_ntc_dc(116, 3300, 47000, 10000, 3380) - 800) <= 5);         /* about 1.71 kOhm */
    CHECK(abs(pmu_ntc_dc(100, 3300, 47000, 10000, 3977) - 750) <= 5);         /* bank sensor J15, 1.47 kOhm */
    CHECK(pmu_ntc_dc(14, 3300, 47000, 10000, 3977) > 1450);                   /* bank at 150 degC is no short */
    CHECK(pmu_ntc_dc(6, 3300, 47000, 10000, 3380) == PMU_MEAS_INVALID);       /* shorted, converter error 6 mV */
    CHECK(pmu_ntc_dc(PMU_ADC_OVERRANGE, 3300, 47000, 10000, 3380) == PMU_MEAS_INVALID);   /* open */

    pmu_delay_t d;
    pmu_delay_init(&d, 0);
    CHECK(!pmu_delay_update(&d, true, 10, 100, 50));
    CHECK(!pmu_delay_update(&d, true, 99, 100, 50) && pmu_delay_update(&d, true, 100, 100, 50));
    CHECK(pmu_delay_update(&d, false, 120, 100, 50) && !pmu_delay_update(&d, false, 150, 100, 50));
    pmu_delay_update(&d, true, 200, 100, 50);
    pmu_delay_update(&d, false, 250, 100, 50);                  /* interruption restarts the delay */
    CHECK(!pmu_delay_update(&d, true, 260, 100, 50) && !pmu_delay_update(&d, true, 349, 100, 50));
    CHECK(pmu_delay_update(&d, true, 350, 100, 50));
}

/* ---- threshold monitor ------------------------------------------------------------------------------------- */
static void run(pmu_monitor_t *m, pmu_params_t *p, pmu_meas_t *x, pmu_events_t *e, uint32_t *t, uint32_t until)
{
    for (; *t <= until; *t += 10) pmu_monitor_update(m, p, x, e, *t);
}

static void test_monitor(void)
{
    pmu_params_t p;
    params(&p);
    ram_log_t l;
    pmu_events_t e;
    pmu_monitor_t m;
    uint32_t t = 0;
    pmu_ev_init(&e, ram_log(&l), NULL, NULL);
    pmu_monitor_init(&m, 0);
    pmu_meas_t x = normal();
    run(&m, &p, &x, &e, &t, 5000);
    CHECK(m.uv_stage == 0 && m.t_stage == 0 && m.i_stage == 0 && pmu_ev_stop(&e) != PMU_STOP_NOW);
    CHECK(pmu_monitor_requests(&m) == 0 && pmu_monitor_inhibit(&m) == 0 && pmu_ev_count(&e, PMU_SEV_WARNING) == 0);

    /* Undervoltage stage 2 after its delays; the rest voltage counts, not the loaded voltage (FW-43). */
    x.batt_mv = 33200; x.batt_ma = 10000; x.rest_mv = pmu_rest_mv(x.batt_mv, x.batt_ma, 80);   /* 34.0 V */
    run(&m, &p, &x, &e, &t, t + 4900);
    CHECK(m.uv_stage == 0);                                     /* dock delay 5 s not yet over */
    run(&m, &p, &x, &e, &t, t + 200);
    CHECK(m.uv_stage == 2 && pmu_ev_active(&e, PMU_EV_UV_DOCK) && (pmu_monitor_requests(&m) & PMU_RQ_GO_TO_DOCK));
    CHECK(pmu_ev_stop(&e) != PMU_STOP_NOW && pmu_monitor_inhibit(&m) == 0);
    x.rest_mv = 32900;                                          /* stage 3 */
    run(&m, &p, &x, &e, &t, t + 5100);
    CHECK(m.uv_stage == 3 && pmu_ev_active(&e, PMU_EV_UV_SHUTDOWN) && (pmu_monitor_inhibit(&m) & 1u << PMU_INH_UNDERVOLTAGE));
    x = normal();
    run(&m, &p, &x, &e, &t, t + 11000);
    CHECK(m.uv_stage == 0 && pmu_ev_active(&e, PMU_EV_UV_SHUTDOWN) && !pmu_ev_active(&e, PMU_EV_UV_DOCK));

    /* Fast dip below 31.0 V stops after 20 ms, counted from the last sample above (10 ms cycle). */
    x.batt_mv = 30500;
    run(&m, &p, &x, &e, &t, t);
    CHECK(!m.dip);
    run(&m, &p, &x, &e, &t, t);
    CHECK(m.dip && pmu_ev_stop(&e) == PMU_STOP_NOW && pmu_ev_active(&e, PMU_EV_DIP_STOP));
    x = normal();
    run(&m, &p, &x, &e, &t, t + 100);
    CHECK(!m.dip && (pmu_monitor_requests(&m) & PMU_RQ_REDUCE_LOAD));         /* the same work would dip again */
    run(&m, &p, &x, &e, &t, t + 599000);
    CHECK(pmu_monitor_requests(&m) & PMU_RQ_REDUCE_LOAD);
    run(&m, &p, &x, &e, &t, t + 1100);
    CHECK(pmu_monitor_requests(&m) == 0);

    /* Overvoltage on the motion bus. */
    x.motion_mv = 45200;
    run(&m, &p, &x, &e, &t, t + 30);
    CHECK(m.ov_warning && m.ov_stop && pmu_ev_stop(&e) == PMU_STOP_NOW && (pmu_monitor_inhibit(&m) & 1u << PMU_INH_OVERVOLTAGE));
    x = normal();
    run(&m, &p, &x, &e, &t, t + 30);
    CHECK(!m.ov_stop && !m.ov_warning);

    /* Current: warning after 1 s, stop after 2 s; the stop needs an acknowledgement. */
    x.batt_ma = 52000;
    run(&m, &p, &x, &e, &t, t + 1050);
    CHECK(m.i_stage == 1 && pmu_ev_active(&e, PMU_EV_I_WARN));
    run(&m, &p, &x, &e, &t, t + 1000);
    CHECK(m.i_stage == 2 && pmu_ev_stop(&e) == PMU_STOP_PLANNED);
    x = normal();
    run(&m, &p, &x, &e, &t, t + 2100);
    CHECK(m.i_stage == 0 && pmu_ev_active(&e, PMU_EV_I_STOP) && pmu_ev_waiting_for_ack(&e));
    CHECK(pmu_ev_acknowledge(&e, 0) >= 1 && !pmu_ev_active(&e, PMU_EV_I_STOP));

    /* Temperature 60/70/80 degC with 5 K hysteresis and 2 s delay; the hotter sensor counts. */
    pmu_ev_init(&e, ram_log(&l), NULL, NULL);                   /* UV_SHUTDOWN from above lasts until a restart */
    pmu_monitor_init(&m, t);
    x.th21_dc = 720;
    run(&m, &p, &x, &e, &t, t + 2100);
    CHECK(m.t_stage == 2 && pmu_ev_stop(&e) == PMU_STOP_PLANNED && pmu_ev_stop(&e) != PMU_STOP_NOW);
    x.th21_dc = 660;                                            /* below 70, above 70 - 5: stays */
    run(&m, &p, &x, &e, &t, t + 2100);
    CHECK(m.t_stage == 2);
    x.th21_dc = 640;
    run(&m, &p, &x, &e, &t, t + 2100);
    CHECK(m.t_stage == 1 && pmu_ev_active(&e, PMU_EV_T_WARN) && !pmu_ev_active(&e, PMU_EV_T_STOP));
    x.th21_dc = 810;
    run(&m, &p, &x, &e, &t, t + 2100);
    CHECK(m.t_stage == 3 && pmu_ev_active(&e, PMU_EV_T_SHUTDOWN));
    x = normal();
    run(&m, &p, &x, &e, &t, t + 2100);

    /* Sensor failure and a missing INA228 reading are faults that stop motion. */
    pmu_ev_init(&e, ram_log(&l), NULL, NULL);                   /* T_SHUTDOWN from above lasts until a restart */
    pmu_monitor_init(&m, t);
    x.th20_dc = PMU_MEAS_INVALID;
    run(&m, &p, &x, &e, &t, t + 2100);
    CHECK(m.t_sensor_invalid && pmu_ev_active(&e, PMU_EV_T_SENSOR_INVALID) && pmu_ev_stop(&e) == PMU_STOP_PLANNED);
    x = normal();
    x.batt_mv = PMU_MEAS_INVALID;
    x.rest_mv = PMU_MEAS_INVALID;
    run(&m, &p, &x, &e, &t, t + 1100);
    CHECK(m.meas_invalid && pmu_ev_active(&e, PMU_EV_MEAS_INVALID) && m.uv_stage == 0);
    x = normal();
    run(&m, &p, &x, &e, &t, t + 2100);
    CHECK(!m.meas_invalid && !m.t_sensor_invalid && !pmu_ev_active(&e, PMU_EV_MEAS_INVALID));

    /* A dead divider reads 0 V: found by comparing with the battery voltage, while current flows. */
    x.sys_mv = 0;
    run(&m, &p, &x, &e, &t, t + 900);
    CHECK(!m.meas_invalid);
    run(&m, &p, &x, &e, &t, t + 200);
    CHECK(m.meas_invalid && pmu_ev_stop(&e) == PMU_STOP_PLANNED);
    x = normal();
    x.sys_mv = 45500;                                           /* braking lifts the bus above the battery: normal */
    run(&m, &p, &x, &e, &t, t + 1100);
    CHECK(!m.meas_invalid);
    x = normal();
    x.sys_mv = 200; x.batt_ma = 3;                              /* main switch open (bench supply at J11): no fault */
    run(&m, &p, &x, &e, &t, t + 2100);
    CHECK(!m.meas_invalid && pmu_main_open(&x));
    x.batt_ma = PMU_MEAS_INVALID;
    CHECK(!pmu_main_open(&x));

    /* A sensor far below the INA228 chip temperature has lost contact with the board or its wire is damaged. */
    x = normal();
    x.th21_dc = 40;                                             /* 4 degC against 40 degC */
    run(&m, &p, &x, &e, &t, t + 2100);
    CHECK(m.t_sensor_invalid);

    /* Main switch much warmer than the motion switch: it is not fully on. */
    x = normal();
    run(&m, &p, &x, &e, &t, t + 2100);
    x.th20_dc = 430;
    run(&m, &p, &x, &e, &t, t + 2100);                          /* 7 K: normal */
    CHECK(!pmu_ev_active(&e, PMU_EV_MAIN_SWITCH_HOT));
    x.th20_dc = 450;
    run(&m, &p, &x, &e, &t, t + 2100);
    CHECK(pmu_ev_active(&e, PMU_EV_MAIN_SWITCH_HOT) && pmu_ev_stop(&e) == PMU_STOP_PLANNED);

    /* A short gap of the battery values does not restart a running delay. */
    x = normal();
    run(&m, &p, &x, &e, &t, t + 2100);
    CHECK(!m.t_sensor_invalid && m.i_stage == 0);
    uint32_t t0 = t;
    for (; m.i_stage < 2 && t < t0 + 5000; t += 10) {
        x.batt_ma = (t / 10) % 20 < 3 ? PMU_MEAS_INVALID : 52000;
        pmu_monitor_update(&m, &p, &x, &e, t);
    }
    CHECK(m.i_stage == 2 && t - t0 <= 2100);
}

/* Battery current around a mean, for 60 s. Returns the time of the planned stop, 0 if there was none. */
static uint32_t mean_current(double (*ma)(uint32_t t), uint8_t *stop)
{
    pmu_params_t p;
    ram_log_t l;
    pmu_events_t e;
    pmu_monitor_t m;
    pmu_meas_t x = normal();
    params(&p);
    pmu_ev_init(&e, ram_log(&l), NULL, NULL);
    pmu_monitor_init(&m, 0);
    for (uint32_t t = 10; t <= 60000; t += 10) {
        x.batt_ma = (int32_t)ma(t);
        if (x.batt_ma == 0) x.batt_ma = PMU_MEAS_INVALID;
        pmu_monitor_update(&m, &p, &x, &e, t);
        *stop = pmu_ev_stop(&e);
        if (*stop) return t;
    }
    return 0;
}
static double saw_tooth(uint32_t t, double mean, double amp) { return mean + amp * ((t % 700) / 350.0 - 1.0); }
static double c_52(uint32_t t) { return saw_tooth(t, 52000, 3000); }
static double c_58(uint32_t t) { return saw_tooth(t, 58000, 9000); }
static double c_gap(uint32_t t) { return t % 900 < 50 ? 20000 : 60000; }
static double c_miss(uint32_t t) { return t % 900 < 50 ? 0 : t % 900 < 100 ? 40000 : 58000; }     /* 0: no reading */
static double c_49(uint32_t t) { return saw_tooth(t, 49000, 12000); }
static double c_flat(uint32_t t) { (void)t; return 51000; }

static void test_mean_current(void)
{
    static const struct { double (*ma)(uint32_t); uint8_t kind; uint32_t from, to; } CASES[] = {
        {c_52, PMU_STOP_PLANNED, 8000, 20000}, {c_58, PMU_STOP_PLANNED, 6000, 12000}, {c_gap, PMU_STOP_PLANNED, 6000, 12000},
        {c_miss, PMU_STOP_PLANNED, 6000, 14000}, {c_49, PMU_STOP_NONE, 0, 0}, {c_flat, PMU_STOP_PLANNED, 2000, 2020}};
    for (size_t i = 0; i < sizeof CASES / sizeof CASES[0]; i++) {
        uint8_t stop;
        uint32_t t = mean_current(CASES[i].ma, &stop);
        CHECK(stop == CASES[i].kind && t >= CASES[i].from && t <= CASES[i].to);
    }

    /* The stop waits for a person, who can acknowledge once the mean is below the warning. */
    pmu_params_t p;
    ram_log_t l;
    pmu_events_t e;
    pmu_monitor_t m;
    pmu_meas_t x = normal();
    uint32_t t = 0;
    params(&p);
    pmu_ev_init(&e, ram_log(&l), NULL, NULL);
    pmu_monitor_init(&m, 0);
    for (; !pmu_ev_active(&e, PMU_EV_I_MEAN_STOP) && t < 60000; t += 10) {
        x.batt_ma = (int32_t)c_gap(t + 10);
        pmu_monitor_update(&m, &p, &x, &e, t);
    }
    CHECK(m.i_stage == 2 && pmu_ev_active(&e, PMU_EV_I_WARN) && (pmu_monitor_requests(&m) & PMU_RQ_REDUCE_LOAD));
    CHECK(pmu_ev_acknowledge(&e, 0) == 0);
    x = normal();
    run(&m, &p, &x, &e, &t, t + 1000);
    CHECK(m.i_stage == 0 && !pmu_ev_active(&e, PMU_EV_I_WARN) && pmu_ev_waiting_for_ack(&e));
    CHECK(pmu_ev_acknowledge(&e, 0) == 1 && pmu_ev_stop(&e) == PMU_STOP_NONE);
}

/* ---- power lifecycle ---------------------------------------------------------------------------------------- */
static void lc_run(pmu_lifecycle_t *lc, pmu_lc_input_t *in, pmu_params_t *p, pmu_events_t *e, uint32_t *t,
                   uint32_t until)
{
    for (; *t <= until; *t += 10) {
        pmu_lc_update(lc, in, p, e, *t);
        in->button_short = in->cmd_shutdown = in->cmd_poweroff_ready = false;   /* edges last one update */
    }
}

static void test_lifecycle(void)
{
    pmu_params_t p;
    ram_log_t l;
    note_t n = {0};
    pmu_events_t e;
    pmu_lifecycle_t lc;
    uint32_t t = 0;
    params(&p);

    /* Linux never reports: BOOTING, after 120 s FAULT; the button then switches off without waiting long. */
    pmu_ev_init(&e, ram_log(&l), nt, &n);
    pmu_lc_init(&lc, 0);
    pmu_lc_input_t in = {.motion_locked = true};
    CHECK(lc.out.main_hold && lc.out.led_state == PMU_LC_BOOTING);
    lc_run(&lc, &in, &p, &e, &t, 119990);
    CHECK(lc.out.led_state == PMU_LC_BOOTING && lc.out.pmu_state == PMU_ST_WAIT_LINUX);
    lc_run(&lc, &in, &p, &e, &t, 120000);
    CHECK(lc.out.led_state == PMU_LC_FAULT && lc.out.pmu_state == PMU_ST_FAULT);
    in.button_short = true;
    lc_run(&lc, &in, &p, &e, &t, t);
    CHECK(lc.out.shutdown_pending && lc.out.stop_planned && lc.out.led_state == PMU_LC_SHUTTING_DOWN && lc.out.main_hold);
    lc_run(&lc, &in, &p, &e, &t, t + 10000);
    CHECK(lc.out.released && !lc.out.main_hold && n.code == PMU_EV_POWER_OFF && n.value == PMU_EV_BUTTON_SHUTDOWN);

    /* Normal run: LED follows Linux; heartbeat loss shows FAULT; a controlled shutdown with POWEROFF_READY. */
    t = 0;
    pmu_ev_init(&e, ram_log(&l), nt, &n);
    pmu_lc_init(&lc, 0);
    in = (pmu_lc_input_t){.hb_valid = true, .linux_state = PMU_LC_SELF_TEST, .motion_locked = true};
    lc_run(&lc, &in, &p, &e, &t, 1000);
    CHECK(lc.out.led_state == PMU_LC_SELF_TEST && lc.out.pmu_state == PMU_ST_RUN);
    in.linux_state = PMU_LC_READY;
    lc_run(&lc, &in, &p, &e, &t, 2000);
    CHECK(lc.out.led_state == PMU_LC_READY);
    in.hb_valid = false;
    lc_run(&lc, &in, &p, &e, &t, 2100);
    CHECK(lc.out.led_state == PMU_LC_FAULT && pmu_ev_active(&e, PMU_EV_HEARTBEAT_LOST));
    in.hb_valid = true;
    lc_run(&lc, &in, &p, &e, &t, 2200);
    CHECK(lc.out.led_state == PMU_LC_READY && !pmu_ev_active(&e, PMU_EV_HEARTBEAT_LOST));
    in.cmd_shutdown = true;
    lc_run(&lc, &in, &p, &e, &t, 3000);
    CHECK(lc.out.shutdown_pending && !lc.out.released);
    in.cmd_poweroff_ready = true;
    lc_run(&lc, &in, &p, &e, &t, 3000 + 9900);
    CHECK(!lc.out.released);
    lc_run(&lc, &in, &p, &e, &t, 3000 + 10100);
    CHECK(lc.out.released && !lc.out.main_hold);

    /* Linux stops answering during shutdown: the hold is released after 100 s (SHUTDOWN_TIMEOUT). */
    t = 0;
    pmu_ev_init(&e, ram_log(&l), nt, &n);
    pmu_lc_init(&lc, 0);
    in = (pmu_lc_input_t){.hb_valid = true, .linux_state = PMU_LC_OPERATING, .motion_locked = false};
    lc_run(&lc, &in, &p, &e, &t, 1000);
    pmu_ev_set(&e, PMU_EV_T_SHUTDOWN, true, 810, t);
    lc_run(&lc, &in, &p, &e, &t, 1100);
    CHECK(lc.out.shutdown_pending && lc.shutdown_cause == PMU_EV_T_SHUTDOWN);
    in.hb_valid = false;
    lc_run(&lc, &in, &p, &e, &t, 1100 + 99900);
    CHECK(!lc.out.released);
    lc_run(&lc, &in, &p, &e, &t, 1100 + 100100);
    CHECK(lc.out.released);

    /* Button while the computer is still booting: the wish is kept, nobody is cut off after 10 s. The first heartbeat
     * after 85 s gets the full time again. */
    t = 0;
    pmu_ev_init(&e, ram_log(&l), nt, &n);
    pmu_lc_init(&lc, 0);
    in = (pmu_lc_input_t){.motion_locked = true};
    lc_run(&lc, &in, &p, &e, &t, 20000);
    in.button_short = true;
    lc_run(&lc, &in, &p, &e, &t, 20000 + 85000);
    CHECK(lc.out.shutdown_pending && !lc.out.released);
    in.hb_valid = true;
    in.linux_state = PMU_LC_READY;
    lc_run(&lc, &in, &p, &e, &t, 20000 + 120000);
    CHECK(!lc.out.released);
    in.cmd_poweroff_ready = true;
    lc_run(&lc, &in, &p, &e, &t, t + 10100);
    CHECK(lc.out.released && n.value == PMU_EV_BUTTON_SHUTDOWN);

    /* Without any answer the hold is released after 100 s; an empty battery does not wait that long. */
    t = 0;
    pmu_lc_init(&lc, 0);
    in = (pmu_lc_input_t){.motion_locked = true, .button_short = true};
    lc_run(&lc, &in, &p, &e, &t, 99900);
    CHECK(!lc.out.released);
    lc_run(&lc, &in, &p, &e, &t, 100100);
    CHECK(lc.out.released);
    t = 0;
    pmu_ev_init(&e, ram_log(&l), nt, &n);
    pmu_lc_init(&lc, 0);
    in = (pmu_lc_input_t){.motion_locked = true};
    pmu_ev_set(&e, PMU_EV_UV_SHUTDOWN, true, 31000, t);
    lc_run(&lc, &in, &p, &e, &t, 10100);
    CHECK(lc.out.released);

    /* Idle power-off: off by default, after the set time when switched on (owner decision 2026-12-18). */
    t = 0;
    pmu_ev_init(&e, ram_log(&l), nt, &n);
    pmu_lc_init(&lc, 0);
    in = (pmu_lc_input_t){.hb_valid = true, .linux_state = PMU_LC_READY, .motion_locked = true};
    lc_run(&lc, &in, &p, &e, &t, 3 * 60000);
    CHECK(!lc.out.shutdown_pending);
    CHECK(pmu_param_write(&p, 0x040B, 2, true, 0) == PMU_PS_OK);
    lc_run(&lc, &in, &p, &e, &t, t + 2 * 60000 - 100);
    CHECK(!lc.out.shutdown_pending);
    in.linux_state = PMU_LC_OPERATING;                          /* activity restarts the idle time */
    lc_run(&lc, &in, &p, &e, &t, t + 1000);
    in.linux_state = PMU_LC_READY;
    lc_run(&lc, &in, &p, &e, &t, t + 2 * 60000 - 100);
    CHECK(!lc.out.shutdown_pending);
    lc_run(&lc, &in, &p, &e, &t, t + 200);
    CHECK(lc.out.shutdown_pending && pmu_ev_active(&e, PMU_EV_IDLE_POWEROFF));

    /* Neither at the charging station nor during an update. */
    for (int k = 0; k < 2; k++) {
        t = 0;
        pmu_ev_init(&e, ram_log(&l), nt, &n);
        pmu_lc_init(&lc, 0);
        in = (pmu_lc_input_t){.hb_valid = true, .linux_state = PMU_LC_READY, .motion_locked = true, .at_station = k == 0,
                              .update_running = k == 1};
        lc_run(&lc, &in, &p, &e, &t, 5 * 60000);
        CHECK(!lc.out.shutdown_pending);
        in.at_station = in.update_running = false;
        lc_run(&lc, &in, &p, &e, &t, t + 2 * 60000 - 100);
        CHECK(!lc.out.shutdown_pending);
        lc_run(&lc, &in, &p, &e, &t, t + 200);
        CHECK(lc.out.shutdown_pending);
    }
}

/* Flash erases whole sectors (here 4 entries): when the ring wraps, the oldest entries go with their sector. */
static ram_log_t sector_ram;
static bool sector_write(void *c, uint32_t s, const uint8_t e[32])
{
    ram_log_t *l = c;
    if (s % 4 == 0) memset(l->slot[s], 0xFF, 4 * 32u);
    memcpy(l->slot[s], e, 32);
    return true;
}
static void test_log_sector_erase(void)
{
    pmu_events_t e;
    note_t n = {0};
    memset(sector_ram.slot, 0xFF, sizeof sector_ram.slot);
    pmu_ev_init(&e, (pmu_log_storage_t){LOG_CAP, sector_write, lr, &sector_ram, 0}, nt, &n);
    for (int i = 0; i < 12; i++) pmu_ev_log(&e, PMU_EV_POWER_ON, i, (uint32_t)i);
    uint8_t entry[32];
    /* Slots 5-7 were erased with sector 4-7 when entry 12 went into slot 4: 5, 6 and 7 are gone. */
    CHECK(pmu_log_newest(&e) == 12 && pmu_log_oldest(&e) == 8);
    CHECK(pmu_log_read(&e, 8, entry) && !pmu_log_read(&e, 7, entry) && !pmu_log_read(&e, 4, entry));
    pmu_events_t again;                                   /* after a restart the same */
    pmu_ev_init(&again, (pmu_log_storage_t){LOG_CAP, sector_write, lr, &sector_ram, 0}, nt, &n);
    CHECK(pmu_log_newest(&again) == 12 && pmu_log_oldest(&again) == 8);
}

/* NOR flash as on the ESP32: erasing a sector sets all bits, writing only clears them. When the supply fails meanwhile, any
 * of the bits stay set: the number of a half-written entry then reads far too high. */
static struct { uint8_t m[2048][32]; uint32_t cap, sector, rnd; bool cut; int damaged; } nor;
static uint32_t rnd(void) { return (nor.rnd = nor.rnd * 1664525u + 1013904223u) >> 8; }
static uint8_t some_bits(uint32_t kind) { return kind == 0 ? 0xFF : (uint8_t)(kind == 1 ? rnd() & rnd() : rnd()); }
static bool nor_write(void *c, uint32_t s, const uint8_t e[32])
{
    (void)c;
    uint32_t kind = nor.cut ? rnd() % 4 : 4, done = nor.cut ? rnd() % 33 : 32;      /* bytes that were written in time */
    if (s % nor.sector == 0) {
        for (uint32_t i = 0; i < nor.sector * 32; i++) nor.m[s + i / 32][i % 32] |= nor.cut && kind == 3 ? some_bits(2) : 0xFF;
        if (nor.cut && kind == 3) return false;                                       /* cut while erasing */
    }
    for (uint32_t i = 0; i < 32; i++) {
        if (nor.m[s][i] != 0xFF) nor.damaged++;                                       /* writes over an entry: both are lost */
        nor.m[s][i] &= (uint8_t)(e[i] | (i < done ? 0 : some_bits(kind)));
    }
    return true;
}
static bool nor_read(void *c, uint32_t s, uint8_t e[32]) { (void)c; memcpy(e, nor.m[s], 32); return true; }

static void power_cuts(uint32_t cap, uint32_t sector, int cuts, uint32_t before)
{
    static uint32_t value[1u << 20];                                                  /* what each complete entry says */
    pmu_events_t e;
    pmu_log_storage_t log = {cap, nor_write, nor_read, NULL, sector};
    memset(nor.m, 0xFF, sizeof nor.m);
    memset(value, 0, sizeof value);
    nor.cap = cap; nor.sector = sector; nor.rnd = cap + before; nor.cut = false; nor.damaged = 0;
    pmu_ev_init(&e, log, NULL, NULL);
    for (uint32_t i = 0; i < before; i++) { pmu_ev_log(&e, PMU_EV_POWER_ON, (int32_t)i, i + 1); value[pmu_log_newest(&e)] = i + 1; }
    int backwards = 0, jumps = 0, lost = 0, wrong = 0;
    uint8_t b[32];
    for (int k = 0; k < cuts; k++) {
        for (uint32_t i = rnd() % 5 == 0 ? 0 : rnd() % 20; i > 0; i--) {
            uint32_t v = rnd() | 1u;
            pmu_ev_log(&e, PMU_EV_POWER_ON, 0, v);
            value[pmu_log_newest(&e)] = v;
        }
        uint32_t last = pmu_log_newest(&e);                                           /* the last complete one */
        nor.cut = true;
        pmu_ev_log(&e, PMU_EV_POWER_ON, 0, 0x55u);
        nor.cut = false;
        pmu_ev_init(&e, log, NULL, NULL);                                             /* the supply is back */
        uint32_t newest = pmu_log_newest(&e);
        backwards += newest < last;
        jumps += newest > last + 2 * sector;
        uint32_t keep = cap - 2 * sector;                                             /* one sector is erased, one in use */
        for (uint32_t n = last > keep ? last - keep + 1 : 1; n <= last; n++) {
            if (!value[n]) continue;
            if (!pmu_log_read(&e, n, b)) lost++;
            else wrong += g32(b + 8) != value[n];
        }
        if (newest + 40 >= sizeof value / sizeof value[0]) break;
    }
    CHECK(backwards == 0);
    CHECK(jumps == 0);
    CHECK(lost == 0);
    CHECK(wrong == 0);
    CHECK(nor.damaged == 0);
    if (backwards || jumps || lost || wrong || nor.damaged)
        printf("  ring %u/%u after %u: backwards %d, jumps %d, lost %d, wrong %d, damaged %d\n", (unsigned)cap, (unsigned)sector,
               (unsigned)before, backwards, jumps, lost, wrong, nor.damaged);
}
static void test_log_power_cut(void)
{
    int far = 0;                                                                      /* the very first entry of all */
    for (uint32_t i = 0; i < 400; i++) {
        pmu_events_t e;
        pmu_log_storage_t log = {64, nor_write, nor_read, NULL, 16};
        memset(nor.m, 0xFF, sizeof nor.m);
        nor.cap = 64; nor.sector = 16; nor.rnd = i;
        pmu_ev_init(&e, log, NULL, NULL);
        nor.cut = true;
        pmu_ev_log(&e, PMU_EV_POWER_ON, 0, 0x55u);
        nor.cut = false;
        pmu_ev_init(&e, log, NULL, NULL);
        far += pmu_log_newest(&e) > 2;
    }
    CHECK(far == 0);
    power_cuts(64, 16, 6000, 0);                                                      /* from the first entry on */
    power_cuts(64, 16, 6000, 64 * 5 - 1);                                             /* at the seam of the ring */
    power_cuts(2048, 128, 700, 0);                                                    /* the size on the ESP32 */
    power_cuts(2048, 128, 700, 5000);
}

static void test_led(void)
{
    CHECK(pmu_led_dim(60, 40) == 40);          /* start values stay as they are */
    CHECK(pmu_led_dim(8, 100) == 100 && pmu_led_dim(0, 100) == 100);
    CHECK(pmu_led_dim(60, 100) == 43 && pmu_led_dim(300, 100) == 6);
    bool below = true, dimmed = true;
    for (uint32_t n = 1; n <= 300; n++)
        for (uint32_t pct = 5; pct <= 100; pct++) {
            uint32_t d = pmu_led_dim(n, (uint8_t)pct);
            below = below && n * PMU_LED_DARK_MA + n * PMU_LED_FULL_MA * d / 100 <= PMU_LED_MAX_MA;
            dimmed = dimmed && d <= pct && d >= 5;                    /* never brighter than set, never dark */
        }
    CHECK(below && dimmed);
}

int main(void)
{
    test_events();
    test_led();
    test_log_sector_erase();
    test_log_power_cut();
    test_measure();
    test_monitor();
    test_mean_current();
    test_lifecycle();
    printf("%d checks, %d failures\n", checks, failures);
    return failures ? EXIT_FAILURE : EXIT_SUCCESS;
}
