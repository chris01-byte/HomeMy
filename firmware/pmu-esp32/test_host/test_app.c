/* Scenario tests of the whole application against a small model of the A3 board and of Linux on CAN. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "pmu/app.h"

static int failures, checks;
#define CHECK(c)                                                                    \
    do {                                                                            \
        checks++;                                                                   \
        if (!(c)) { failures++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } \
    } while (0)

/* ---- CAN capture ------------------------------------------------------------------------------------------ */
typedef struct { uint8_t last[0x40][8]; int count[0x40]; uint16_t events[256]; int n_events; } bus_t;
static void on_send(void *ctx, uint16_t id, const uint8_t d[8])
{
    bus_t *b = ctx;
    if (id < 0x300 || id > 0x33F) return;
    memcpy(b->last[id - 0x300], d, 8);
    b->count[id - 0x300]++;
    if (id == PMU_ID_EVENT && b->n_events < 256) b->events[b->n_events++] = (uint16_t)(d[0] | d[1] << 8);
}
static bool saw(const bus_t *b, uint16_t code)
{
    for (int i = 0; i < b->n_events; i++) if (b->events[i] == code) return true;
    return false;
}

/* ---- board model -------------------------------------------------------------------------------------------- */
typedef struct {
    double batt_v, bus_v, motion_a, charge_a, hall_zero_v;
    bool armed, prev_reset, permit, chopper_works, switch_stuck, fault_line_ok, hall_off;
    uint32_t bus_up_ms;                       /* time the bus has been above 20 V */
} board_t;

static int32_t ntc_adc(double t_c)
{
    double r = 10000.0 * exp(3380.0 * (1.0 / (t_c + 273.15) - 1.0 / 298.15));
    return (int32_t)lround(3300.0 * r / (r + 10000.0));
}

static void board_step(board_t *b, const pmu_pins_t *o, uint32_t dt)
{
    bool clear_ok = b->permit && b->fault_line_ok && o->main_hold;
    if (!clear_ok) b->armed = false;
    if (o->motion_reset && !b->prev_reset && clear_ok) b->armed = true;     /* U27: rising edge, D = 1 */
    b->prev_reset = o->motion_reset;
    bool gate = (o->motion_request && b->armed) || b->switch_stuck;
    if (gate) b->bus_v += (b->batt_v - b->bus_v) * fmin(1.0, dt / 15.0);   /* ramp of some ten ms */
    else b->bus_v -= fmin(b->bus_v, 0.02 * dt);                            /* drives draw the bus down */
    b->bus_up_ms = b->bus_v > 20.0 ? b->bus_up_ms + dt : 0;
}

static pmu_raw_t board_raw(const board_t *b)
{
    bool ready = b->chopper_works && b->bus_up_ms >= 50;
    pmu_raw_t r = {.ina_mv = (int32_t)lround(b->batt_v * 1000), .ina_ma = 3000 + (int32_t)lround(b->motion_a * 1000),
                   .ina_dc = 400, .adc_sys_mv = (int32_t)lround(b->batt_v * 1000 / 23.0),
                   .adc_motion_mv = (int32_t)lround(b->bus_v * 1000 / 23.0),
                   .adc_imon_mv = (int32_t)lround(b->motion_a * 10.465),
                   .adc_hall_mv = b->hall_off ? 0 : (int32_t)lround((1.65 + b->hall_zero_v + 0.132 * b->charge_a) * 1000),
                   .adc_th20_mv = ntc_adc(35), .adc_th21_mv = ntc_adc(36), .adc_j15_mv = ntc_adc(30),
                   .inputs = PMU_IN_IDLE};
    if (b->armed) r.inputs |= PMU_IN_MOTION_ARMED;
    if (!b->permit) r.inputs &= (uint16_t)~PMU_IN_PERMIT;
    if (ready) r.inputs &= (uint16_t)~PMU_IN_CHOP_READY_N;
    return r;
}

/* ---- simulated Linux ----------------------------------------------------------------------------------------- */
typedef struct { bool alive; uint8_t state, flags, counter, seq; uint32_t next_hb; } linux_t;

typedef struct {
    pmu_app_t app;
    board_t board;
    linux_t lx;
    bus_t bus;
    pmu_pins_t pins;
    uint32_t t;
    uint8_t flash[PMU_PARAM_BLOB_MAX];
    uint8_t log[64][PMU_LOG_ENTRY_SIZE];
    uint8_t trend[64][PMU_TREND_ENTRY_SIZE];
    uint8_t bat[16][PMU_BAT_ENTRY_SIZE];
} world_t;

static world_t W;
static bool st_load(void *c, uint8_t *b, size_t cap, size_t *len) { (void)c; (void)b; (void)cap; (void)len; return false; }
static bool st_save(void *c, const uint8_t *b, size_t len) { (void)c; memcpy(W.flash, b, len); return true; }
static bool lg_w(void *c, uint32_t s, const uint8_t e[32]) { (void)c; memcpy(W.log[s], e, 32); return true; }
static bool lg_r(void *c, uint32_t s, uint8_t e[32]) { (void)c; memcpy(e, W.log[s], 32); return true; }
static bool tr_w(void *c, uint32_t s, const uint8_t e[32]) { (void)c; memcpy(W.trend[s], e, 32); return true; }
static bool tr_r(void *c, uint32_t s, uint8_t e[32]) { (void)c; memcpy(e, W.trend[s], 32); return true; }
static bool bt_w(void *c, uint32_t s, const uint8_t e[32]) { (void)c; memcpy(W.bat[s], e, 32); return true; }
static bool bt_r(void *c, uint32_t s, uint8_t e[32]) { (void)c; memcpy(e, W.bat[s], 32); return true; }

static void world_init(void)
{
    memset(&W, 0, sizeof W);
    memset(W.log, 0xFF, sizeof W.log);
    memset(W.trend, 0xFF, sizeof W.trend);
    memset(W.bat, 0xFF, sizeof W.bat);
    W.board = (board_t){.batt_v = 40.0, .permit = true, .chopper_works = true, .fault_line_ok = true};
    W.lx = (linux_t){.alive = true, .state = PMU_LC_READY};
    pmu_app_init(&W.app, (pmu_param_storage_t){st_load, st_save, NULL}, (pmu_log_storage_t){64, lg_w, lg_r, NULL},
                 (pmu_log_storage_t){64, tr_w, tr_r, NULL}, (pmu_log_storage_t){16, bt_w, bt_r, NULL}, on_send, &W.bus,
                 0x000100, 0);
    pmu_raw_t r = board_raw(&W.board);
    pmu_app_step(&W.app, &r, 0, &W.pins);
    /* Commissioning: a new PMU keeps motion locked until a parameter set has been saved once (FW-04). */
    CHECK(W.app.inhibit & 1u << PMU_INH_PARAM_SET);
    uint8_t save[8] = {PMU_POP_SAVE_ALL << 4 | 15, 0, 0, 0, 0, 0, 0, 0};
    pmu_app_can_rx(&W.app, PMU_ID_PARAM_REQUEST, 8, save, 0);
    pmu_app_step(&W.app, &r, 0, &W.pins);
    CHECK(!(W.app.inhibit & 1u << PMU_INH_PARAM_SET));
}

static void tx(uint16_t id, const uint8_t d[8]) { pmu_app_can_rx(&W.app, id, 8, d, W.t); }

static void run_ms(uint32_t ms)
{
    for (uint32_t end = W.t + ms; W.t < end;) {
        W.t += 10;
        if (W.lx.alive && W.t >= W.lx.next_hb) {
            uint8_t hb[8] = {W.lx.counter++, W.lx.state, W.lx.flags, 0, 0, 0, 0, 0};
            tx(PMU_ID_HEARTBEAT, hb);
            W.lx.next_hb = W.t + 100;
        }
        pmu_raw_t r = board_raw(&W.board);
        pmu_app_step(&W.app, &r, W.t, &W.pins);
        board_step(&W.board, &W.pins, 10);
    }
}

static const uint8_t *command(uint8_t cmd, uint8_t a0, uint8_t a1)
{
    uint8_t d[8] = {cmd, ++W.lx.seq, a0, a1, 0, 0, 0, 0};
    tx(PMU_ID_COMMAND, d);
    return W.bus.last[PMU_ID_COMMAND_REPLY - 0x300];
}
static const uint8_t *status(void) { return W.bus.last[PMU_ID_STATUS - 0x300]; }
static uint16_t inhibit(void) { return (uint16_t)(status()[4] | status()[5] << 8); }

/* ---- scenarios ------------------------------------------------------------------------------------------------ */
static void test_start_enable_planned_stop(void)
{
    world_init();
    W.lx.alive = false;
    run_ms(300);
    const uint8_t *r = command(PMU_CMD_MOTION_ENABLE, 0, 0);
    CHECK(r[2] == PMU_CR_REJECTED && r[3] == PMU_INH_NO_HEARTBEAT + 1);
    CHECK(W.pins.main_hold && !W.pins.wdi_enable && W.pins.led_state == PMU_LC_BOOTING);

    W.lx.alive = true;
    run_ms(600);
    CHECK(W.pins.led_state == PMU_LC_READY && W.pins.wdi_enable && inhibit() == 0);
    r = command(PMU_CMD_MOTION_ENABLE, 0, 0);
    CHECK(r[2] == PMU_CR_ACCEPTED);
    run_ms(200);
    CHECK(status()[2] == PMU_MS_ENABLED && W.pins.motion_request && W.board.armed);
    run_ms(500);                                               /* chopper reports ready after the ramp */
    CHECK(status()[2] == PMU_MS_ENABLED && !saw(&W.bus, PMU_EV_CHOP_NOT_READY));

    r = command(PMU_CMD_MOTION_STOP_PLANNED, 0, 0);
    run_ms(50);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && (status()[3] & PMU_RQ_PARK_ARMS) && W.pins.motion_request);
    W.lx.flags = PMU_HB_ARMS_PARKED;
    run_ms(200);
    CHECK(status()[2] == PMU_MS_LOCKED && !W.pins.motion_request && saw(&W.bus, PMU_EV_MOTION_STOPPED_PLANNED));
    run_ms(5000);                                              /* switch test after the stop passes */
    CHECK(!saw(&W.bus, PMU_EV_MOTION_SWITCH_DEFECT) && W.board.bus_v < 37.0);
}

static void test_heartbeat_and_permit_loss(void)
{
    world_init();
    run_ms(700);
    command(PMU_CMD_MOTION_ENABLE, 0, 0);
    run_ms(300);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.lx.alive = false;                                        /* Linux stops; last heartbeat up to 100 ms ago */
    run_ms(350);
    CHECK(W.pins.motion_request);
    run_ms(200);
    CHECK(!W.pins.motion_request && status()[2] == PMU_MS_LOCKED && saw(&W.bus, PMU_EV_HEARTBEAT_LOST));
    CHECK(!W.pins.wdi_enable && W.pins.led_state == PMU_LC_FAULT);
    W.lx.alive = true;
    run_ms(6000);
    CHECK(W.pins.led_state == PMU_LC_READY);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
    run_ms(300);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.board.permit = false;                                    /* emergency-stop loop J22 opens */
    run_ms(20);
    CHECK(!W.pins.motion_request && saw(&W.bus, PMU_EV_PERMIT_LOOP_OPEN) && (inhibit() & 1u << PMU_INH_PERMIT_LOOP));
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);
}

static void test_chopper_missing(void)
{
    /* FW-74: without the chopper ready signal motion never reaches ENABLED and the gate closes at once. */
    world_init();
    W.board.chopper_works = false;
    run_ms(700);
    command(PMU_CMD_MOTION_ENABLE, 0, 0);
    bool seen_enabled = false;
    for (int i = 0; i < 50; i++) {
        run_ms(10);
        if (status()[2] == PMU_MS_ENABLED) seen_enabled = true;
    }
    CHECK(!seen_enabled && saw(&W.bus, PMU_EV_CHOP_NOT_READY));
    CHECK(status()[2] == PMU_MS_LOCKED && !W.pins.motion_request && !(status()[3] & PMU_RQ_PARK_ARMS));

    /* Ready signal lost during operation: planned stop (arms laid down), E13. */
    W.board.chopper_works = true;
    run_ms(100);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
    run_ms(200);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.board.chopper_works = false;
    run_ms(250);
    CHECK(status()[2] == PMU_MS_ENABLED);                      /* filtered by chop_ready_wait_ms */
    run_ms(100);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && W.pins.motion_request);
    W.lx.flags = PMU_HB_ARMS_PARKED;                           /* reaches the PMU with the next heartbeat */
    run_ms(150);
    CHECK(status()[2] == PMU_MS_LOCKED && !W.pins.motion_request);
}

static void test_idle_current_and_ack(void)
{
    world_init();
    run_ms(700);
    command(PMU_CMD_MOTION_ENABLE, 0, 0);
    run_ms(300);
    W.lx.flags = PMU_HB_MOTION_IDLE;
    W.board.motion_a = 15.0;                                   /* 15 A although Linux reports standstill */
    run_ms(1900);
    CHECK(W.pins.motion_request);
    run_ms(300);
    CHECK(!W.pins.motion_request && saw(&W.bus, PMU_EV_IDLE_CURRENT));
    CHECK(inhibit() & 1u << PMU_INH_FAULT_ACK && inhibit() & 1u << PMU_INH_FAULT_ACTIVE);
    CHECK(W.pins.led_state == PMU_LC_FAULT);
    W.board.motion_a = 0;
    const uint8_t *r = command(PMU_CMD_FAULT_ACKNOWLEDGE, 0, 0);
    CHECK(r[2] == PMU_CR_DONE && r[4] >= 1);
    uint8_t again[8] = {PMU_CMD_FAULT_ACKNOWLEDGE, W.lx.seq, 0, 0, 0, 0, 0, 0};
    int replies = W.bus.count[PMU_ID_COMMAND_REPLY - 0x300];
    tx(PMU_ID_COMMAND, again);                                 /* repeated frame: same reply, not executed */
    CHECK(W.bus.count[PMU_ID_COMMAND_REPLY - 0x300] == replies + 1 && W.bus.last[4][4] == r[4]);
    run_ms(100);
    CHECK(inhibit() == 0 && W.pins.led_state == PMU_LC_READY);
}

static void test_switch_defect(void)
{
    world_init();
    run_ms(700);
    command(PMU_CMD_MOTION_ENABLE, 0, 0);
    run_ms(300);
    W.board.switch_stuck = true;                               /* gate does not open any more */
    command(PMU_CMD_MOTION_STOP_NOW, 0, 0);
    run_ms(4900);
    CHECK(!saw(&W.bus, PMU_EV_MOTION_SWITCH_DEFECT));
    run_ms(200);
    CHECK(saw(&W.bus, PMU_EV_MOTION_SWITCH_DEFECT) && (status()[3] & PMU_RQ_DRIVES_OFF) && (status()[3] & PMU_RQ_SHUTDOWN_PENDING));
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);
    run_ms(1800);
    CHECK(W.pins.main_hold);
    run_ms(300);                                               /* Linux did not confirm DRIVES_OFF within 2 s */
    CHECK(!W.pins.main_hold && saw(&W.bus, PMU_EV_POWER_OFF));
}

static void test_param_over_can(void)
{
    world_init();
    run_ms(200);
    uint8_t q[8] = {PMU_POP_WRITE << 4 | 1, 0, 0x01, 0x03, 0x26, 0x02, 0, 0};   /* t_warn_dc = 550 */
    tx(PMU_ID_PARAM_REQUEST, q);
    const uint8_t *r = W.bus.last[PMU_ID_PARAM_REPLY - 0x300];
    CHECK(r[1] == PMU_PS_OK && r[4] == 0x26 && r[5] == 0x02 && saw(&W.bus, PMU_EV_PARAM_CHANGED));
    run_ms(200);
    CHECK(status()[6] & 0x80);                                 /* unsaved changes */
    uint8_t s[8] = {PMU_POP_SAVE_ALL << 4 | 2, 0, 0, 0, 0, 0, 0, 0};
    tx(PMU_ID_PARAM_REQUEST, s);
    run_ms(200);
    CHECK(!(status()[6] & 0x80) && W.flash[0] == 'P');
    CHECK(saw(&W.bus, PMU_EV_PARAM_SAVED) && !saw(&W.bus, PMU_EV_PARAM_DEFAULTS_RESTORED));
    uint8_t rs[8] = {PMU_POP_RESTORE_START << 4 | 3, 0, 0, 0, 0, 0, 0, 0};
    tx(PMU_ID_PARAM_REQUEST, rs);
    CHECK(saw(&W.bus, PMU_EV_PARAM_DEFAULTS_RESTORED) && W.bus.last[PMU_ID_PARAM_REPLY - 0x300][1] == PMU_PS_OK);
    uint8_t bad[8] = {1, 2, 3, 4, 0, 0, 0, 0};
    pmu_app_can_rx(&W.app, PMU_ID_COMMAND, 4, bad, W.t);       /* wrong length: ignored and counted */
    CHECK(W.app.can_errors == 1);
}

static uint8_t rec_flash[2][65536];
static bool rf_erase(void *c, uint16_t sl) { (void)c; memset(rec_flash[sl], 0xFF, sizeof rec_flash[sl]); return true; }
static bool rf_write(void *c, uint16_t sl, uint32_t o, const uint8_t *d, uint32_t n) { (void)c; memcpy(rec_flash[sl] + o, d, n); return true; }
static bool rf_read(void *c, uint16_t sl, uint32_t o, uint8_t *d, uint32_t n) { (void)c; memcpy(d, rec_flash[sl] + o, n); return true; }

static void test_recorder_in_app(void)
{
    /* A stop (here: heartbeat lost) starts a recording; 5 s later it waits for the flush outside the cycle. */
    memset(rec_flash, 0xFF, sizeof rec_flash);
    const pmu_rec_storage_t st = {2, 65536, rf_erase, rf_write, rf_read, NULL};
    world_init();
    /* The new PMU starts with "parameter set missing" (a fault): that is recorded too. */
    run_ms(5100);
    CHECK(W.pins.rec_pending && pmu_app_rec_flush(&W.app, &st, W.t) == 0);
    CHECK((uint16_t)(rec_flash[0][12] | rec_flash[0][13] << 8) == PMU_EV_PARAM_SET_INVALID);
    W.lx.alive = false;
    run_ms(600);
    CHECK(saw(&W.bus, PMU_EV_HEARTBEAT_LOST) && !W.pins.rec_pending);
    run_ms(5000);
    CHECK(W.pins.rec_pending);
    CHECK(pmu_app_rec_flush(&W.app, &st, W.t) == 1 && saw(&W.bus, PMU_EV_RECORDING_SAVED));
    run_ms(20);
    CHECK(!W.pins.rec_pending);
    CHECK((uint16_t)(rec_flash[1][12] | rec_flash[1][13] << 8) == PMU_EV_HEARTBEAT_LOST);
    CHECK(pmu_trend_newest(&W.app.rec) == 1);                  /* one trend entry per 10 s */
    run_ms(10000);
    CHECK(pmu_trend_newest(&W.app.rec) == 2);
}

static void test_charging_in_app(void)
{
    /* FW-90 to FW-92: charging stops motion as planned (arms first), keeps it locked, and only ends the inhibit. */
    world_init();
    run_ms(700);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
    run_ms(300);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.board.charge_a = 2.0;                                    /* robot drives onto the station */
    run_ms(400);
    CHECK(status()[2] == PMU_MS_ENABLED && !(status()[3] & PMU_RQ_CHARGING));
    run_ms(200);
    CHECK((status()[3] & PMU_RQ_CHARGING) && (status()[3] & PMU_RQ_PARK_ARMS) && saw(&W.bus, PMU_EV_CHARGING_START));
    CHECK((inhibit() & 1u << PMU_INH_CHARGING) && status()[2] == PMU_MS_STOPPING_PLANNED && W.pins.motion_request);
    W.lx.flags = PMU_HB_ARMS_PARKED | PMU_HB_MOTION_IDLE;
    run_ms(200);
    CHECK(status()[2] == PMU_MS_LOCKED && !W.pins.motion_request);
    const uint8_t *r = command(PMU_CMD_MOTION_ENABLE, 0, 0);
    CHECK(r[2] == PMU_CR_REJECTED && r[3] == PMU_INH_CHARGING + 1);
    r = command(PMU_CMD_CALIBRATE_HALL_ZERO, 0, 0);            /* FW-93: not while charging */
    CHECK(r[2] == PMU_CR_REJECTED);
    run_ms(10000);
    CHECK(!W.pins.motion_request && !W.pins.motion_reset);     /* FW-91: neither latch pulse nor request while charging */

    W.board.charge_a = 0.0;                                    /* station switches the charger off */
    run_ms(4900);
    CHECK(inhibit() & 1u << PMU_INH_CHARGING);
    run_ms(200);
    CHECK(!(inhibit() & 1u << PMU_INH_CHARGING) && !(status()[3] & PMU_RQ_CHARGING) && saw(&W.bus, PMU_EV_CHARGING_END));
    run_ms(1000);
    CHECK(status()[2] == PMU_MS_LOCKED && !W.pins.motion_request);   /* FW-92: the end does not enable */
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
}

static void test_hall_and_soc_in_app(void)
{
    world_init();
    W.board.hall_zero_v = 0.012;                               /* sensor zero 12 mV above nominal */
    run_ms(6000);                                              /* the average settles within a few seconds */
    const uint8_t *r = command(PMU_CMD_CALIBRATE_HALL_ZERO, 0, 0);
    CHECK(r[2] == PMU_CR_DONE && pmu_param_get(&W.app.params, PMU_P_HALL_ZERO_MV) == 1662);
    run_ms(100);
    CHECK(status()[6] & 0x80);                                 /* calibration is unsaved until SAVE_ALL */

    /* State of charge: unknown until the capacity is set and a full point is seen. */
    const uint8_t *m = W.bus.last[PMU_ID_MEAS_BATTERY - 0x300];
    CHECK((m[6] | m[7] << 8) == PMU_INVALID_U16);
    CHECK(pmu_param_write(&W.app.params, 0x010B, 17500, true, PMU_SRC_PARAM_ACCESS) == PMU_PS_OK);
    W.board.batt_v = 41.2;                                     /* after charging: above soc_full_mv */
    run_ms(10500);
    CHECK((m[6] | m[7] << 8) >= 949 && (m[6] | m[7] << 8) <= 950 && saw(&W.bus, PMU_EV_SOC_SET_FULL));

    /* Sensor cable pulled: fault, motion inhibited. */
    W.board.hall_off = true;
    run_ms(300);
    CHECK(saw(&W.bus, PMU_EV_HALL_SIGNAL_INVALID) && (inhibit() & 1u << PMU_INH_FAULT_ACTIVE));
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);
    W.board.hall_off = false;
    run_ms(300);
    CHECK(!(inhibit() & 1u << PMU_INH_FAULT_ACTIVE));
}

int main(void)
{
    test_start_enable_planned_stop();
    test_heartbeat_and_permit_loss();
    test_chopper_missing();
    test_idle_current_and_ack();
    test_switch_defect();
    test_param_over_can();
    test_recorder_in_app();
    test_charging_in_app();
    test_hall_and_soc_in_app();
    printf("%d checks, %d failures\n", checks, failures);
    return failures ? EXIT_FAILURE : EXIT_SUCCESS;
}
