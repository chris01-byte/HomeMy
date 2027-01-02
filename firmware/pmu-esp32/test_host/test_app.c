/* Scenario tests of the whole application against a small model of the A5 board and of Linux on CAN. */
#include <math.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "pmu/app.h"
#include "pmu/sha256.h"

static int failures, checks;
#define CHECK(c)                                                                    \
    do {                                                                            \
        checks++;                                                                   \
        if (!(c)) { failures++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } \
    } while (0)

/* ---- CAN capture ------------------------------------------------------------------------------------------ */
typedef struct {
    uint8_t last[0x40][8];
    int count[0x40];
    uint16_t events[256];
    int32_t event_values[256];
    int n_events;
    uint8_t tp[800][8];                       /* ISO-TP frames from the PMU (0x331) in order */
    int n_tp;
} bus_t;
static void on_send(void *ctx, uint16_t id, const uint8_t d[8])
{
    bus_t *b = ctx;
    if (id < 0x300 || id > 0x33F) return;
    memcpy(b->last[id - 0x300], d, 8);
    b->count[id - 0x300]++;
    if (id == PMU_ID_EVENT && b->n_events < 256) {
        b->event_values[b->n_events] = (int32_t)(d[4] | d[5] << 8 | d[6] << 16 | (uint32_t)d[7] << 24);
        b->events[b->n_events++] = (uint16_t)(d[0] | d[1] << 8);
    }
    if (id == PMU_ID_ISOTP_RESPONSE && b->n_tp < 800) memcpy(b->tp[b->n_tp++], d, 8);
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
    uint32_t wdi_ms;                          /* time since ESP_WDI was served (TPS3431) */
    bool wdo_dead, clear_dead;                /* defects: watchdog output or permit gate no longer clears the latch */
    double sys_v, sys_fall;                   /* system bus; fall per ms with the main switch open */
    bool main_open, main_stuck;               /* main switch; it opens without the self-hold unless it is stuck */
    bool main_trip, no_load;                  /* it opens by itself; nothing draws current behind it */
    bool at_station;                          /* the charging station supplies the computer: the battery only the PMU */
    double fed_back_v;                        /* ... and lifts the system bus through a shorted diode at J9 or J10 */
    uint32_t start_window_ms;                 /* the hardware keeps it closed for the rest of this time */
    double ramp_v_ms, short_a, bank_a;        /* switch-on ramp; current into a short on the motion bus; bank stuck on */
    double gate_v, drive_gate_v;              /* both gates ramp up from zero; the buses follow them, but never downwards */
    double main_drop_v, j15_c;                /* drop across the main switch; temperature of the resistor bank */
    double fall_v_ms, leak_v;                 /* discharge of the motion bus; level a partly shorted switch holds */
    double gate_drop_v;                       /* the open gate conducts badly */
    double other_a, reverse_a, imon_lost_a;   /* current beside the drives, into the battery, missing at IMON */
    bool j15_open, ready_stuck, chop_active, no_fast_watch;
    bool gate, tripped;                       /* motion gate; closed by the 0.2 ms current watch */
    double trip_a;
    double th20_c, th21_c;                    /* board sensors */
    bool th20_open, ina_off;                  /* broken wire; battery measurement does not answer */
    bool button;                              /* held down */
    /* the switch for wheels and lift (Q601, U601, U602) */
    double drive_v, drive_fall, drive_leak_v, drive_drop_v;   /* branch; fall per ms while off; level a leaking or half open switch holds */
    uint32_t drive_boot_ms;                   /* the bootstrap capacitor of U601 charges so long after the motion bus is up */
    bool drive_stuck, drive_dead, drive_short, drive_trip, drive_adc_dead, drive_adc_high;
} board_t;

/* Boards A4 and A5, written out here and not taken from measure.h: 47 kOhm pull-ups, 2.5 dB range up to about 1250 mV. */
static int32_t ntc_adc(double t_c, double beta)
{
    double r = 10000.0 * exp(beta * (1.0 / (t_c + 273.15) - 1.0 / 298.15)), mv = 3300.0 * r / (r + 47000.0);
    return mv > 1250.0 ? PMU_ADC_OVERRANGE : (int32_t)lround(mv);
}
static int32_t bus_adc(double v) { return (int32_t)lround(v * 1000 / 31.653); }

static void board_step(board_t *b, const pmu_pins_t *o, uint32_t dt)
{
    /* Without service the watchdog pulls the clear line low for 200 ms every 1.8 s, first after 1.6 s. */
    b->start_window_ms -= b->start_window_ms < dt ? b->start_window_ms : dt;
    b->main_open = b->main_trip || (!b->main_stuck && !o->main_hold && !b->start_window_ms);
    if (b->main_open) b->sys_v -= fmin(b->sys_v, b->sys_fall * dt);
    else b->sys_v = b->batt_v - b->main_drop_v;
    b->sys_v = fmax(b->sys_v, b->fed_back_v);                              /* the main switch lets nothing into the battery */
    b->wdi_ms = o->wdi_enable ? 0 : b->wdi_ms + dt;
    bool wdo_low = !b->wdo_dead && b->wdi_ms >= 1600 && (b->wdi_ms - 1600) % 1800 < 200;
    bool clear_ok = (b->permit || b->clear_dead) && b->fault_line_ok && o->main_hold && !wdo_low;
    if (!clear_ok) b->armed = false;
    if (o->motion_reset && !b->prev_reset && clear_ok) b->armed = true;     /* U27: rising edge, D = 1 */
    b->prev_reset = o->motion_reset;
    bool gate = (o->motion_request && b->armed) || b->switch_stuck;
    if (!o->motion_request) b->tripped = false;
    b->gate = gate;
    if (gate && o->fast_watch == PMU_FW_RAMP_CURRENT && !b->no_fast_watch && 17 + b->short_a * 9.995 > o->fast_limit_mv) {
        b->tripped = true;                                                 /* the platform closes the gate itself */
        b->trip_a = b->short_a;
    }
    if (b->tripped) gate = b->gate = false;
    b->gate_v = gate ? fmin(b->gate_v + b->ramp_v_ms * dt, 60) : 0;        /* about 47 ms to the battery voltage */
    if (gate && b->short_a > 0) b->bus_v = fmin(b->sys_v, 5.0);            /* the bus does not come up */
    else if (gate) b->bus_v = fmin(b->sys_v, fmax(b->bus_v, b->gate_v));
    else b->bus_v = fmax(b->bus_v - b->fall_v_ms * dt, fmin(b->leak_v, b->bus_v));   /* drives draw the bus down */
    if (gate && b->gate_drop_v > 0) b->bus_v = b->sys_v - b->gate_drop_v;
    b->bus_up_ms = b->bus_v > 20.0 ? b->bus_up_ms + dt : 0;
    /* U602 lets the request through only with latch and permit loop; U601 stays off after a trip until the request goes. */
    bool want = o->drive_request && b->armed && b->permit && b->bus_up_ms >= b->drive_boot_ms;
    if (!want) b->drive_trip = false;
    else if (b->drive_short) b->drive_trip = true;
    bool on = b->drive_stuck || (want && !b->drive_dead && !b->drive_trip);
    b->drive_gate_v = b->drive_stuck ? 60 : on ? fmin(b->drive_gate_v + 1.4 * dt, 60) : 0;   /* 30 ms */
    if (on) b->drive_v = fmax(b->drive_v, b->drive_gate_v);
    else b->drive_v = fmax(b->drive_v - b->drive_fall * dt, fmin(b->drive_leak_v, b->drive_v));
    if (want && b->drive_drop_v > 0) b->drive_v = b->bus_v - b->drive_drop_v;
    b->drive_v = fmin(b->drive_v, b->bus_v + 0.7);                         /* the diode in Q601 */
}

static pmu_raw_t board_raw(const board_t *b)
{
    bool ready = (b->chopper_works && b->bus_up_ms >= 50) || b->ready_stuck;
    double motion_a = b->motion_a + (b->gate ? b->short_a + b->bank_a : 0.0);
    pmu_raw_t r = {.ina_mv = (int32_t)lround(b->batt_v * 1000), .ina_ma = b->main_open || b->no_load ? 2 : b->at_station && !b->gate ? 15 : b->reverse_a > 0 ? -(int32_t)lround(b->reverse_a * 1000)
                             : 3000 + (int32_t)lround((motion_a + b->other_a) * 1000),
                   .ina_dc = 400, .adc_sys_mv = bus_adc(b->sys_v), .adc_motion_mv = bus_adc(b->bus_v),
                   .adc_drive_mv = b->drive_adc_dead ? 0 : b->drive_adc_high ? bus_adc(41) : bus_adc(b->drive_v),
                   .adc_imon_mv = (int32_t)lround(17 + fmax(0, motion_a - b->imon_lost_a) * 9.995),
                   .fast_trip = b->tripped ? PMU_FW_RAMP_CURRENT : PMU_FW_NONE, .fast_trip_mv = (int32_t)lround(17 + b->trip_a * 9.995),
                   .adc_hall_mv = b->hall_off ? 0 : (int32_t)lround((0.33 + b->hall_zero_v + 0.1 * b->charge_a) * 1000),   /* TMCS1108A2U */
                   .adc_th20_mv = b->th20_open ? PMU_ADC_OVERRANGE : ntc_adc(b->th20_c, 3380), .adc_th21_mv = ntc_adc(b->th21_c, 3380),
                   .adc_j15_mv = b->j15_open ? PMU_ADC_OVERRANGE : ntc_adc(b->j15_c, 3977),
                   .inputs = PMU_IN_IDLE};
    if (b->ina_off) r.ina_mv = r.ina_ma = r.ina_dc = PMU_MEAS_INVALID;
    if (b->armed) r.inputs |= PMU_IN_MOTION_ARMED;
    if (!b->permit) r.inputs &= (uint16_t)~PMU_IN_PERMIT;
    if (b->button) r.inputs &= (uint16_t)~PMU_IN_BUTTON_INT_N;
    if (ready) r.inputs &= (uint16_t)~PMU_IN_CHOP_READY_N;
    if (b->chop_active) r.inputs &= (uint16_t)~PMU_IN_CHOP_ACTIVE_N;
    if (b->drive_trip) r.inputs &= (uint16_t)~PMU_IN_DRIVE_FLT_N;
    return r;
}

/* ---- simulated Linux ----------------------------------------------------------------------------------------- */
typedef struct {
    bool alive;
    uint8_t state, flags, counter, seq;
    uint32_t next_hb;
    uint32_t park_ms;                         /* motion controller: lays down the arms on request in this time, 0 = none */
    uint32_t parking;                         /* ... running for */
    uint32_t sent_ms;                         /* the last heartbeat and what it said */
    uint8_t sent_state, known;                /* known: flags of the last one from a computer that was ready or shutting down */
} linux_t;

typedef struct {
    pmu_app_t app;
    board_t board;
    linux_t lx;
    bus_t bus;
    pmu_pins_t pins;
    uint32_t t;
    uint8_t flash[PMU_PARAM_BLOB_MAX];
    size_t flash_len;
    uint8_t log[64][PMU_LOG_ENTRY_SIZE];
    uint8_t trend[64][PMU_TREND_ENTRY_SIZE];
    uint8_t bat[16][PMU_BAT_ENTRY_SIZE];
    uint32_t defects;
    int defect_saves;
    bool off;                                 /* the PMU starts as "switched off, still supplied" */
    bool cold;                                /* the robot has just been switched on */
    bool manual_rec;                          /* the scenario writes the recordings itself */
} world_t;

static world_t W;
static bool st_load(void *c, uint8_t *b, size_t cap, size_t *len)
{
    (void)c;
    if (W.flash_len == 0 || W.flash_len > cap) return false;           /* a new PMU has no stored set */
    memcpy(b, W.flash, W.flash_len);
    *len = W.flash_len;
    return true;
}
static bool st_save(void *c, const uint8_t *b, size_t len) { (void)c; memcpy(W.flash, b, len); W.flash_len = len; return true; }
static uint32_t df_load(void *c) { (void)c; return W.defects; }
static void df_save(void *c, uint32_t f) { (void)c; W.defects = f; W.defect_saves++; }
static bool flash_copy_damaged;
static bool st_damaged(void *c) { (void)c; return flash_copy_damaged; }
static bool lg_w(void *c, uint32_t s, const uint8_t e[32]) { (void)c; memcpy(W.log[s], e, 32); return true; }
static bool lg_r(void *c, uint32_t s, uint8_t e[32]) { (void)c; memcpy(e, W.log[s], 32); return true; }
static bool tr_w(void *c, uint32_t s, const uint8_t e[32]) { (void)c; memcpy(W.trend[s], e, 32); return true; }
static bool tr_r(void *c, uint32_t s, uint8_t e[32]) { (void)c; memcpy(e, W.trend[s], 32); return true; }
static bool bt_w(void *c, uint32_t s, const uint8_t e[32]) { (void)c; memcpy(W.bat[s], e, 32); return true; }
static bool bt_r(void *c, uint32_t s, uint8_t e[32]) { (void)c; memcpy(e, W.bat[s], 32); return true; }

static uint8_t rec_flash[2][65536];
static bool rf_erase(void *c, uint16_t sl) { (void)c; memset(rec_flash[sl], 0xFF, sizeof rec_flash[sl]); return true; }
static bool rf_write(void *c, uint16_t sl, uint32_t o, const uint8_t *d, uint32_t n) { (void)c; memcpy(rec_flash[sl] + o, d, n); return true; }
static bool rf_read(void *c, uint16_t sl, uint32_t o, uint8_t *d, uint32_t n) { (void)c; memcpy(d, rec_flash[sl] + o, n); return true; }
static const pmu_rec_storage_t REC = {2, 65536, rf_erase, rf_write, rf_read, NULL};

static void app_start(uint32_t version, uint8_t reason, uint8_t crashes, uint32_t t)
{
    const pmu_app_config_t cfg = {.params = {st_load, st_save, st_damaged, NULL}, .log = {64, lg_w, lg_r, NULL},
                                  .trend = {64, tr_w, tr_r, NULL}, .battery = {16, bt_w, bt_r, NULL}, .send = on_send,
                                  .defects = {df_load, df_save, NULL}, .off = W.off, .cold_start = W.cold, .send_ctx = &W.bus, .firmware_version = version, .reset_reason = reason,
                                  .crash_count = crashes};
    pmu_app_init(&W.app, &cfg, t);
}

static void world_init(void)
{
    memset(&W, 0, sizeof W);
    memset(W.log, 0xFF, sizeof W.log);
    memset(W.trend, 0xFF, sizeof W.trend);
    memset(W.bat, 0xFF, sizeof W.bat);
    W.board = (board_t){.batt_v = 40.0, .sys_v = 40.0, .sys_fall = 0.05, .permit = true, .chopper_works = true,
                        .fault_line_ok = true, .ramp_v_ms = 0.9, .fall_v_ms = 0.02, .j15_c = 30, .th20_c = 35, .th21_c = 36,
                        .drive_fall = 0.05, .drive_boot_ms = 360};
    W.lx = (linux_t){.alive = true, .state = PMU_LC_READY};
    app_start(0x000100, 1, 0, 0);
    pmu_raw_t r = board_raw(&W.board);
    pmu_app_step(&W.app, &r, 0, &W.pins);
    /* Commissioning: a new PMU keeps motion locked until a parameter set has been saved once (FW-04). */
    CHECK(W.app.inhibit & 1u << PMU_INH_PARAM_SET);
    CHECK(pmu_param_write(&W.app.params, 0x0411, 0, true, 0) == PMU_PS_OK);   /* no warning time except in its own test */
    uint8_t save[8] = {PMU_POP_SAVE_ALL << 4 | 15, 0, 0, 0, 0, 0, 0, 0};
    pmu_app_can_rx(&W.app, PMU_ID_PARAM_REQUEST, 8, save, 0);
    pmu_app_step(&W.app, &r, 0, &W.pins);
    CHECK(!(W.app.inhibit & 1u << PMU_INH_PARAM_SET));
}

static void tx(uint16_t id, const uint8_t d[8]) { pmu_app_can_rx(&W.app, id, 8, d, W.t); }

static bool knows_robot(uint8_t state) { return (state >= PMU_LC_READY && state <= PMU_LC_OPERATING) || state == PMU_LC_SHUTTING_DOWN; }

static void run_ms(uint32_t ms)
{
    for (uint32_t end = W.t + ms; W.t < end;) {
        W.t += 10;
        if (W.lx.park_ms && (W.bus.last[PMU_ID_STATUS - 0x300][3] & PMU_RQ_PARK_ARMS)) {
            if (W.lx.parking == 0) W.lx.flags = 0;
            W.lx.parking += 10;
            if (W.lx.parking >= W.lx.park_ms) W.lx.flags = PMU_HB_ARMS_PARKED | PMU_HB_MOTION_IDLE;
        } else {
            W.lx.parking = 0;
        }
        if (W.lx.alive && W.t >= W.lx.next_hb) {
            uint8_t hb[8] = {W.lx.counter++, W.lx.state, W.lx.flags, 0, 0, 0, 0, 0};
            tx(PMU_ID_HEARTBEAT, hb);
            W.lx.next_hb = W.t + 100;
            W.lx.sent_ms = W.t;
            W.lx.sent_state = W.lx.state;
            if (knows_robot(W.lx.state)) W.lx.known = W.lx.flags;
        }
        pmu_raw_t r = board_raw(&W.board);
        pmu_app_step(&W.app, &r, W.t, &W.pins);
        if (W.pins.update_work) pmu_app_update_work(&W.app);   /* worker task, here right after the cycle */
        if (W.pins.rec_pending && !W.manual_rec) pmu_app_rec_flush(&W.app, &REC, W.t);
        board_step(&W.board, &W.pins, 10);
    }
}

/* From the start until motion may be enabled: 3 s start delay, and the recording that a new PMU writes about its
 * missing parameter set (5 s). */
static void run_start(void) { run_ms(5300); }

static const uint8_t *command(uint8_t cmd, uint8_t a0, uint8_t a1)
{
    uint8_t d[8] = {cmd, ++W.lx.seq, a0, a1, 0, 0, 0, 0};
    tx(PMU_ID_COMMAND, d);
    return W.bus.last[PMU_ID_COMMAND_REPLY - 0x300];
}
static const uint8_t *status(void) { return W.bus.last[PMU_ID_STATUS - 0x300]; }
static uint16_t inhibit(void) { return (uint16_t)(status()[4] | status()[5] << 8); }

static int32_t event_value(uint16_t code)
{
    for (int i = W.bus.n_events - 1; i >= 0; i--) if (W.bus.events[i] == code) return W.bus.event_values[i];
    return INT32_MIN;
}

static void step_inputs(uint16_t low)          /* one 10 ms cycle with these input lines pulled low */
{
    W.t += 10;
    pmu_raw_t r = board_raw(&W.board);
    r.inputs &= (uint16_t)~low;
    pmu_app_step(&W.app, &r, W.t, &W.pins);
    board_step(&W.board, &W.pins, 10);
}

/* ---- scenarios ------------------------------------------------------------------------------------------------ */
/* Tries to enable for a second; true if the state ENABLED was ever reported. */
static bool enable_reaches_enabled(void)
{
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
    bool seen = false;
    for (int i = 0; i < 100; i++) {
        run_ms(10);
        seen |= status()[2] == PMU_MS_ENABLED;
    }
    return seen;
}
static void fresh(void) { world_init(); run_start(); CHECK(inhibit() == 0); }
static void enabled(void) { fresh(); CHECK(enable_reaches_enabled() && status()[2] == PMU_MS_ENABLED); }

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
    CHECK(W.pins.led_state == PMU_LC_READY && W.pins.wdi_enable && inhibit() == 1u << PMU_INH_START_DELAY);
    r = command(PMU_CMD_MOTION_ENABLE, 0, 0);
    CHECK(r[2] == PMU_CR_REJECTED && r[3] == PMU_INH_START_DELAY + 1);
    run_start();
    CHECK(inhibit() == 0);
    r = command(PMU_CMD_MOTION_ENABLE, 0, 0);
    CHECK(r[2] == PMU_CR_ACCEPTED);
    run_ms(200);
    CHECK(status()[2] == PMU_MS_ARMING && W.pins.motion_request);          /* comparing the battery current */
    run_ms(100);
    CHECK(status()[2] == PMU_MS_ARMING && W.pins.drive_request);           /* waiting for the voltage of wheels and lift */
    run_ms(300);
    CHECK(status()[2] == PMU_MS_ENABLED && W.pins.motion_request && W.board.armed && W.board.drive_v > 36);
    run_ms(500);                                               /* chopper reports ready after the ramp */
    CHECK(status()[2] == PMU_MS_ENABLED && !saw(&W.bus, PMU_EV_CHOP_NOT_READY));

    r = command(PMU_CMD_MOTION_STOP_PLANNED, 0, 0);
    run_ms(50);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && (status()[3] & PMU_RQ_PARK_ARMS) && W.pins.motion_request);
    W.lx.flags = PMU_HB_ARMS_PARKED;                           /* arms down, but the base still moves */
    run_ms(500);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED);
    W.lx.flags = PMU_HB_ARMS_PARKED | PMU_HB_MOTION_IDLE;
    run_ms(200);
    CHECK(status()[2] == PMU_MS_LOCKED && !W.pins.motion_request && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 0);
    run_ms(5000);                                              /* switch test after the stop passes */
    CHECK(!saw(&W.bus, PMU_EV_MOTION_SWITCH_DEFECT) && W.board.bus_v < 37.0);
}

/* Runs until the gate closes, at most ms; returns the time it took. The fault bit must stay clear as long as the gate
 * is open: Linux would report FAULT, which locks at once. */
static uint32_t until_locked(uint32_t ms, bool *asked)
{
    uint32_t t0 = W.t;
    bool clean = true;
    *asked = false;
    while (W.pins.motion_request && W.t - t0 < ms) {
        run_ms(10);
        if (status()[2] == PMU_MS_STOPPING_PLANNED) {
            *asked |= (status()[3] & PMU_RQ_PARK_ARMS) != 0;
            clean = clean && !(inhibit() & 1u << PMU_INH_FAULT_ACTIVE) && W.pins.motion_request;
        }
    }
    CHECK(clean);
    return W.t - t0;
}

static void cause_empty(void) { W.board.batt_v = 32.7; }               /* measured; 32.94 V without load drop */
static void cause_hot(void) { W.board.th20_c = W.board.th21_c = 85; }
static void cause_ntc(void) { W.board.th20_open = true; }
static void cause_ina(void) { W.board.ina_off = true; }
static void cause_hall(void) { W.board.hall_off = true; }
static void cause_hall_high(void) { W.board.hall_zero_v = 1.0; }       /* foreign voltage on the sensor cable */
static void cause_main_hot(void) { W.board.th20_c = W.board.th21_c + 10; }

static uint32_t park_max(void) { return (uint32_t)pmu_param_get(&W.app.params, PMU_P_ARMS_PARK_MAX_MS); }

static void test_arms_first(void)
{
    /* Everything that leaves the time: the arms are laid down before motion is locked (E4a). */
    static const struct { void (*make)(void); uint16_t event; uint32_t delay_ms; uint8_t inhibit; bool shutdown; } CASES[] = {
        {cause_empty, PMU_EV_UV_SHUTDOWN, 5000, PMU_INH_FAULT_ACTIVE, true},
        {cause_hot, PMU_EV_T_SHUTDOWN, 2000, PMU_INH_FAULT_ACTIVE, true},
        {cause_ntc, PMU_EV_T_SENSOR_INVALID, 2000, PMU_INH_FAULT_ACTIVE, false},
        {cause_ina, PMU_EV_MEAS_INVALID, 1000, PMU_INH_FAULT_ACTIVE, false},
        {cause_hall, PMU_EV_HALL_NO_SIGNAL, 200, PMU_INH_CHARGING, false},
        {cause_hall_high, PMU_EV_HALL_SIGNAL_INVALID, 200, PMU_INH_FAULT_ACTIVE, false},
        {cause_main_hot, PMU_EV_MAIN_SWITCH_HOT, 2000, PMU_INH_FAULT_ACK, false}};
    for (size_t i = 0; i < sizeof CASES / sizeof CASES[0]; i++) {
        bool asked;
        enabled();
        W.lx.park_ms = 4000;
        CASES[i].make();
        uint32_t took = until_locked(30000, &asked);
        CHECK(asked && saw(&W.bus, CASES[i].event) && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 0);
        CHECK(took >= CASES[i].delay_ms + 4000 && took <= CASES[i].delay_ms + 4300);
        run_ms(20);
        CHECK(status()[2] == PMU_MS_LOCKED && (inhibit() & 1u << CASES[i].inhibit));   /* no new enable */
        CHECK(((status()[3] & PMU_RQ_SHUTDOWN_PENDING) != 0) == CASES[i].shutdown);

        /* Nobody lays down the arms: locked after arms_park_max_ms. */
        enabled();
        CASES[i].make();
        took = until_locked(30000, &asked);
        CHECK(asked && park_max() == 20000 && took >= CASES[i].delay_ms + park_max() && took <= CASES[i].delay_ms + park_max() + 50);
        CHECK(event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 1);
    }

    /* Stage 3 is reached while the arms are already being laid down: that goes on, without a new start. */
    bool asked;
    enabled();
    W.lx.park_ms = 4000;
    W.board.th20_c = W.board.th21_c = 75;
    run_ms(3000);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && !saw(&W.bus, PMU_EV_T_SHUTDOWN));
    W.board.th20_c = W.board.th21_c = 85;
    uint32_t took = until_locked(20000, &asked);
    CHECK(saw(&W.bus, PMU_EV_T_SHUTDOWN) && took >= 2900 && took <= 3300);

    /* An immediate cause still closes the gate at once, also while the arms are being laid down. */
    enabled();
    W.lx.park_ms = 4000;
    cause_ntc();
    run_ms(3000);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED);
    W.board.permit = false;
    run_ms(20);
    CHECK(!W.pins.motion_request && status()[2] == PMU_MS_LOCKED);
}

static void test_current_too_high(void)
{
    /* 53 A from the battery for 2 s: base and lift stop, the current falls, and the arms have time to go down (FW-50). */
    bool asked;
    enabled();
    W.lx.park_ms = 4000;
    W.lx.flags = 0;
    W.board.motion_a = 50;
    run_ms(1900);
    CHECK(status()[2] == PMU_MS_ENABLED);
    run_ms(300);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && (status()[3] & PMU_RQ_PARK_ARMS) && saw(&W.bus, PMU_EV_I_STOP));
    W.board.motion_a = 8;
    uint32_t took = until_locked(30000, &asked);
    CHECK(asked && took >= 3700 && took <= 4300 && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 0);
    run_ms(100);
    CHECK(inhibit() & 1u << PMU_INH_FAULT_ACK);

    /* It does not fall: that is no work any more but a fault. Locked 1 s after the stop began. */
    enabled();
    W.lx.park_ms = 4000;
    W.lx.flags = 0;
    W.board.motion_a = 50;
    took = until_locked(30000, &asked);
    CHECK(asked && took >= 2950 && took <= 3150 && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 2);

    /* The same during a stop for another reason; a gap starts the second anew. */
    enabled();
    W.lx.flags = 0;
    command(PMU_CMD_MOTION_STOP_PLANNED, 0, 0);
    for (int k = 0; k < 3; k++) {
        W.board.motion_a = 50;
        run_ms(900);
        W.board.motion_a = 8;
        run_ms(100);
    }
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED);
    W.board.motion_a = 50;
    run_ms(1100);
    CHECK(status()[2] == PMU_MS_LOCKED && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 2);

    /* The next stop has its own second. */
    W.board.motion_a = 0;
    run_ms(12000);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
    run_ms(3000);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.board.motion_a = 50;
    run_ms(100);
    command(PMU_CMD_MOTION_STOP_PLANNED, 0, 0);
    run_ms(800);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED);
}

static void test_empty_battery_under_load(void)
{
    /* The battery runs empty while the drives work: the shutdown with parked arms has to come before the voltage dip
     * check, which locks at once. The dip check sees the voltage under load, the stages the one without load drop. */
    static const double AMPS[] = {3, 10, 15, 21};              /* drives; the rest of the robot takes 3 A more */
    for (size_t i = 0; i < sizeof AMPS / sizeof AMPS[0]; i++) {
        enabled();
        CHECK(pmu_param_write(&W.app.params, 0x0205, 13000, true, 0) == PMU_PS_OK);
        W.lx.park_ms = 4000;
        W.lx.flags = 0;
        W.board.motion_a = AMPS[i];
        bool dock_first = false;
        for (double rest = 34.7; W.pins.motion_request && rest > 32.0; rest -= 0.0005) {          /* 5 mV per second */
            W.board.batt_v = rest - (AMPS[i] + 3.0) * 0.08;
            run_ms(100);
            if ((status()[3] & PMU_RQ_GO_TO_DOCK) && !saw(&W.bus, PMU_EV_UV_SHUTDOWN)) dock_first = true;
        }
        CHECK(dock_first && saw(&W.bus, PMU_EV_UV_SHUTDOWN) && !saw(&W.bus, PMU_EV_DIP_STOP));
        CHECK(event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 0 && status()[2] == PMU_MS_LOCKED);
    }
}

static void test_old_parked_report(void)
{
    /* "Arms parked" left over from the last time, while they are up again: the gate waits for a new report. */
    bool asked;
    enabled();
    W.lx.flags = PMU_HB_ARMS_PARKED | PMU_HB_MOTION_IDLE;
    run_ms(500);
    command(PMU_CMD_MOTION_STOP_PLANNED, 0, 0);
    run_ms(3000);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && (status()[3] & PMU_RQ_PARK_ARMS) && W.pins.motion_request);
    W.lx.flags = 0;
    run_ms(200);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED);
    W.lx.flags = PMU_HB_ARMS_PARKED | PMU_HB_MOTION_IDLE;
    run_ms(200);
    CHECK(status()[2] == PMU_MS_LOCKED && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 0);

    /* The motion controller has stopped updating its report: the time limit ends the stop and says so. */
    enabled();
    W.lx.flags = PMU_HB_ARMS_PARKED | PMU_HB_MOTION_IDLE;
    run_ms(500);
    command(PMU_CMD_MOTION_STOP_PLANNED, 0, 0);
    uint32_t took = until_locked(30000, &asked);
    CHECK(took >= park_max() && took <= park_max() + 50 && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 1);
}

static void test_enable_after_start(void)
{
    /* Commands received while the PMU still starts (before the first control step) are refused. */
    world_init();
    app_start(0x000100, 1, 0, W.t);
    uint8_t hb[8] = {200, PMU_LC_READY, 0, 0, 0, 0, 0, 0};
    tx(PMU_ID_HEARTBEAT, hb);
    hb[0] = 201;
    tx(PMU_ID_HEARTBEAT, hb);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);
    CHECK(event_value(PMU_EV_POWER_ON) == 1);                    /* restart reason */
    run_start();
    CHECK(inhibit() == 0);

    /* The heartbeat was away: the watchdog output needs 250 ms of service before the latch can be set. */
    CHECK(pmu_param_write(&W.app.params, 0x0A01, 4, true, 0) == PMU_PS_OK);   /* no recording for this stop */
    W.lx.alive = false;
    run_ms(700);
    CHECK(!W.pins.wdi_enable && saw(&W.bus, PMU_EV_HEARTBEAT_LOST));
    W.lx.alive = true;
    uint32_t served = 0;
    for (int i = 0; i < 100; i++) {
        run_ms(10);
        served += W.pins.wdi_enable ? 10 : 0;
        const uint8_t *r = command(PMU_CMD_MOTION_ENABLE, 0, 0);
        if (r[2] == PMU_CR_ACCEPTED) break;
        CHECK(r[2] == PMU_CR_REJECTED && (r[3] == PMU_INH_START_DELAY + 1 || r[3] == PMU_INH_NO_HEARTBEAT + 1));
    }
    CHECK(served >= 250 && served <= 280);
    run_ms(600);
    CHECK(status()[2] == PMU_MS_ENABLED);

    /* System bus missing: the supplies of the motion gate are not there yet. */
    world_init();
    W.board.batt_v = W.board.sys_v = 12.0;
    app_start(0x000100, 1, 0, W.t);
    run_ms(4500);
    CHECK(inhibit() & 1u << PMU_INH_START_DELAY);
}

static void test_restart_after_crash(void)
{
    /* The ESP32 crashed with the gate open: the platform has closed the gate, the latch U27 is still set. The
     * watchdog is not served until it has fallen, and motion stays inhibited until then. */
    world_init();
    run_start();
    command(PMU_CMD_MOTION_ENABLE, 0, 0);
    run_ms(400);
    CHECK(W.board.armed);
    W.bus.n_events = 0;
    app_start(0x000100, 4, 1, W.t);
    bool served = false;
    for (int i = 0; i < 300 && W.board.armed; i++) {
        run_ms(10);
        served |= W.board.armed && W.pins.wdi_enable;
        CHECK(!W.pins.motion_request && W.pins.main_hold);
    }
    CHECK(!served && !W.board.armed && event_value(PMU_EV_POWER_ON) == 4);
    run_start();
    CHECK(W.pins.wdi_enable && inhibit() == 0 && !saw(&W.bus, PMU_EV_SELF_TEST_FAILED));

    /* Three crashes without ten quiet minutes in between: controlled shutdown. */
    app_start(0x000100, 4, 3, W.t);
    run_ms(200);
    CHECK(saw(&W.bus, PMU_EV_FIRMWARE_CRASHES) && (status()[3] & PMU_RQ_SHUTDOWN_PENDING) && W.pins.main_hold);
}

static void test_latch_chain(void)
{
    /* Every stop proves the chain watchdog - gates - latch; a latch that stays set blocks motion until a restart. */
    world_init();
    run_start();
    command(PMU_CMD_MOTION_ENABLE, 0, 0);
    run_ms(400);
    W.board.wdo_dead = true;
    command(PMU_CMD_MOTION_STOP_NOW, 0, 0);
    run_ms(1900);
    CHECK(!W.pins.wdi_enable && !saw(&W.bus, PMU_EV_SELF_TEST_FAILED) && (inhibit() & 1u << PMU_INH_START_DELAY));
    run_ms(200);
    CHECK(event_value(PMU_EV_SELF_TEST_FAILED) == PMU_ST_LATCH_STAYS_SET);
    W.board.wdo_dead = false;
    run_ms(8000);
    command(PMU_CMD_FAULT_ACKNOWLEDGE, 0, 0);
    run_ms(100);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);

    /* The permit loop opens, but the latch stays set (gate behind the read-back defective). */
    world_init();
    run_start();
    command(PMU_CMD_MOTION_ENABLE, 0, 0);
    run_ms(400);
    W.board.clear_dead = true;
    W.board.permit = false;
    run_ms(50);
    CHECK(!W.pins.motion_request && event_value(PMU_EV_SELF_TEST_FAILED) == PMU_ST_LATCH_IGNORES_PERMIT);
}

static void power_off(void)                                  /* controlled shutdown until the hold is released */
{
    command(PMU_CMD_SHUTDOWN_REQUEST, 0, 0);
    run_ms(100);
    command(PMU_CMD_POWEROFF_READY, 0, 0);
    for (int i = 0; i < 1200 && W.pins.main_hold; i++) run_ms(10);
    CHECK(!W.pins.main_hold && saw(&W.bus, PMU_EV_POWER_OFF));
}

static void test_main_switch_after_power_off(void)
{
    /* Bench supply at J11: the ESP32 keeps running. A healthy switch, the bus capacitor keeps the bus above 15 V for
     * 9 s: no false alarm, the PMU restarts into "off". */
    world_init();
    W.board.sys_fall = 0.0028;
    run_start();
    CHECK(command(PMU_CMD_PMU_RESTART, 0, 0)[2] == PMU_CR_DONE);
    W.app.restart_requested = false;
    command(PMU_CMD_SHUTDOWN_REQUEST, 0, 0);
    run_ms(50);
    CHECK(command(PMU_CMD_PMU_RESTART, 0, 0)[2] == PMU_CR_REJECTED);        /* would forget the shutdown */
    power_off();
    run_ms(1900);
    CHECK(!W.pins.restart_off);
    run_ms(200);
    CHECK(W.pins.restart_off && !saw(&W.bus, PMU_EV_MAIN_SWITCH_STUCK) && !saw(&W.bus, PMU_EV_MAIN_OFF_LATE));
    CHECK(!saw(&W.bus, PMU_EV_MEAS_INVALID) && W.board.sys_v > 30);          /* the falling bus is no lost reading */
    W.off = true;                                                            /* ... and does not mean "on again" */
    app_start(0x000100, 3, 0, W.t);
    run_ms(5000);
    CHECK(!W.pins.main_hold && !W.pins.restart_on && !W.pins.wdi_enable && (status()[1] & 15) == PMU_ST_OFF);
    CHECK(W.pins.led_state == PMU_LC_UNKNOWN && command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);
    W.board.start_window_ms = 5000;                                          /* the button closes the main switch */
    run_ms(50);
    CHECK(W.pins.restart_on);
    W.off = false;

    /* The switch does not open: reported, stored, motion blocked until a person clears it. */
    world_init();
    run_start();
    W.board.main_stuck = true;
    power_off();
    run_ms(150);
    CHECK(event_value(PMU_EV_MAIN_OFF_LATE) == 3000);
    run_ms(2000);
    CHECK(event_value(PMU_EV_MAIN_SWITCH_STUCK) == 3000 && !W.pins.restart_off && !W.pins.main_hold);
    CHECK(W.pins.led_state == PMU_LC_FAULT && W.defects == PMU_DEFECT_MAIN_SWITCH && W.defect_saves == 1);
    run_ms(1000);
    CHECK((status()[1] & 15) == PMU_ST_FAULT);
    app_start(0x000100, 1, 0, W.t);                                          /* battery disconnected, new start */
    run_start();
    CHECK((inhibit() & 1u << PMU_INH_FAULT_ACTIVE) && command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);
    command(PMU_CMD_FAULT_ACKNOWLEDGE, 0, 0);
    run_ms(100);
    CHECK(W.defects == PMU_DEFECT_MAIN_SWITCH);                              /* the ordinary acknowledgement is not enough */
    const uint8_t *r = command(PMU_CMD_SERVICE_CLEAR, PMU_EV_MAIN_SWITCH_STUCK & 255, PMU_EV_MAIN_SWITCH_STUCK >> 8);
    CHECK(r[2] == PMU_CR_DONE);
    run_ms(100);
    CHECK(W.defects == 0 && inhibit() == 0);

    /* The same without any load: the bus neither falls nor does current flow. */
    world_init();
    run_start();
    W.board.main_stuck = W.board.no_load = true;
    power_off();
    run_ms(2100);
    CHECK(abs(event_value(PMU_EV_MAIN_SWITCH_STUCK) - 40000) < 50);

    /* Released within the start window: the hardware still holds the switch closed, that is no defect. */
    world_init();
    app_start(0x000100, 1, 0, W.t);
    W.board.start_window_ms = 5200;
    run_ms(200);
    W.app.force_off = PMU_EV_MOTION_SWITCH_DEFECT;
    run_ms(4900);
    CHECK(!W.pins.main_hold && !saw(&W.bus, PMU_EV_MAIN_SWITCH_STUCK) && !W.pins.restart_off);
    run_ms(1500);
    CHECK(!saw(&W.bus, PMU_EV_MAIN_SWITCH_STUCK) && W.pins.restart_off);

    /* The hardware opens the switch by itself: the self-hold is released, so that it stays open. */
    world_init();
    run_start();
    W.board.main_trip = true;
    run_ms(700);
    CHECK(!W.pins.main_hold && event_value(PMU_EV_POWER_OFF) == PMU_EV_MAIN_SWITCH_OPENED);
}

/* The robot is switched on with this battery voltage (without load drop); runs for ms with the 5 s start window. */
static void switch_on(double rest_v, uint32_t ms)
{
    world_init();
    W.cold = true;
    W.lx.alive = false;                                        /* the computer still boots */
    W.board.batt_v = W.board.sys_v = rest_v - 3.0 * 0.08;
    W.board.start_window_ms = 5000;
    W.bus.n_events = 0;
    app_start(0x000100, 1, 0, W.t);
    run_ms(ms);
}

static void test_start_with_weak_battery(void)
{
    /* Below stage 3 plus 0.5 V: the hold is taken first and released after 0.2 s, the strip shows why. */
    switch_on(33.4, 100);
    CHECK(W.pins.main_hold && W.pins.led_state == PMU_LC_BOOTING);
    run_ms(200);
    CHECK(!W.pins.main_hold && W.pins.led_state == PMU_LED_BATTERY_EMPTY && status()[1] >> 4 == PMU_LED_BATTERY_EMPTY);
    CHECK(abs(event_value(PMU_EV_START_REFUSED) - 33400) < 30 && event_value(PMU_EV_POWER_OFF) == PMU_EV_START_REFUSED);
    run_ms(4000);
    CHECK(W.board.sys_v > 30 && W.pins.led_state == PMU_LED_BATTERY_EMPTY);        /* the hardware still holds the switch */
    run_ms(4500);                                              /* it opens; supplied from elsewhere the PMU restarts into "off" */
    CHECK(W.board.sys_v < 5 && W.pins.restart_off && !saw(&W.bus, PMU_EV_MAIN_OFF_LATE) && !saw(&W.bus, PMU_EV_MAIN_SWITCH_STUCK));

    /* Just enough: stays on. The lock follows the setting of stage 3. */
    switch_on(33.6, 1000);
    CHECK(W.pins.main_hold && W.pins.led_state == PMU_LC_BOOTING && !saw(&W.bus, PMU_EV_START_REFUSED));
    CHECK(pmu_param_write(&W.app.params, 0x0105, 33200, true, 0) == PMU_PS_OK && pmu_params_save(&W.app.params) == PMU_PS_OK);
    app_start(0x000100, 1, 0, W.t);
    run_ms(500);
    CHECK(!W.pins.main_hold && saw(&W.bus, PMU_EV_START_REFUSED));

    /* After a restart of the ESP32 alone the computer is running: no lock, stage 3 shuts down in order. */
    switch_on(33.4, 0);
    W.cold = false;
    app_start(0x000100, 4, 1, W.t);
    run_ms(3000);
    CHECK(W.pins.main_hold && !saw(&W.bus, PMU_EV_START_REFUSED));

    /* Battery voltage unknown, or a bench supply without a battery: no decision, also not later. */
    switch_on(33.0, 0);
    W.board.ina_off = true;
    run_ms(2100);
    W.board.ina_off = false;
    run_ms(1000);
    CHECK(W.pins.main_hold && !saw(&W.bus, PMU_EV_START_REFUSED));
    switch_on(12.0, 3000);
    CHECK(W.pins.main_hold && !saw(&W.bus, PMU_EV_START_REFUSED));
}

static void warned(void) { fresh(); CHECK(pmu_param_write(&W.app.params, 0x0411, 2000, true, 0) == PMU_PS_OK); }

static void test_warning_before_enable(void)
{
    /* Two seconds of blinking with the gate closed, then the enable; while the drives are live the strip says so. */
    warned();
    CHECK(!W.pins.led_live && command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
    bool quiet = true;
    for (int i = 0; i < 195; i++) {
        run_ms(10);
        quiet = quiet && !W.pins.motion_request && !W.pins.motion_reset && W.pins.led_state == PMU_LED_MOTION_WARNING;
    }
    CHECK(quiet && status()[2] == PMU_MS_CHECKING && status()[1] >> 4 == PMU_LED_MOTION_WARNING);
    run_ms(600);
    CHECK(status()[2] == PMU_MS_ENABLED && W.pins.led_live && W.pins.led_state == PMU_LC_READY);
    command(PMU_CMD_MOTION_STOP_NOW, 0, 0);
    run_ms(20);
    CHECK(!W.pins.led_live);

    /* Whatever would refuse an enable also cancels it during the warning, and nothing starts again by itself. */
    for (int k = 0; k < 4; k++) {
        warned();
        W.board.j15_open = k == 0;                             /* bank sensor: no stop event, only an inhibit bit */
        if (k == 0) run_ms(1000);
        CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
        run_ms(500);
        CHECK(status()[2] == PMU_MS_CHECKING);
        if (k == 1) W.board.permit = false;
        if (k == 2) command(PMU_CMD_MOTION_STOP_NOW, 0, 0);
        if (k == 3) command(PMU_CMD_MOTION_STOP_PLANNED, 0, 0);
        run_ms(1200);
        CHECK(status()[2] == PMU_MS_LOCKED);
        W.board.permit = true;
        W.board.j15_open = false;
        bool opened = false;
        for (int i = 0; i < 1000; i++) { run_ms(10); opened |= W.pins.motion_request; }
        CHECK(!opened && status()[2] == PMU_MS_LOCKED);
    }
}

static void test_lock_after_standstill(void)
{
    /* Five minutes without movement: warning, arms down, locked. Any movement starts the time again. */
    warned();
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
    run_ms(2500);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.lx.flags = PMU_HB_MOTION_IDLE;
    run_ms(200000);
    W.lx.flags = 0;
    run_ms(300);
    W.lx.flags = PMU_HB_MOTION_IDLE;
    W.lx.park_ms = 1000;
    run_ms(299500);
    CHECK(status()[2] == PMU_MS_ENABLED && W.pins.led_state == PMU_LC_READY && !saw(&W.bus, PMU_EV_IDLE_LOCK));
    run_ms(1000);
    CHECK(status()[2] == PMU_MS_ENABLED && W.pins.led_state == PMU_LED_MOTION_WARNING);
    run_ms(1700);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && event_value(PMU_EV_IDLE_LOCK) == 5);
    run_ms(1500);
    CHECK(status()[2] == PMU_MS_LOCKED && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 0 && !saw(&W.bus, PMU_EV_STANDSTILL_UNKNOWN));
    run_ms(3000);
    CHECK(inhibit() == 0 && command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);       /* the next task may enable */

    /* Switched off. */
    enabled();
    CHECK(pmu_param_write(&W.app.params, 0x0412, 0, true, 0) == PMU_PS_OK);
    W.lx.flags = PMU_HB_MOTION_IDLE;
    run_ms(1200000);
    CHECK(status()[2] == PMU_MS_ENABLED);

    /* Linux never reports standstill: that is said, because two checks do not work without it. */
    enabled();
    run_ms(598000);
    CHECK(!saw(&W.bus, PMU_EV_STANDSTILL_UNKNOWN));
    run_ms(3000);
    CHECK(status()[2] == PMU_MS_ENABLED && event_value(PMU_EV_STANDSTILL_UNKNOWN) == 10);
    command(PMU_CMD_MOTION_STOP_NOW, 0, 0);
    run_ms(50);
    CHECK(!pmu_ev_active(&W.app.ev, PMU_EV_STANDSTILL_UNKNOWN));
}

static void test_button_held(void)
{
    /* The arms go down from the first moment on. Warning after 3 s; from 5 s on the PMU no longer waits for Linux. */
    static const struct { uint32_t park_ms, off_from, off_to; } CASES[] = {{2000, 5000, 5060}, {6000, 6000, 6300}, {0, 20000, 20100}};
    for (size_t i = 0; i < sizeof CASES / sizeof CASES[0]; i++) {
        enabled();
        W.lx.park_ms = CASES[i].park_ms;
        W.board.button = true;
        uint32_t t0 = W.t;
        run_ms(100);
        CHECK((status()[3] & PMU_RQ_SHUTDOWN_PENDING) && (status()[3] & PMU_RQ_PARK_ARMS) && saw(&W.bus, PMU_EV_BUTTON_SHUTDOWN));
        run_ms(2800);
        CHECK(W.pins.led_state == PMU_LC_SHUTTING_DOWN);
        run_ms(200);
        CHECK(W.pins.led_state == PMU_LED_BUTTON_HELD && W.pins.main_hold);
        while (W.pins.main_hold && W.t - t0 < 30000) run_ms(10);
        CHECK(W.t - t0 >= CASES[i].off_from && W.t - t0 <= CASES[i].off_to && !W.pins.motion_request);
        CHECK(event_value(PMU_EV_POWER_OFF) == PMU_EV_BUTTON_FORCED_OFF && saw(&W.bus, PMU_EV_BUTTON_FORCED_OFF));
        CHECK(event_value(PMU_EV_MOTION_STOPPED_PLANNED) == (CASES[i].park_ms ? 0 : 1));
    }

    /* Let go after 5 s, when the flashing ends: it waits for the arms and then switches off without Linux. */
    enabled();
    W.lx.park_ms = 12000;
    W.board.button = true;
    run_ms(4900);
    CHECK(W.pins.led_state == PMU_LED_BUTTON_HELD);
    run_ms(200);
    CHECK(W.pins.led_state == PMU_LC_SHUTTING_DOWN && saw(&W.bus, PMU_EV_BUTTON_FORCED_OFF));
    W.board.button = false;
    run_ms(6000);
    CHECK(W.pins.main_hold && W.pins.motion_request);
    run_ms(1300);
    CHECK(!W.pins.main_hold && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 0);

    /* Let go after 4 s: an ordinary shutdown that waits for Linux. */
    enabled();
    W.lx.park_ms = 2000;
    W.board.button = true;
    run_ms(4000);
    CHECK(W.pins.led_state == PMU_LED_BUTTON_HELD);
    W.board.button = false;
    run_ms(10000);
    CHECK(W.pins.main_hold && W.pins.led_state == PMU_LC_SHUTTING_DOWN && !saw(&W.bus, PMU_EV_BUTTON_FORCED_OFF));
}

static void test_heartbeat_and_permit_loss(void)
{
    world_init();
    run_start();
    command(PMU_CMD_MOTION_ENABLE, 0, 0);
    run_ms(600);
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
    run_ms(600);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.board.permit = false;                                    /* emergency-stop loop J22 opens */
    run_ms(20);
    CHECK(!W.pins.motion_request && saw(&W.bus, PMU_EV_PERMIT_LOOP_OPEN) && (inhibit() & 1u << PMU_INH_PERMIT_LOOP));
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);
}

/* ---- FW-22, FW-23: wheels and lift lose their power without the computer, free arms hold (contracts/hardware/pmu-arms-hold.md) ---- */
static const uint8_t *hold(void) { return W.bus.last[PMU_ID_HOLD_STATUS - 0x300]; }
static uint16_t hold_left(void) { return (uint16_t)(hold()[4] | hold()[5] << 8); }
static double drive_v(void) { return (hold()[2] | hold()[3] << 8) / 1000.0; }
static bool holding(void)
{
    return status()[2] == PMU_MS_HOLDING && hold()[0] == PMU_HOLD_HOLDING && W.pins.motion_request && W.pins.wdi_enable && !W.pins.drive_request &&
           (status()[3] & PMU_RQ_PARK_ARMS) && W.pins.led_live && !(inhibit() & 1u << PMU_INH_FAULT_ACTIVE);
}
static bool locked_now(void)
{
    return status()[2] == PMU_MS_LOCKED && !W.pins.motion_request && !W.pins.drive_request && hold()[0] == PMU_HOLD_NONE;
}
static bool forget_event(uint16_t code) { bool was = saw(&W.bus, code); W.bus.n_events = 0; return was; }

/* Enabled and on the way, the arms free and up; minutes: arms_hold_max_min. */
static void covered(int32_t minutes)
{
    fresh();
    CHECK(pmu_param_write(&W.app.params, 0x0413, minutes, true, 0) == PMU_PS_OK);
    CHECK(enable_reaches_enabled() && hold()[0] == PMU_HOLD_NONE && hold_left() == PMU_INVALID_U16);
    W.lx.flags = PMU_HB_ARMS_FREE;
    run_ms(400);
}

static void test_cover_and_release(void)
{
    covered(0);                                                /* start value: off, everything as before */
    run_ms(5000);
    CHECK(status()[2] == PMU_MS_ENABLED && hold()[0] == PMU_HOLD_NONE);
    W.lx.alive = false;
    run_ms(600);
    CHECK(locked_now() && saw(&W.bus, PMU_EV_HEARTBEAT_LOST) && !saw(&W.bus, PMU_EV_ARMS_HELD));

    covered(10);
    CHECK(hold()[0] == PMU_HOLD_COVERED && hold_left() == PMU_INVALID_U16 && status()[2] == PMU_MS_ENABLED);
    CHECK(hold()[1] == PMU_DP_ON && fabs(drive_v() - W.board.drive_v) < 0.1);
    W.lx.flags = 0;                                            /* not free any more: counts with the first heartbeat that says so */
    while (W.lx.next_hb > W.t + 10) run_ms(10);
    CHECK(hold()[0] == PMU_HOLD_COVERED);
    run_ms(10);
    CHECK(hold()[0] == PMU_HOLD_NONE);
    W.lx.alive = false;
    run_ms(600);
    CHECK(locked_now() && !saw(&W.bus, PMU_EV_ARMS_HELD));

    /* Three heartbeats in a row; a state that knows nothing about the robot breaks the row and takes nothing back. */
    covered(10);
    W.lx.flags = 0;
    run_ms(200);
    W.lx.alive = false;                                        /* from here on by hand, within 0.5 s each */
    for (int i = 0; i < 3; i++) {
        CHECK(hold()[0] == PMU_HOLD_NONE);
        uint8_t hb[8] = {W.lx.counter++, PMU_LC_OPERATING, PMU_HB_ARMS_FREE | PMU_HB_MOTION_IDLE, 0, 0, 0, 0, 0};
        tx(PMU_ID_HEARTBEAT, hb);
        run_ms(20);
    }
    CHECK(hold()[0] == PMU_HOLD_COVERED);
    uint8_t again[8] = {(uint8_t)(W.lx.counter - 1), PMU_LC_OPERATING, 0, 0, 0, 0, 0, 0};
    tx(PMU_ID_HEARTBEAT, again);                               /* the same counter once more is no news */
    run_ms(20);
    CHECK(hold()[0] == PMU_HOLD_COVERED);
}

static void test_arms_hold_without_computer(void)
{
    covered(10);
    forget_event(0);
    W.lx.alive = false;
    run_ms(380);
    CHECK(status()[2] == PMU_MS_ENABLED && hold()[0] == PMU_HOLD_COVERED && W.pins.drive_request && W.board.drive_v > 39);
    run_ms(200);                                               /* on the way: wheels and lift lose their power at once */
    CHECK(holding() && saw(&W.bus, PMU_EV_ARMS_HELD) && event_value(PMU_EV_ARMS_HELD) == 0 && !saw(&W.bus, PMU_EV_HEARTBEAT_LOST));
    CHECK(W.board.drive_v < 38 && W.board.bus_v > 39);
    CHECK(W.pins.led_state == PMU_LC_FAULT && W.board.armed);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);
    CHECK(hold_left() <= 600 && hold_left() >= 598);
    run_ms(1000);
    CHECK(holding() && hold()[1] == PMU_DP_OFF && drive_v() < 15);
    run_ms(9 * 60000 + 57000);                                 /* longer than idle_lock_min: that does not count here */
    CHECK(holding() && hold_left() <= 3 && !saw(&W.bus, PMU_EV_LINUX_LOST_POWEROFF) && W.board.drive_v < 1);
    run_ms(2100);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && W.pins.motion_request && W.pins.wdi_enable && hold()[0] == PMU_HOLD_HOLDING);
    CHECK(W.pins.led_state == PMU_LED_MOTION_WARNING && hold_left() <= 20 && hold_left() >= 19);
    run_ms(19500);
    CHECK(W.pins.motion_request && !W.pins.drive_request && !saw(&W.bus, PMU_EV_HEARTBEAT_LOST));
    run_ms(700);
    CHECK(locked_now() && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 1 && saw(&W.bus, PMU_EV_HEARTBEAT_LOST));
    CHECK(W.pins.led_state == PMU_LC_FAULT && W.pins.main_hold);
    run_ms(9 * 60000 + 50000);                                 /* only now linux_lost_poweroff_min begins to count */
    CHECK(W.pins.main_hold && !saw(&W.bus, PMU_EV_LINUX_LOST_POWEROFF));
    run_ms(10000);
    CHECK(saw(&W.bus, PMU_EV_LINUX_LOST_POWEROFF));
}

static void test_computer_comes_back(void)
{
    /* It knows nothing at first, then reports ready without the flag, falls silent again: the arms hold all the time,
     * until they are down. Wheels and lift get no power meanwhile. */
    covered(10);
    W.lx.alive = false;
    run_ms(60000);
    CHECK(holding());
    W.lx.alive = true;
    W.lx.flags = 0;
    static const uint8_t STATES[] = {PMU_LC_UNKNOWN, PMU_LC_BOOTING, PMU_LC_SELF_TEST, PMU_LC_FAULT, PMU_LC_READY, PMU_LC_SELF_TEST};
    for (unsigned i = 0; i < sizeof STATES; i++) {
        W.lx.state = STATES[i];
        run_ms(700);
        CHECK(holding() && W.pins.led_state == (STATES[i] == PMU_LC_UNKNOWN ? PMU_LC_BOOTING : STATES[i]));
    }
    W.lx.alive = false;
    run_ms(2000);
    CHECK(holding() && W.pins.led_state == PMU_LC_FAULT);
    W.lx.alive = true;
    W.lx.park_ms = 4000;
    run_ms(3000);
    CHECK(holding());
    run_ms(1500);
    CHECK(locked_now() && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 0 && !pmu_ev_active(&W.app.ev, PMU_EV_ARMS_HELD));
    W.lx.state = PMU_LC_READY;
    W.lx.flags = 0;
    run_ms(8000);
    CHECK(inhibit() == 0 && enable_reaches_enabled() && status()[2] == PMU_MS_ENABLED && hold()[0] == PMU_HOLD_NONE && W.pins.drive_request);

    /* A part of the software fails: the same, at once. Arms that are not free lose their power at once, as before. */
    static const uint8_t DOWN[] = {PMU_LC_UNKNOWN, PMU_LC_BOOTING, PMU_LC_SELF_TEST, PMU_LC_FAULT};
    for (unsigned i = 0; i < sizeof DOWN; i++) {
        covered(10);
        W.lx.state = DOWN[i];
        W.lx.flags = i % 2 ? PMU_HB_ARMS_FREE : 0;
        run_ms(130);
        CHECK(holding() && event_value(PMU_EV_ARMS_HELD) == DOWN[i]);
        covered(10);
        W.lx.flags = 0;
        run_ms(200);
        W.lx.state = DOWN[i];
        run_ms(130);
        CHECK(locked_now());
    }
    /* A shutdown in order: wheels and lift stay on for a controlled stop. When the computer is gone, only they go off, and
     * the planned stop goes on. */
    covered(10);
    W.lx.state = PMU_LC_SHUTTING_DOWN;
    run_ms(5000);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && hold()[0] == PMU_HOLD_COVERED && W.pins.drive_request);
    W.lx.alive = false;
    run_ms(600);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && !W.pins.drive_request && W.pins.motion_request);
    run_ms(14200);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && W.pins.motion_request && W.pins.wdi_enable);
    run_ms(500);
    CHECK(locked_now() && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 1);
    covered(10);
    W.lx.state = PMU_LC_SHUTTING_DOWN;                         /* ... and can also take the flag back */
    W.lx.flags = 0;
    run_ms(130);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && hold()[0] == PMU_HOLD_NONE);
    W.lx.alive = false;
    run_ms(600);
    CHECK(locked_now());
}

static void stop_permit(void) { W.board.permit = false; }
static void stop_command(void) { command(PMU_CMD_MOTION_STOP_NOW, 0, 0); }
static void stop_latch(void) { W.board.armed = false; }
static void plan_command(void) { command(PMU_CMD_MOTION_STOP_PLANNED, 0, 0); }
static void plan_shutdown(void) { command(PMU_CMD_SHUTDOWN_REQUEST, 0, 0); command(PMU_CMD_POWEROFF_READY, 0, 0); }
static void plan_button(void) { W.board.button = true; run_ms(200); W.board.button = false; }
static void plan_off(void) { CHECK(pmu_param_write(&W.app.params, 0x0413, 0, true, 0) == PMU_PS_OK); }

static void test_hold_ends(void)
{
    static void (*const NOW[])(void) = {stop_permit, stop_command, stop_latch};
    for (unsigned i = 0; i < sizeof NOW / sizeof *NOW; i++) {
        covered(10);
        W.lx.alive = false;
        run_ms(5000);
        CHECK(holding());
        NOW[i]();
        run_ms(30);
        CHECK(locked_now());
        run_ms(3000);
        CHECK(locked_now() && !W.pins.wdi_enable && !(W.bus.last[PMU_ID_MEAS_IO - 0x300][2] & 18u));
    }
    static void (*const PLANNED[])(void) = {plan_command, plan_shutdown, plan_button, plan_off, cause_empty, cause_hot, cause_hall};
    for (unsigned i = 0; i < sizeof PLANNED / sizeof *PLANNED; i++) {
        covered(10);
        W.lx.alive = false;
        run_ms(5000);
        CHECK(holding());
        PLANNED[i]();
        for (int k = 0; k < 3000 && status()[2] == PMU_MS_HOLDING; k++) run_ms(10);
        CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && W.pins.motion_request && W.pins.wdi_enable && W.pins.main_hold);
        run_ms(19800);                                         /* also after POWEROFF_READY the main switch waits for the arms */
        CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && W.pins.motion_request && !W.pins.drive_request && W.pins.main_hold);
        run_ms(300);
        CHECK(locked_now() && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 1);
        run_ms(100);
        if (PLANNED[i] == plan_shutdown) CHECK(!W.pins.main_hold);
    }
    /* Arms that are down need not be held, also on the way. */
    covered(10);
    W.lx.flags = PMU_HB_ARMS_FREE | PMU_HB_ARMS_PARKED;
    run_ms(500);
    CHECK(hold()[0] == PMU_HOLD_COVERED);
    W.lx.alive = false;
    run_ms(600);
    CHECK(locked_now() && !saw(&W.bus, PMU_EV_ARMS_HELD) && saw(&W.bus, PMU_EV_HEARTBEAT_LOST));
    /* Nobody can measure the standstill of wheels without power: arms that are down end the holding without it. */
    covered(10);
    W.lx.alive = false;
    run_ms(3000);
    W.lx.alive = true;
    W.lx.flags = 0;
    run_ms(500);
    W.lx.flags = PMU_HB_ARMS_PARKED;
    run_ms(200);
    CHECK(locked_now() && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 0);
    /* Too much current for arms that only hold: seen without the computer as well. */
    covered(10);
    W.lx.alive = false;
    run_ms(2000);
    W.board.motion_a = 13;
    run_ms(1000);
    CHECK(holding());
    run_ms(3000);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && saw(&W.bus, PMU_EV_IDLE_CURRENT));
}

static uint32_t until(uint8_t state, uint32_t ms)              /* time until this motion state, or more than ms */
{
    uint32_t t0 = W.t;
    while (status()[2] != state && W.t - t0 <= ms) run_ms(10);
    return W.t - t0;
}

static void test_drive_switch_on(void)
{
    /* The branch gets its power last, and only once it is there the drives count as enabled. */
    fresh();
    CHECK(hold()[1] == PMU_DP_OFF && drive_v() < 1);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
    while (!W.pins.drive_request && W.t < 60000) {
        run_ms(10);
        CHECK(status()[2] == PMU_MS_CHECKING || status()[2] == PMU_MS_ARMING);
        CHECK(W.board.drive_v < 1);
    }
    CHECK(W.board.bus_v > 39 && W.board.bus_up_ms >= 200);     /* the motion gate has passed its checks before */
    while (W.board.drive_v < 36) {
        CHECK(status()[2] == PMU_MS_ARMING);
        run_ms(10);
    }
    run_ms(20);
    CHECK(status()[2] == PMU_MS_ENABLED && hold()[1] == PMU_DP_ON);
    run_ms(500);
    CHECK(W.bus.last[PMU_ID_MEAS_IO - 0x300][2] & 16u);        /* ESP_DRIVE_REQUEST */

    fresh();                                                   /* the slowest bootstrap capacitor */
    W.board.drive_boot_ms = 600;
    CHECK(enable_reaches_enabled());

    /* Every fault of the switch keeps the drives locked, names itself and has to be acknowledged. */
    static const struct { size_t field; uint16_t code; } BAD[] = {
        {offsetof(board_t, drive_stuck), PMU_EV_DRIVE_SWITCH_DEFECT},
        {offsetof(board_t, drive_adc_high), PMU_EV_DRIVE_SWITCH_DEFECT},
        {offsetof(board_t, drive_dead), PMU_EV_DRIVE_NO_POWER},
        {offsetof(board_t, drive_adc_dead), PMU_EV_DRIVE_NO_POWER},
        {offsetof(board_t, drive_short), PMU_EV_HW_DRIVE_OVERCURRENT},
    };
    for (unsigned i = 0; i < sizeof BAD / sizeof *BAD; i++) {
        fresh();
        bool *fault = (bool *)((char *)&W.board + BAD[i].field);
        *fault = true;
        CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
        run_ms(100);
        CHECK(until(PMU_MS_LOCKED, 2000) <= 1500 && !W.pins.drive_request && saw(&W.bus, BAD[i].code));
        run_ms(8000);                                          /* the recording of the event and the discharge of the bus */
        CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED && (inhibit() & 1u << PMU_INH_FAULT_ACK));
        *fault = false;
        command(PMU_CMD_FAULT_ACKNOWLEDGE, 0, 0);
        run_ms(5000);
        CHECK(inhibit() == 0 && enable_reaches_enabled());
    }
    /* Enabled again before the bus is empty, because all drives are off: the branch may still be charged as well. */
    enabled();
    W.board.fall_v_ms = W.board.drive_fall = 0.0005;
    command(PMU_CMD_MOTION_STOP_NOW, 0, 0);
    W.lx.flags = PMU_HB_DRIVES_OFF;
    run_ms(8000);
    CHECK(inhibit() == 0 && W.board.drive_v > 30 && enable_reaches_enabled());
    /* A switch that conducts badly without being asked: the branch comes up slowly and not all the way. */
    fresh();
    W.board.drive_leak_v = 0;
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
    while (!W.pins.motion_request) run_ms(10);
    for (int i = 0; i < 30 && W.pins.motion_request; i++) { W.board.drive_v = W.board.drive_leak_v = 0.2 * i; run_ms(10); }
    CHECK(status()[2] == PMU_MS_LOCKED && saw(&W.bus, PMU_EV_DRIVE_SWITCH_DEFECT) && W.board.drive_v < 4);
}

static void test_drive_stop(void)
{
    /* DRIVE_STOP_NOW takes the power from wheels and lift, the arms work on; MOTION_ENABLE gives it back. */
    enabled();
    forget_event(0);
    CHECK(command(PMU_CMD_DRIVE_STOP_NOW, 0, 0)[2] == PMU_CR_DONE);
    run_ms(10);
    CHECK(!W.pins.drive_request && W.pins.motion_request && status()[2] == PMU_MS_ARMS_ONLY && !(status()[3] & PMU_RQ_PARK_ARMS));
    CHECK(saw(&W.bus, PMU_EV_DRIVE_STOPPED) && W.pins.led_live && W.pins.led_state == PMU_LC_READY);
    CHECK((inhibit() & 1u << PMU_INH_START_DELAY) && command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);   /* still charged */
    run_ms(1000);
    CHECK(hold()[1] == PMU_DP_OFF && inhibit() == 0 && status()[2] == PMU_MS_ARMS_ONLY && W.board.bus_v > 39);
    CHECK(command(PMU_CMD_DRIVE_STOP_NOW, 1, 0)[2] == PMU_CR_DONE && W.bus.n_events == 1);
    CHECK(pmu_param_write(&W.app.params, 0x0411, 2000, true, 0) == PMU_PS_OK);     /* motion_warn_ms */
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
    run_ms(1900);
    CHECK(status()[2] == PMU_MS_ARMS_ONLY && W.pins.led_state == PMU_LED_MOTION_WARNING && !W.pins.drive_request && W.pins.motion_request);
    CHECK(until(PMU_MS_ENABLED, 1000) <= 250 && W.board.drive_v > 36 && W.board.armed && W.pins.led_state == PMU_LC_READY);
    /* An inhibit during the warning cancels it; the arms keep their power. */
    command(PMU_CMD_DRIVE_STOP_NOW, 2, 0);
    run_ms(1000);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 1, 0)[2] == PMU_CR_ACCEPTED);
    run_ms(500);
    CHECK(W.pins.led_state == PMU_LED_MOTION_WARNING);
    command(PMU_CMD_DRIVE_STOP_NOW, 3, 0);
    run_ms(4000);
    CHECK(status()[2] == PMU_MS_ARMS_ONLY && !W.pins.drive_request && W.pins.motion_request && W.pins.led_state == PMU_LC_READY);
    /* A recording that can only be written once motion is locked does not stand in the way. A planned stop while the branch
     * comes up: it stays off. */
    CHECK(pmu_param_write(&W.app.params, 0x0A01, 1, true, 0) == PMU_PS_OK);        /* rec_trigger_severity: a mere warning */
    CHECK(pmu_param_write(&W.app.params, 0x0411, 0, true, 0) == PMU_PS_OK);
    step_inputs(PMU_IN_PC_EFUSE_FAULT_N);
    run_ms(6000);
    CHECK(pmu_rec_busy(&W.app.rec) && inhibit() == 0 && command(PMU_CMD_MOTION_ENABLE, 3, 0)[2] == PMU_CR_ACCEPTED);
    run_ms(20);
    CHECK(W.pins.drive_request && status()[2] == PMU_MS_ARMS_ONLY);
    command(PMU_CMD_MOTION_STOP_PLANNED, 0, 0);
    run_ms(500);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && !W.pins.drive_request && W.board.drive_v < 15);
    /* Without the computer: as while driving. */
    enabled();
    command(PMU_CMD_DRIVE_STOP_NOW, 0, 0);
    CHECK(pmu_param_write(&W.app.params, 0x0413, 10, true, 0) == PMU_PS_OK);
    W.lx.flags = PMU_HB_ARMS_FREE;
    run_ms(500);
    W.lx.alive = false;
    run_ms(600);
    CHECK(holding());
    enabled();
    command(PMU_CMD_DRIVE_STOP_NOW, 0, 0);
    run_ms(500);
    W.lx.alive = false;
    run_ms(600);
    CHECK(locked_now());

    fresh();                                                   /* locked: nothing to do; being enabled: that ends */
    W.bus.n_events = 0;
    CHECK(command(PMU_CMD_DRIVE_STOP_NOW, 0, 0)[2] == PMU_CR_DONE && status()[2] == PMU_MS_LOCKED && W.bus.n_events == 0);
    for (uint32_t ms = 20; ms <= 400; ms += 95) {
        fresh();
        command(PMU_CMD_MOTION_ENABLE, 0, 0);
        run_ms(ms);
        CHECK(status()[2] == PMU_MS_CHECKING || status()[2] == PMU_MS_ARMING);
        command(PMU_CMD_DRIVE_STOP_NOW, 0, 0);
        run_ms(20);
        CHECK(locked_now());
    }
    /* During a planned stop: wheels and lift at once, the arms go on down; their report is enough then. */
    enabled();
    command(PMU_CMD_MOTION_STOP_PLANNED, 0, 0);
    run_ms(500);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && W.pins.drive_request);
    command(PMU_CMD_DRIVE_STOP_NOW, 0, 0);
    run_ms(100);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && !W.pins.drive_request && W.pins.motion_request);
    run_ms(1000);
    W.lx.flags = PMU_HB_ARMS_PARKED;
    run_ms(200);
    CHECK(locked_now() && event_value(PMU_EV_MOTION_STOPPED_PLANNED) == 0);
}

static void test_drive_switch_fails(void)
{
    /* It switches off by itself, or conducts only halfway: the arms go down as planned, a person has to acknowledge. */
    enabled();
    W.board.motion_a = 9;
    run_ms(50);
    W.board.drive_short = true;
    run_ms(60);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && (status()[3] & PMU_RQ_PARK_ARMS) && !W.pins.drive_request && W.pins.motion_request);
    CHECK(abs(event_value(PMU_EV_HW_DRIVE_OVERCURRENT) - 9000) < 200 && !saw(&W.bus, PMU_EV_DRIVE_NO_POWER));
    W.board.motion_a = 0;
    run_ms(2000);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED);
    W.lx.flags = PMU_HB_ARMS_PARKED;
    run_ms(200);
    CHECK(locked_now() && (inhibit() & 1u << PMU_INH_FAULT_ACK));
    enabled();
    CHECK(pmu_param_write(&W.app.params, 0x0108, 50, true, 0) == PMU_PS_OK);       /* dip_stop_delay_ms: the longest */
    W.board.batt_v = 30.2;                                     /* undervoltage at U601: no short circuit */
    W.board.drive_trip = true;
    run_ms(60);
    CHECK(saw(&W.bus, PMU_EV_DRIVE_NO_POWER) && !saw(&W.bus, PMU_EV_HW_DRIVE_OVERCURRENT) && !W.pins.drive_request);
    enabled();
    W.board.drive_drop_v = 3.4;                                /* less than bus_drop_stop_mv */
    run_ms(500);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.board.drive_drop_v = 5;
    run_ms(10);
    W.board.drive_drop_v = 0;                                  /* a dip of 10 ms does not count */
    run_ms(500);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.board.drive_drop_v = 5;
    run_ms(50);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && !W.pins.drive_request && saw(&W.bus, PMU_EV_DRIVE_NO_POWER));

    /* It does not open when the computer is gone: then everything goes off. On the way within 0.3 s ... */
    covered(10);
    W.lx.alive = false;
    W.board.drive_stuck = true;
    run_ms(500);
    uint32_t t0 = until(PMU_MS_LOCKED, 5000);
    CHECK(t0 >= 200 && t0 <= 420 && !W.pins.motion_request && saw(&W.bus, PMU_EV_DRIVE_SWITCH_DEFECT));
    /* ... at a standstill within 2 s, ... */
    covered(10);
    W.lx.flags = PMU_HB_ARMS_FREE | PMU_HB_MOTION_IDLE;
    run_ms(300);
    W.lx.alive = false;
    W.board.drive_stuck = true;
    run_ms(500);
    t0 = until(PMU_MS_LOCKED, 5000);
    CHECK(t0 >= 1800 && t0 <= 2150 && saw(&W.bus, PMU_EV_DRIVE_SWITCH_DEFECT));
    /* ... and also if it keeps the branch at 25 V: wheels could go on turning with that. */
    covered(10);
    W.board.drive_leak_v = 25;
    W.lx.alive = false;
    run_ms(500);
    t0 = until(PMU_MS_LOCKED, 5000);
    CHECK(t0 >= 1800 && t0 <= 2600 && saw(&W.bus, PMU_EV_DRIVE_SWITCH_DEFECT));
    /* It closes again by itself while the arms hold. */
    covered(10);
    W.lx.alive = false;
    run_ms(5000);
    CHECK(holding());
    W.board.drive_stuck = true;
    CHECK(until(PMU_MS_LOCKED, 1000) <= 50 && saw(&W.bus, PMU_EV_DRIVE_SWITCH_DEFECT));
    /* The largest lift converter with drives at rest empties at 0.3 V per second: that is an open switch. */
    covered(10);
    W.lx.flags = PMU_HB_ARMS_FREE | PMU_HB_MOTION_IDLE;
    run_ms(300);
    W.board.drive_fall = 0.0003;
    W.lx.alive = false;
    run_ms(60000);
    CHECK(holding() && drive_v() > 20 && hold()[1] == PMU_DP_ON);
    covered(10);
    W.lx.flags = PMU_HB_ARMS_FREE | PMU_HB_MOTION_IDLE;
    run_ms(300);
    W.board.drive_fall = 0.0001;                               /* slower than that: something feeds it */
    W.lx.alive = false;
    run_ms(500);
    CHECK(until(PMU_MS_LOCKED, 5000) <= 2150);
    /* No measurement: nothing proves that the wheels have lost their power. */
    covered(10);
    W.board.drive_adc_high = true;
    W.lx.alive = false;
    run_ms(500);
    CHECK(until(PMU_MS_LOCKED, 5000) <= 420);
    /* After DRIVE_STOP_NOW it is watched just as well: a wheel that cannot be stopped goes off, whatever it takes. */
    enabled();
    W.board.drive_stuck = true;
    command(PMU_CMD_DRIVE_STOP_NOW, 0, 0);
    CHECK(until(PMU_MS_LOCKED, 1000) <= 350 && saw(&W.bus, PMU_EV_DRIVE_SWITCH_DEFECT));

    /* Emergency stop: request and gate go at once, whatever the state. */
    enabled();
    W.board.permit = false;
    run_ms(20);
    CHECK(locked_now() && saw(&W.bus, PMU_EV_PERMIT_LOOP_OPEN));
    run_ms(600);
    CHECK(!(W.bus.last[PMU_ID_MEAS_IO - 0x300][2] & 18u) && !W.app.mo.dr.request);
}

/* What must never happen, in whatever order commands, crashes, restarts and faults of the switch come: random runs of the
 * real firmware against the board, judged from outside by what the computer has sent and what the pins do. */
static uint32_t dice_state;
static uint32_t dice(uint32_t n) { dice_state = dice_state * 1664525u + 1013904223u; return (dice_state >> 8) % n; }

static void test_random_runs(uint32_t runs)
{
    static const uint8_t STATES[] = {PMU_LC_READY, PMU_LC_READY, PMU_LC_OPERATING, PMU_LC_READY_LIMITED, PMU_LC_SHUTTING_DOWN,
                                     PMU_LC_FAULT, PMU_LC_BOOTING, PMU_LC_SELF_TEST};
    int seen[PMU_MS_ARMS_ONLY + 1] = {0}, held_well = 0, stuck_seen = 0, docked_long = 0;
    for (uint32_t run = 0; run < runs; run++) {
        dice_state = 7919u * (run + 1);
        fresh();
        int32_t hold_min = dice(4) ? 10 : 0, warn_ms = dice(2) ? 0 : 500;
        CHECK(pmu_param_write(&W.app.params, 0x0413, hold_min, true, 0) == PMU_PS_OK);
        CHECK(pmu_param_write(&W.app.params, 0x0411, warn_ms, true, 0) == PMU_PS_OK);
        W.lx.park_ms = dice(2) ? 1500 : 0;
        bool was_up = true, excused = false, asked = false, request = false, *fault = NULL;
        uint32_t asked_ms = 0, live_ms = 0, sag_ms = 0, docked_ms = 0;
        for (int i = 0; i < 6000; i++) {
            if (run % 3 == 2 && !dice(400)) W.board.at_station = W.board.no_load = dice(3) == 0;       /* docked, or away again */
            if (!dice(40)) {
                bool *const FAULTS[] = {&W.board.drive_stuck, &W.board.drive_short, &W.board.drive_dead, &W.board.drive_adc_high};
                switch (dice(16)) {
                case 0: W.lx.alive = false; break;
                case 1: case 2: W.lx.alive = true; W.lx.state = STATES[dice(8)]; break;
                case 3: case 4: W.lx.alive = true; W.lx.state = PMU_LC_READY; break;
                case 5: case 6: W.lx.flags = (uint8_t)(dice(4) * PMU_HB_MOTION_IDLE | (dice(3) ? PMU_HB_ARMS_FREE : 0)); break;
                case 7: case 8: case 9:
                    if (command(PMU_CMD_MOTION_ENABLE, (uint8_t)i, (uint8_t)(i >> 8))[2] == PMU_CR_ACCEPTED && !asked) {
                        asked = true;
                        asked_ms = W.t;
                    }
                    break;
                case 10: command(PMU_CMD_MOTION_STOP_PLANNED, 0, 0); break;
                case 11: command(dice(2) ? PMU_CMD_MOTION_STOP_NOW : PMU_CMD_DRIVE_STOP_NOW, 0, 0); break;
                case 12: W.board.permit = dice(3) != 0; break;
                case 13:                                       /* one fault of the switch at a time, or none */
                    if (fault) *fault = false;
                    fault = dice(2) ? FAULTS[dice(4)] : NULL;
                    if (fault) *fault = true;
                    break;
                default: command(PMU_CMD_FAULT_ACKNOWLEDGE, (uint8_t)i, (uint8_t)(i >> 8)); W.board.permit = true; break;
                }
            }
            bool up = W.t - W.lx.sent_ms <= 500 && knows_robot(W.lx.sent_state);
            if (!up && was_up) excused = hold_min && (W.lx.known & PMU_HB_ARMS_FREE) && !(W.lx.known & PMU_HB_ARMS_PARKED);
            if (up && status()[2] != PMU_MS_HOLDING && !W.app.mo.held) excused = false;
            was_up = up;
            run_ms(10);
            uint8_t ms = status()[2];
            if (ms <= PMU_MS_ARMS_ONLY) seen[ms]++;
            bool dead = W.t - W.lx.sent_ms > 520 || (W.t - W.lx.sent_ms > 20 && !up);
            CHECK(!W.pins.drive_request || W.pins.motion_request);
            CHECK(!dead || !W.pins.drive_request);             /* no computer: no power for wheels and lift */
            /* ... and none for the arms unless they were free and up */
            CHECK(!dead || !W.pins.motion_request || excused || W.app.mo.held);
            if (W.app.mo.held) held_well += ms == PMU_MS_HOLDING;
            CHECK(!W.app.mo.held || !W.pins.drive_request);
            CHECK(W.board.permit || !(W.pins.motion_request || W.pins.drive_request) || W.t - live_ms <= 30);
            if (W.board.permit) live_ms = W.t;
            if (W.pins.drive_request && !request) {            /* only after a new enable and its warning */
                CHECK(asked && W.t - asked_ms >= (uint32_t)warn_ms);
                asked = false;
            }
            /* At the charging station nothing is enabled, and what was enabled goes off: 3 s to see it, 20 s for the arms. */
            if (!W.board.at_station || !up) docked_ms = W.t;
            CHECK(W.t - docked_ms <= 23200 || !W.pins.motion_request);
            CHECK(W.t - docked_ms <= 3100 || !W.pins.drive_request || request);
            docked_long += W.t - docked_ms > 3100;
            request = W.pins.drive_request;
            if (ms == PMU_MS_LOCKED || ms == PMU_MS_HOLDING || ms == PMU_MS_STOPPING_PLANNED) asked = false;
            /* Off means off: an open switch, or nothing at all has power. */
            if (request || !W.board.gate || W.board.drive_v < 15) sag_ms = W.t;
            else if (fault == &W.board.drive_stuck) stuck_seen++;
            CHECK(W.t - sag_ms <= 2100);
            CHECK(ms != PMU_MS_ENABLED || W.board.drive_v > W.board.bus_v - 6 || W.board.drive_trip || W.board.drive_dead || W.board.drive_adc_high);
        }
    }
    printf("%u random minutes, cycles in each motion state:", runs);
    for (int k = 0; k <= PMU_MS_ARMS_ONLY; k++) {
        printf(" %d", seen[k]);
        CHECK(seen[k] > 5 * (int)runs);
    }
    printf("; holding %d, switch stuck %d, at the station %d\n", held_well, stuck_seen, docked_long);
    CHECK(docked_long > 20 * (int)runs);
    CHECK(held_well > 5 * (int)runs && stuck_seen > (int)runs / 10);
}

static void test_chopper_missing(void)
{
    /* FW-74: without the chopper ready signal motion never reaches ENABLED and the gate closes at once. */
    world_init();
    W.board.chopper_works = false;
    run_start();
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
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);     /* recording and latch test first */
    run_ms(6000);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[3] == PMU_INH_FAULT_ACK + 1);
    command(PMU_CMD_FAULT_ACKNOWLEDGE, 0, 0);
    run_ms(100);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
    run_ms(600);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.board.chopper_works = false;
    run_ms(250);
    CHECK(status()[2] == PMU_MS_ENABLED);                      /* filtered by chop_ready_wait_ms */
    run_ms(100);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && W.pins.motion_request);
    CHECK(W.pins.fast_watch == PMU_FW_BUS_VOLTAGE && abs(W.pins.fast_limit_mv - 1374) <= 1);     /* 43.5 V */
    W.t += 10;                                                 /* braking lifts the bus between two cycles */
    pmu_raw_t raw = board_raw(&W.board);
    raw.fast_trip = PMU_FW_BUS_VOLTAGE;
    raw.fast_trip_mv = 1390;
    uint8_t hb[8] = {W.lx.counter++, PMU_LC_READY, 0, 0, 0, 0, 0, 0};
    tx(PMU_ID_HEARTBEAT, hb);
    pmu_app_step(&W.app, &raw, W.t, &W.pins);
    CHECK(!W.pins.motion_request && event_value(PMU_EV_OV_NO_CHOPPER_STOP) == 43997);

    /* Without overvoltage the arms are laid down first. */
    enabled();
    W.board.chopper_works = false;
    run_ms(350);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED);
    W.lx.flags = PMU_HB_ARMS_PARKED | PMU_HB_MOTION_IDLE;      /* reaches the PMU with the next heartbeat */
    run_ms(150);
    CHECK(status()[2] == PMU_MS_LOCKED && !W.pins.motion_request);
}

static void test_enable_on_short(void)
{
    /* Hard short on the motion bus: the platform closes the gate within 0.2 ms, nobody enables again by itself. */
    fresh();
    W.board.short_a = 100;
    CHECK(!enable_reaches_enabled() && !W.pins.motion_request);
    int32_t i = event_value(PMU_EV_ENABLE_OVERCURRENT);
    CHECK(i > 99000 && i < 101000 && (inhibit() & 1u << PMU_INH_FAULT_ACK));
    CHECK(W.pins.fast_limit_mv == 17 + 149);                                 /* 15 A at 9.995 mV/A plus zero */
    W.board.short_a = 0;
    run_ms(7000);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);
    command(PMU_CMD_FAULT_ACKNOWLEDGE, 0, 0);
    run_ms(100);
    CHECK(enable_reaches_enabled());

    /* Partial short, and the fast watch does not work: the 10 ms cycle finds it as well. */
    fresh();
    W.board.short_a = 17;
    W.board.no_fast_watch = true;
    CHECK(!enable_reaches_enabled() && saw(&W.bus, PMU_EV_ENABLE_OVERCURRENT));

    /* The switch-on ramp is missing: the bus is up within the second cycle. */
    fresh();
    W.board.ramp_v_ms = 20;
    CHECK(!enable_reaches_enabled() && event_value(PMU_EV_RAMP_TOO_FAST) <= 20);

    /* The bus does not come up: with a large drop across the main switch that one is named, not the ramp. */
    fresh();
    W.board.ramp_v_ms = 0.01;
    CHECK(!enable_reaches_enabled() && saw(&W.bus, PMU_EV_RAMP_TIMEOUT) && !saw(&W.bus, PMU_EV_MAIN_SWITCH_DROP));
    fresh();
    W.board.ramp_v_ms = 0.01;
    W.board.main_drop_v = 2.6;
    CHECK(!enable_reaches_enabled() && event_value(PMU_EV_MAIN_SWITCH_DROP) > 2400 && !saw(&W.bus, PMU_EV_RAMP_TIMEOUT));
}

static void test_chopper_supervision(void)
{
    /* The resistor bank hangs on the battery all the time: 9 A more as soon as the gate is open. */
    fresh();
    W.board.bank_a = 9;
    CHECK(!enable_reaches_enabled());
    int32_t d = event_value(PMU_EV_CHOP_STUCK_ON);
    CHECK(d > 8900 && d < 9100 && status()[2] == PMU_MS_LOCKED);

    /* It starts during operation: planned stop. Braking alone, without battery current, is no reason. */
    enabled();
    W.board.chop_active = true;
    run_ms(3000);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.board.bank_a = 9;
    run_ms(900);
    CHECK(status()[2] == PMU_MS_ENABLED);
    run_ms(200);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && saw(&W.bus, PMU_EV_CHOP_STUCK_ON) && W.pins.motion_request);

    /* The ready signal flickers because the chopper supply is overloaded: five gaps within 10 s. */
    enabled();
    int gaps = 0;
    while (gaps < 10 && status()[2] == PMU_MS_ENABLED) {
        W.board.chopper_works = false;
        run_ms(40);
        W.board.chopper_works = true;
        run_ms(400);
        gaps++;
    }
    CHECK(gaps == 5 && saw(&W.bus, PMU_EV_CHOP_NOT_READY));
    enabled();                                                               /* single gaps are bridged */
    for (int i = 0; i < 4; i++) {
        W.board.chopper_works = false;
        run_ms(290);
        W.board.chopper_works = true;
        run_ms(4000);
    }
    CHECK(status()[2] == PMU_MS_ENABLED);

    /* "Ready" although the motion bus is empty: the signal proves nothing, no enable. */
    fresh();
    W.board.ready_stuck = true;
    run_ms(900);
    CHECK(!saw(&W.bus, PMU_EV_CHOP_READY_STUCK));
    run_ms(200);
    CHECK(saw(&W.bus, PMU_EV_CHOP_READY_STUCK) && command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);

    /* Fault line while the chopper supply runs out: a glitch does not count, a lasting level does. */
    fresh();
    step_inputs(PMU_IN_CHOP_FAULT_N);
    step_inputs(PMU_IN_CHOP_FAULT_N);
    run_ms(100);
    CHECK(!saw(&W.bus, PMU_EV_HW_CHOP_FAULT));
    for (int i = 0; i < 302; i++) step_inputs(PMU_IN_CHOP_FAULT_N);
    CHECK(saw(&W.bus, PMU_EV_HW_CHOP_FAULT));

    /* Bank sensor J15: without it no enable, but a running motion goes on. */
    fresh();
    W.board.j15_open = true;
    run_ms(2200);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[3] == PMU_INH_CHOPPER + 1 && event_value(PMU_EV_CHOP_SENSOR_INVALID) == 3300);
    enabled();
    W.board.j15_open = true;
    run_ms(5000);
    CHECK(status()[2] == PMU_MS_ENABLED && saw(&W.bus, PMU_EV_CHOP_SENSOR_INVALID));

    /* 69 degC: gentler braking requested. 76 degC: planned stop that a person has to acknowledge. */
    enabled();
    W.board.j15_c = 69;
    run_ms(2200);
    CHECK((status()[3] & PMU_RQ_REDUCE_LOAD) && status()[2] == PMU_MS_ENABLED);
    W.board.j15_c = 76.5;
    run_ms(2200);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && saw(&W.bus, PMU_EV_CHOP_TEMP_STOP));
    W.lx.flags = PMU_HB_ARMS_PARKED | PMU_HB_MOTION_IDLE;
    run_ms(300);
    W.board.j15_c = 40;
    run_ms(8000);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[3] == PMU_INH_FAULT_ACK + 1);
}

static void test_idle_current_and_ack(void)
{
    /* More time for the arms means less current that a cable bears for so long: 22 A for 22 s, but not for 32 s. */
    for (int k = 0; k < 2; k++) {
        enabled();
        CHECK(pmu_param_write(&W.app.params, 0x0405, k ? 30000 : 20000, true, 0) == PMU_PS_OK);
        W.lx.flags = PMU_HB_MOTION_IDLE;
        W.board.motion_a = 22.0;
        run_ms(2200);
        CHECK(status()[2] == (k ? PMU_MS_LOCKED : PMU_MS_STOPPING_PLANNED) && saw(&W.bus, PMU_EV_IDLE_CURRENT));
    }

    world_init();
    run_start();
    command(PMU_CMD_MOTION_ENABLE, 0, 0);
    run_ms(400);
    W.lx.flags = PMU_HB_MOTION_IDLE;
    W.board.motion_a = 15.0;                                   /* 15 A although Linux reports standstill: arms first */
    run_ms(1900);
    CHECK(status()[2] == PMU_MS_ENABLED);
    run_ms(300);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && (status()[3] & PMU_RQ_PARK_ARMS) && saw(&W.bus, PMU_EV_IDLE_CURRENT));
    W.board.motion_a = 26.0;                                   /* more than the thinnest cable bears that long: at once */
    run_ms(1900);
    CHECK(W.pins.motion_request);
    run_ms(300);
    CHECK(!W.pins.motion_request && event_value(PMU_EV_IDLE_CURRENT) > 14000);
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
    CHECK(!(inhibit() & (1u << PMU_INH_FAULT_ACK | 1u << PMU_INH_FAULT_ACTIVE)) && W.pins.led_state == PMU_LC_READY);
    run_ms(6000);
    CHECK(inhibit() == 0);
}

static void test_switch_defect(void)
{
    world_init();
    run_start();
    command(PMU_CMD_MOTION_ENABLE, 0, 0);
    run_ms(400);
    W.board.switch_stuck = true;                               /* gate does not open any more */
    command(PMU_CMD_MOTION_STOP_NOW, 0, 0);
    run_ms(4900);
    CHECK(!saw(&W.bus, PMU_EV_MOTION_SWITCH_DEFECT));
    run_ms(200);
    CHECK(saw(&W.bus, PMU_EV_MOTION_SWITCH_DEFECT) && (status()[3] & PMU_RQ_DRIVES_OFF) && (status()[3] & PMU_RQ_SHUTDOWN_PENDING));
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED && W.defects == PMU_DEFECT_MOTION_SWITCH);
    run_ms(750);
    CHECK(W.pins.main_hold);
    run_ms(200);                                               /* Linux did not confirm DRIVES_OFF within 1 s */
    CHECK(!W.pins.main_hold && event_value(PMU_EV_POWER_OFF) == PMU_EV_MOTION_SWITCH_DEFECT);

    /* Confirmed: controlled shutdown. The confirmation holds although the heartbeat ends 7 s before POWEROFF_READY. */
    enabled();
    W.board.switch_stuck = true;
    command(PMU_CMD_MOTION_STOP_NOW, 0, 0);
    run_ms(5200);
    W.lx.flags = PMU_HB_DRIVES_OFF;
    run_ms(1500);
    CHECK(W.pins.main_hold && !(status()[3] & PMU_RQ_DRIVES_OFF) && (status()[3] & PMU_RQ_SHUTDOWN_PENDING));
    W.lx.alive = false;
    run_ms(8000);
    CHECK(W.pins.main_hold);
    command(PMU_CMD_POWEROFF_READY, 0, 0);
    run_ms(9900);
    CHECK(W.pins.main_hold);
    run_ms(200);
    CHECK(!W.pins.main_hold);

    /* The emergency-stop loop opens while the switch is defective: only the main switch is left. */
    enabled();
    W.board.switch_stuck = true;
    command(PMU_CMD_MOTION_STOP_NOW, 0, 0);
    run_ms(5200);
    W.lx.flags = PMU_HB_DRIVES_OFF;
    run_ms(300);
    CHECK(W.pins.main_hold);
    W.board.permit = false;
    run_ms(30);
    CHECK(!W.pins.main_hold);
}

static void test_switch_partly_shorted(void)
{
    /* The bus stays 10 V below the battery: a single low reading is no proof, the bus has to go on falling. */
    enabled();
    W.board.leak_v = 30;
    command(PMU_CMD_MOTION_STOP_NOW, 0, 0);
    run_ms(5000);
    CHECK(!saw(&W.bus, PMU_EV_MOTION_SWITCH_DEFECT));
    run_ms(700);
    CHECK(saw(&W.bus, PMU_EV_MOTION_SWITCH_DEFECT) && (inhibit() & 1u << PMU_INH_SWITCH_DEFECT));

    /* Healthy switch, the bus empties slowly (no drives connected, 0.5 V/s): no defect, but no early enable. */
    enabled();
    W.board.fall_v_ms = 0.0005;
    command(PMU_CMD_MOTION_STOP_NOW, 0, 0);
    run_ms(10000);
    const uint8_t *r = command(PMU_CMD_MOTION_ENABLE, 0, 0);
    CHECK(r[2] == PMU_CR_REJECTED && r[3] == PMU_INH_START_DELAY + 1 && !saw(&W.bus, PMU_EV_MOTION_SWITCH_DEFECT));
    W.lx.flags = PMU_HB_DRIVES_OFF | PMU_HB_MOTION_IDLE;       /* drives reported off and the bus keeps falling */
    run_ms(200);
    CHECK(inhibit() == 0);
    W.lx.flags = PMU_HB_MOTION_IDLE;
    run_ms(200);
    CHECK(inhibit() == 1u << PMU_INH_START_DELAY);
    run_ms(46000);
    CHECK(inhibit() == 0 && !saw(&W.bus, PMU_EV_MOTION_SWITCH_DEFECT));      /* below 12 V */

    /* The defect outlasts a restart. It can be cleared only after a passed test, and not by an acknowledgement. */
    enabled();
    W.board.leak_v = 30;
    command(PMU_CMD_MOTION_STOP_NOW, 0, 0);
    run_ms(5700);
    W.lx.flags = PMU_HB_DRIVES_OFF;
    run_ms(100);
    CHECK(W.defects == PMU_DEFECT_MOTION_SWITCH);
    app_start(0x000100, 1, 0, W.t);
    run_ms(500);
    const uint8_t lo = PMU_EV_MOTION_SWITCH_DEFECT & 255, hi = PMU_EV_MOTION_SWITCH_DEFECT >> 8;
    CHECK(inhibit() & 1u << PMU_INH_SWITCH_DEFECT);
    run_ms(6000);                                              /* the bus still hangs at 30 V */
    CHECK(command(PMU_CMD_SERVICE_CLEAR, lo, hi)[2] == PMU_CR_REJECTED);
    W.board.leak_v = 0;                                        /* repaired */
    W.board.bus_v = 0;
    app_start(0x000100, 1, 0, W.t);
    run_start();
    command(PMU_CMD_FAULT_ACKNOWLEDGE, 0, 0);
    run_ms(100);
    CHECK((inhibit() & 1u << PMU_INH_SWITCH_DEFECT) && command(PMU_CMD_SERVICE_CLEAR, lo, hi)[2] == PMU_CR_DONE);
    run_ms(100);
    CHECK(inhibit() == 0 && W.defects == 0);
}

static void test_current_checks(void)
{
    /* Partial short beside the drives: planned stop; if the current stays with the gate closed, the main switch opens. */
    enabled();
    W.board.motion_a = 20;
    W.board.other_a = 7;                                       /* 10 A with the base load: still normal */
    run_ms(3000);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.board.other_a = 12;
    run_ms(900);
    CHECK(status()[2] == PMU_MS_ENABLED);
    run_ms(200);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && abs(event_value(PMU_EV_CURRENT_MISMATCH) - 15000) < 150);
    W.board.motion_a = 0;
    W.lx.flags = PMU_HB_ARMS_PARKED | PMU_HB_MOTION_IDLE;
    run_ms(200);
    CHECK(status()[2] == PMU_MS_LOCKED && W.pins.main_hold);
    run_ms(1100);
    CHECK(!W.pins.main_hold && event_value(PMU_EV_POWER_OFF) == PMU_EV_LOCKED_CURRENT);

    /* Broken connection in the current measurement: 25 A of the drives are missing in the reading. */
    enabled();
    W.board.motion_a = 30;
    W.board.imon_lost_a = 25;
    run_ms(1100);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && saw(&W.bus, PMU_EV_CURRENT_MISMATCH));
    enabled();
    W.board.motion_a = 30;
    W.board.imon_lost_a = -12;                                 /* reads too much, or the battery current reads too low */
    run_ms(1100);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && event_value(PMU_EV_CURRENT_MISMATCH) < -8000);

    /* Reverse current. A healthy blocking conducts for less than 0.2 s: nothing to report. */
    enabled();
    W.board.reverse_a = 20;
    run_ms(190);
    W.board.reverse_a = 0;
    run_ms(2000);
    CHECK(!saw(&W.bus, PMU_EV_REVERSE_CURRENT));
    W.board.reverse_a = 2;                                     /* once, 2 A for 1 s: reported with its charge */
    run_ms(1000);
    W.board.reverse_a = 0;
    run_ms(1500);
    CHECK(saw(&W.bus, PMU_EV_REVERSE_CURRENT) && abs(event_value(PMU_EV_REVERSE_CHARGE) - 2000) < 100);
    CHECK(status()[2] == PMU_MS_ENABLED && !saw(&W.bus, PMU_EV_REVERSE_STOP));
    W.board.reverse_a = 1;                                     /* again within ten minutes */
    run_ms(400);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && saw(&W.bus, PMU_EV_REVERSE_STOP));
    enabled();
    W.board.reverse_a = 10;                                    /* more than 3 As in one go */
    run_ms(280);
    CHECK(status()[2] == PMU_MS_ENABLED);
    run_ms(100);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && event_value(PMU_EV_REVERSE_STOP) > 3000);
}

/* One cycle in which the lines pulsed low between two samples; the latch has fallen with them. */
static void pulse(uint16_t lines, bool latch)
{
    W.t += 10;
    if (latch) W.board.armed = false;
    pmu_raw_t r = board_raw(&W.board);
    r.fell = lines;
    pmu_app_step(&W.app, &r, W.t, &W.pins);
    board_step(&W.board, &W.pins, 10);
}

static void test_cause_of_hardware_stop(void)
{
    /* The fault output of the motion gate is low for 0.26 ms, shorter than a cycle. */
    enabled();
    W.board.motion_a = 62;
    run_ms(50);
    W.board.motion_a = 0;                                      /* the gate has already closed */
    pulse(PMU_IN_MOTION_FLT_N, true);
    int32_t i = event_value(PMU_EV_HW_MOTION_OVERCURRENT);
    CHECK(!W.pins.motion_request && i > 61000 && i < 63000);   /* the current before the stop */
    CHECK(!saw(&W.bus, PMU_EV_LATCH_CLEARED) && !saw(&W.bus, PMU_EV_HW_MOTION_UNDERVOLTAGE));

    /* The same line with a low system bus is the undervoltage detector. */
    enabled();
    CHECK(pmu_param_write(&W.app.params, 0x0108, 50, true, 0) == PMU_PS_OK);  /* the hardware is faster here */
    W.board.batt_v = 29.5;
    run_ms(20);
    pulse(PMU_IN_MOTION_FLT_N, true);
    CHECK(saw(&W.bus, PMU_EV_HW_MOTION_UNDERVOLTAGE) && !saw(&W.bus, PMU_EV_HW_MOTION_OVERCURRENT));

    enabled();
    pulse(PMU_IN_PERMIT, true);                                /* contact open for 5 ms: named, clears by itself */
    CHECK(saw(&W.bus, PMU_EV_PERMIT_LOOP_OPEN) && !saw(&W.bus, PMU_EV_LATCH_CLEARED) && !W.pins.motion_request);
    enabled();
    pulse(PMU_IN_CHOP_FAULT_N, true);
    CHECK(saw(&W.bus, PMU_EV_HW_CHOP_FAULT) && !saw(&W.bus, PMU_EV_LATCH_CLEARED));
    enabled();
    pulse(PMU_IN_MAIN_FAULT_N, true);
    CHECK(event_value(PMU_EV_LATCH_CLEARED) == 3 && !saw(&W.bus, PMU_EV_HW_MAIN_FAULT));
    enabled();
    pulse(0, true);
    CHECK(event_value(PMU_EV_LATCH_CLEARED) == 2);
    enabled();
    W.t += 1500;                                               /* the control task stood still */
    uint8_t hb[8] = {W.lx.counter++, PMU_LC_READY, 0, 0, 0, 0, 0, 0};       /* the heartbeats were waiting in the queue */
    tx(PMU_ID_HEARTBEAT, hb);
    pulse(0, true);
    CHECK(event_value(PMU_EV_LATCH_CLEARED) == 4);

    /* A disturbance on a line while the latch holds is no reason to stop. */
    enabled();
    pulse(PMU_IN_MOTION_FLT_N | PMU_IN_PERMIT | PMU_IN_CHOP_FAULT_N | PMU_IN_MAIN_FAULT_N, false);
    run_ms(100);
    CHECK(status()[2] == PMU_MS_ENABLED && !saw(&W.bus, PMU_EV_HW_MOTION_OVERCURRENT));
}

static void test_bus_drop_while_enabled(void)
{
    enabled();
    W.board.gate_drop_v = 3;                                   /* measurement errors of both buses: tolerated */
    run_ms(2000);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.board.gate_drop_v = 7;
    run_ms(10);
    W.board.gate_drop_v = 0;
    run_ms(100);
    CHECK(status()[2] == PMU_MS_ENABLED);
    W.board.gate_drop_v = 7;
    run_ms(50);
    CHECK(status()[2] == PMU_MS_LOCKED && !W.pins.motion_request && event_value(PMU_EV_MOTION_BUS_DROP) > 6500);
    CHECK(inhibit() & 1u << PMU_INH_FAULT_ACK);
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
    run_ms(1000);                                              /* SAVE_ALL at most once per second */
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

static void test_damaged_parameter_copy(void)
{
    /* One stored copy is damaged, the older one was loaded: a person has to look at the settings first. */
    world_init();
    flash_copy_damaged = true;
    app_start(0x000100, 1, 0, W.t);
    run_start();
    CHECK(saw(&W.bus, PMU_EV_PARAM_COPY_DAMAGED) && (inhibit() & 1u << PMU_INH_FAULT_ACK));
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);
    CHECK(command(PMU_CMD_FAULT_ACKNOWLEDGE, 0, 0)[4] == 1);
    run_ms(100);
    CHECK(inhibit() == 0);
    flash_copy_damaged = false;
}

static void test_recorder_in_app(void)
{
    /* A stop (here: heartbeat lost) starts a recording; 5 s later it waits for the flush outside the cycle. */
    memset(rec_flash, 0xFF, sizeof rec_flash);
    world_init();
    W.manual_rec = true;
    /* The new PMU starts with "parameter set missing" (a fault): that is recorded too. */
    run_ms(5100);
    CHECK(W.pins.rec_pending && pmu_app_rec_flush(&W.app, &REC, W.t) == 0);
    CHECK((uint16_t)(rec_flash[0][12] | rec_flash[0][13] << 8) == PMU_EV_PARAM_SET_INVALID);
    W.lx.alive = false;
    run_ms(600);
    CHECK(saw(&W.bus, PMU_EV_HEARTBEAT_LOST) && !W.pins.rec_pending);
    run_ms(5000);
    CHECK(W.pins.rec_pending);
    CHECK(pmu_app_rec_flush(&W.app, &REC, W.t) == 1 && saw(&W.bus, PMU_EV_RECORDING_SAVED));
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
    run_start();
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_ACCEPTED);
    run_ms(600);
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

static bool at_station(void) { return inhibit() & 1u << PMU_INH_STATION; }

static void test_station_in_app(void)
{
    /* FW-95: docked with a full battery. The station only supplies the computer, no charge current tells of it: the
     * drives go off as planned and stay off, because the contacts are live. */
    enabled();
    W.lx.park_ms = 1500;
    W.board.at_station = W.board.no_load = true;               /* no_load: the drives stand still, the gate is still open */
    run_ms(2900);
    CHECK(status()[2] == PMU_MS_ENABLED && !(status()[3] & PMU_RQ_STATION_SUPPLY));
    run_ms(200);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && at_station() && !(inhibit() & 1u << PMU_INH_CHARGING));
    CHECK((status()[3] & PMU_RQ_STATION_SUPPLY) && !(status()[3] & PMU_RQ_CHARGING) && saw(&W.bus, PMU_EV_STATION_SUPPLY));
    run_ms(2000);
    W.board.no_load = false;
    CHECK(status()[2] == PMU_MS_LOCKED && !W.pins.motion_request);
    run_ms(10000);                                             /* the switch test after the stop, the recording */
    CHECK(inhibit() == 1u << PMU_INH_STATION);
    const uint8_t *r = command(PMU_CMD_MOTION_ENABLE, 0, 0);
    CHECK(r[2] == PMU_CR_REJECTED && r[3] == PMU_INH_STATION + 1);

    /* Charging starts and ends there; the computer restarts: locked all the time. */
    for (int k = 0; k < 3; k++) {
        W.board.charge_a = k == 1 ? 2.0 : 0.0;
        W.lx.alive = k != 2;
        run_ms(30000);
        CHECK(at_station() && !W.pins.motion_request && !!(inhibit() & 1u << PMU_INH_CHARGING) == (k == 1));
    }
    W.lx.alive = true;
    run_ms(500);
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[2] == PMU_CR_REJECTED);

    /* It switches off on request of the robot: the battery takes over, after 5 s the drives may be enabled. */
    W.board.at_station = false;
    run_ms(4900);
    CHECK(at_station());
    run_ms(200);
    CHECK(inhibit() == 0 && !(status()[3] & PMU_RQ_STATION_SUPPLY) && status()[2] == PMU_MS_LOCKED);
    CHECK(enable_reaches_enabled());

    /* No idle power-off at the station: the computer stays on. Away from it the time starts anew. */
    fresh();
    CHECK(pmu_param_write(&W.app.params, 0x040B, 1, true, 0) == PMU_PS_OK);
    W.board.at_station = true;
    run_ms(5 * 60000);
    CHECK(W.pins.main_hold && !saw(&W.bus, PMU_EV_IDLE_POWEROFF));
    W.board.at_station = false;
    run_ms(5000 + 59000);
    CHECK(!saw(&W.bus, PMU_EV_IDLE_POWEROFF));
    run_ms(2000);
    CHECK(saw(&W.bus, PMU_EV_IDLE_POWEROFF));

    /* On the bench, set up without the charge sensor, a computer with its own supply does not lock anything. */
    fresh();
    CHECK(pmu_param_write(&W.app.params, 0x0508, 0, true, 0) == PMU_PS_OK);
    W.board.at_station = true;
    run_ms(20000);
    CHECK(inhibit() == 0 && enable_reaches_enabled());
}

static void test_converter_diode(void)
{
    /* FW-97: the diode at J9 is shorted. At the station 42.4 V come back into the system bus; the main switch blocks. */
    fresh();
    W.board.at_station = true;
    W.board.batt_v = 38.0;
    W.board.fed_back_v = 42.4;
    run_ms(4900);
    CHECK(!saw(&W.bus, PMU_EV_CONVERTER_DIODE));
    run_ms(200);
    CHECK(abs(event_value(PMU_EV_CONVERTER_DIODE) - 4400) < 60 && (inhibit() & 1u << PMU_INH_FAULT_ACTIVE));
    /* Away from the station the cause is gone; the robot software may acknowledge and go on. */
    W.board.at_station = false;
    W.board.fed_back_v = 0;
    run_ms(12000);                                             /* the recording of the event is written first */
    CHECK(inhibit() == (1u << PMU_INH_FAULT_ACK | 1u << PMU_INH_FAULT_ACTIVE));
    CHECK(command(PMU_CMD_FAULT_ACKNOWLEDGE, 0, 0)[2] == PMU_CR_DONE);
    run_ms(100);
    CHECK(inhibit() == 0 && enable_reaches_enabled());

    /* Switched off at the station with this fault: the bus stays up, but that is not the main switch, and no defect is
     * stored. Only when the station is gone does the switch get judged; then the PMU goes off as usual. */
    fresh();
    W.board.at_station = true;
    W.board.batt_v = 38.0;
    W.board.fed_back_v = 42.4;
    run_ms(6000);
    power_off();
    run_ms(60000);
    CHECK(!saw(&W.bus, PMU_EV_MAIN_SWITCH_STUCK) && !W.pins.restart_off && W.defects == 0 && W.pins.led_state == PMU_LC_FAULT);
    W.board.fed_back_v = 0;
    run_ms(2300);
    CHECK(!saw(&W.bus, PMU_EV_MAIN_SWITCH_STUCK) && W.pins.restart_off && W.defects == 0);
    /* A main switch that really sticks is still found there: then the battery holds the bus. */
    fresh();
    W.board.at_station = W.board.main_stuck = true;
    power_off();
    run_ms(2300);
    CHECK(saw(&W.bus, PMU_EV_MAIN_SWITCH_STUCK) && W.defects == PMU_DEFECT_MAIN_SWITCH);

    /* A healthy station: nothing, also with the largest error of the uncalibrated bus reading. Braking drives lift the
     * bus as well, but only with motion enabled. A bench supply without a battery is no station. */
    fresh();
    W.board.at_station = true;
    W.board.fed_back_v = 40.9;
    run_ms(20000);
    CHECK(!saw(&W.bus, PMU_EV_CONVERTER_DIODE));
    enabled();
    W.board.fed_back_v = 43.0;
    run_ms(20000);
    CHECK(!saw(&W.bus, PMU_EV_CONVERTER_DIODE) && status()[2] == PMU_MS_ENABLED);
}

/* Counted down to this state of charge, charged while off, switched on with this voltage without load drop. */
static int32_t charged_while_off(int32_t counted, double rest_v, double charge_a, bool cold)
{
    world_init();
    CHECK(pmu_param_write(&W.app.params, 0x010B, 17500, true, 0) == PMU_PS_OK && pmu_params_save(&W.app.params) == PMU_PS_OK);
    W.board.batt_v = 41.2;
    run_ms(10500);
    CHECK(W.app.bat.ref);
    W.app.bat.rel_mams = (int64_t)17500 * (counted - 950) / 1000 * 3600000;
    pmu_bat_save(&W.app.bat, true);
    W.cold = cold;
    W.lx.alive = false;
    W.board.charge_a = charge_a;
    W.board.batt_v = W.board.sys_v = rest_v + charge_a * 0.08 - 3.0 * 0.08;
    W.bus.n_events = 0;
    app_start(0x000100, cold ? 1 : 3, 0, W.t);
    run_ms(1000);
    return pmu_bat_soc(&W.app.bat);
}

static void test_charged_while_off(void)
{
    /* FW-96: 80 % in the battery, 19 % counted. Without the check it would go straight back to the station. */
    int32_t s = charged_while_off(190, 39.3, 0, true);
    CHECK(s >= 696 && s <= 704 && event_value(PMU_EV_SOC_RAISED) >= 188 && !(status()[3] & PMU_RQ_GO_TO_DOCK));
    s = charged_while_off(190, 39.3, 2.0, true);               /* the same while it is still being charged */
    CHECK(s >= 696 && s <= 704);
    s = charged_while_off(190, 39.3, 0, false);                /* a restart of the PMU alone: it has counted all the time */
    CHECK(s >= 188 && s <= 191 && !saw(&W.bus, PMU_EV_SOC_RAISED) && (status()[3] & PMU_RQ_GO_TO_DOCK));
    s = charged_while_off(700, 39.3, 0, true);                 /* counted well: no change */
    CHECK(s >= 698 && s <= 701 && !saw(&W.bus, PMU_EV_SOC_RAISED));
    s = charged_while_off(800, 36.9, 0, true);                 /* counted too much: the voltage stages are the guard for that */
    CHECK(s >= 798 && s <= 801 && !saw(&W.bus, PMU_EV_SOC_RAISED));
}

static void test_bus_calibration(void)
{
    enabled();
    W.board.motion_a = 2;
    W.board.sys_v = W.board.bus_v = 40;
    run_ms(1200);
    int64_t before = pmu_param_get(&W.app.params, PMU_P_SYS_ADC_GAIN_PPM);
    W.board.chop_active = true;                                /* braking: the buses really are higher */
    run_ms(100);
    CHECK(command(PMU_CMD_CALIBRATE_BUS_ADC, 0, 0)[2] == PMU_CR_REJECTED);
    W.board.chop_active = false;
    run_ms(500);
    CHECK(command(PMU_CMD_CALIBRATE_BUS_ADC, 0, 0)[2] == PMU_CR_REJECTED);
    run_ms(2100);
    CHECK(command(PMU_CMD_CALIBRATE_BUS_ADC, 0, 0)[2] == PMU_CR_DONE);
    W.board.main_drop_v = 2.7;                                 /* a main switch that is not fully on is no offset */
    run_ms(100);
    CHECK(command(PMU_CMD_CALIBRATE_BUS_ADC, 0, 0)[2] == PMU_CR_REJECTED);
    W.board.main_drop_v = 0;
    W.board.no_load = true;
    run_ms(100);
    CHECK(command(PMU_CMD_CALIBRATE_BUS_ADC, 0, 0)[2] == PMU_CR_REJECTED);
    CHECK(llabs(pmu_param_get(&W.app.params, PMU_P_SYS_ADC_GAIN_PPM) - before) < 1000);
}

static void test_led_test(void)
{
    fresh();
    CHECK(command(PMU_CMD_LED_TEST, PMU_LC_OPERATING, 200)[2] == PMU_CR_BAD_ARGUMENT);
    CHECK(command(PMU_CMD_LED_TEST, PMU_LC_OPERATING, 5)[2] == PMU_CR_DONE);
    run_ms(100);
    CHECK(W.pins.led_state == PMU_LC_OPERATING);
    W.lx.alive = false;                                        /* green or cyan never without a heartbeat */
    run_ms(700);
    CHECK(W.pins.led_state == PMU_LC_FAULT && command(PMU_CMD_LED_TEST, PMU_LC_READY, 5)[2] == PMU_CR_REJECTED);
    W.lx.alive = true;
    run_ms(200);
    CHECK(command(PMU_CMD_LED_TEST, PMU_LC_OPERATING, 1)[2] == PMU_CR_DONE);
    run_ms(1100);
    CHECK(W.pins.led_state == PMU_LC_READY);
}

static void test_hall_and_soc_in_app(void)
{
    world_init();
    W.board.hall_zero_v = -0.010;                              /* the largest error in the data sheet */
    run_ms(6000);                                              /* the average settles within a few seconds */
    const uint8_t *r = command(PMU_CMD_CALIBRATE_HALL_ZERO, 0, 0);
    CHECK(r[2] == PMU_CR_DONE && pmu_param_get(&W.app.params, PMU_P_HALL_ZERO_MV) == 320);
    run_ms(100);
    CHECK(status()[6] & 0x80);                                 /* calibration is unsaved until SAVE_ALL */

    W.board.hall_zero_v = 0.035;                               /* 0.45 A shown, but the charging plug is out */
    run_ms(8000);
    CHECK(status()[3] & PMU_RQ_CHARGING);
    CHECK(command(PMU_CMD_CALIBRATE_HALL_ZERO, 0, 0)[2] == PMU_CR_REJECTED);
    CHECK(command(PMU_CMD_CALIBRATE_HALL_ZERO, 1, 0)[2] == PMU_CR_DONE);   /* confirmed by a person */
    run_ms(5200);
    CHECK(!(status()[3] & PMU_RQ_CHARGING) && pmu_param_get(&W.app.params, PMU_P_HALL_ZERO_MV) == 365);
    W.board.hall_zero_v = 0.12;                                /* outside the limits of hall_zero_mv: refused */
    run_ms(8000);
    CHECK(command(PMU_CMD_CALIBRATE_HALL_ZERO, 1, 0)[2] == PMU_CR_REJECTED);
    CHECK(pmu_param_get(&W.app.params, PMU_P_HALL_ZERO_MV) == 365);
    W.board.hall_zero_v = 0.035;
    run_ms(8000);

    /* State of charge: unknown until the capacity is set and a full point is seen. */
    const uint8_t *m = W.bus.last[PMU_ID_MEAS_BATTERY - 0x300];
    CHECK((m[6] | m[7] << 8) == PMU_INVALID_U16);
    CHECK(pmu_param_write(&W.app.params, 0x010B, 17500, true, PMU_SRC_PARAM_ACCESS) == PMU_PS_OK);
    W.board.batt_v = 41.2;                                     /* after charging: above soc_full_mv */
    run_ms(10500);
    CHECK((m[6] | m[7] << 8) >= 949 && (m[6] | m[7] << 8) <= 950 && saw(&W.bus, PMU_EV_SOC_SET_FULL));

    /* Sensor cable pulled: charging could not be seen, motion inhibited until the signal is back. */
    W.board.hall_off = true;
    run_ms(300);
    CHECK(saw(&W.bus, PMU_EV_HALL_NO_SIGNAL) && (inhibit() & 1u << PMU_INH_CHARGING) && !(inhibit() & 1u << PMU_INH_FAULT_ACTIVE));
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[3] == PMU_INH_CHARGING + 1);
    W.board.hall_off = false;
    run_ms(300);
    CHECK(!(inhibit() & 1u << PMU_INH_CHARGING));

    /* Too high a voltage on the sensor cable: nothing about the drives, so the arms go down first. */
    enabled();
    W.lx.park_ms = 4000;
    W.board.hall_zero_v = 1.0;
    run_ms(300);
    CHECK(status()[2] == PMU_MS_STOPPING_PLANNED && saw(&W.bus, PMU_EV_HALL_SIGNAL_INVALID));

    /* Robot without the sensor: works after the setting, which only locked drives allow. */
    world_init();
    W.board.hall_off = true;
    run_start();
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[3] == PMU_INH_CHARGING + 1);
    uint8_t q[8] = {PMU_POP_WRITE << 4 | 1, 0, 0x08, 0x05, 0, 0, 0, 0};             /* charge_sensor_present = 0 */
    tx(PMU_ID_PARAM_REQUEST, q);
    CHECK(W.bus.last[PMU_ID_PARAM_REPLY - 0x300][1] == PMU_PS_OK);
    run_ms(6000);                                              /* also the recording of the first event */
    CHECK(inhibit() == 0 && saw(&W.bus, PMU_EV_CHARGE_SENSOR_OFF) && enable_reaches_enabled());
    m = W.bus.last[PMU_ID_MEAS_BATTERY - 0x300];
    CHECK((m[4] | m[5] << 8) == PMU_INVALID_S16);              /* no charge current is shown */
    q[0] = PMU_POP_WRITE << 4 | 2;
    q[4] = 1;
    tx(PMU_ID_PARAM_REQUEST, q);
    CHECK(W.bus.last[PMU_ID_PARAM_REPLY - 0x300][1] == PMU_PS_MOTION_ACTIVE);
}



static void test_inputs_twice(void)
{
    /* A short dip of the supplies pulls the main fault, the permit read-back or the button low for one sample. */
    world_init();
    run_start();
    command(PMU_CMD_MOTION_ENABLE, 0, 0);
    run_ms(600);
    CHECK(status()[2] == PMU_MS_ENABLED);
    step_inputs(PMU_IN_MAIN_FAULT_N | PMU_IN_PERMIT | PMU_IN_BUTTON_INT_N);
    run_ms(100);
    CHECK(status()[2] == PMU_MS_ENABLED && !saw(&W.bus, PMU_EV_HW_MAIN_FAULT) && !saw(&W.bus, PMU_EV_PERMIT_LOOP_OPEN));
    CHECK(!saw(&W.bus, PMU_EV_BUTTON_SHUTDOWN));
    step_inputs(PMU_IN_MAIN_FAULT_N);                          /* two equal samples count */
    step_inputs(PMU_IN_MAIN_FAULT_N);
    CHECK(saw(&W.bus, PMU_EV_HW_MAIN_FAULT) && !W.pins.motion_request);
}

static void test_open_sensor(void)
{
    /* A broken wire of TH20 or TH21 drives the converter to its end: a fault, not "very cold". */
    world_init();
    run_start();
    CHECK(inhibit() == 0);
    for (int i = 0; i < 220; i++) {
        W.t += 10;
        pmu_raw_t r = board_raw(&W.board);
        r.adc_th20_mv = PMU_ADC_OVERRANGE;
        pmu_app_step(&W.app, &r, W.t, &W.pins);
    }
    CHECK(saw(&W.bus, PMU_EV_T_SENSOR_INVALID) && !W.pins.motion_request);
}

/* ---- firmware update over CAN ---------------------------------------------------------------------------------- */
#define SLOT 65536u
static struct { uint8_t slot[SLOT]; uint32_t size; bool selected, confirmed; int cancels, begins; bool fail_write; } OTA;
static bool ota_begin(void *c, uint32_t n) { (void)c; memset(OTA.slot, 0xFF, SLOT); OTA.size = n; OTA.selected = false; OTA.begins++; return true; }
static bool ota_write(void *c, uint32_t o, const uint8_t *d, uint32_t n)
{
    (void)c;
    if (OTA.fail_write) return false;
    memcpy(OTA.slot + o, d, n);
    return true;
}
static bool ota_finish(void *c) { (void)c; return OTA.slot[0] == 0xE9; }                /* ESP-IDF image magic */
static bool ota_select(void *c) { (void)c; OTA.selected = true; return true; }
static void ota_cancel(void *c) { (void)c; OTA.selected = false; OTA.cancels++; }
static bool ota_confirm(void *c) { (void)c; OTA.confirmed = true; return true; }
static const pmu_update_port_t PORT = {SLOT, ota_begin, ota_write, ota_finish, ota_select, ota_cancel, ota_confirm, NULL};

/* Linux side of ISO-TP: request out (first frame, wait for flow control, consecutive frames), response in. */
static uint16_t bulk(const uint8_t *q, uint16_t len, uint8_t *resp, uint32_t timeout_ms)
{
    W.bus.n_tp = 0;
    uint8_t f[8];
    if (len <= 7) {
        memset(f, 0xCC, 8);
        f[0] = (uint8_t)len;
        memcpy(f + 1, q, len);
        tx(PMU_ID_ISOTP_REQUEST, f);
    } else {
        memset(f, 0xCC, 8);
        f[0] = (uint8_t)(0x10 | len >> 8);
        f[1] = (uint8_t)len;
        memcpy(f + 2, q, 6);
        tx(PMU_ID_ISOTP_REQUEST, f);
        if (W.bus.n_tp != 1 || W.bus.tp[0][0] != 0x30) return 0;                 /* flow control from the PMU */
        W.bus.n_tp = 0;
        for (uint16_t sent = 6, sn = 1; sent < len; sn++) {
            uint16_t n = (uint16_t)(len - sent < 7 ? len - sent : 7);
            memset(f, 0xCC, 8);
            f[0] = (uint8_t)(0x20 | (sn & 15));
            memcpy(f + 1, q + sent, n);
            tx(PMU_ID_ISOTP_REQUEST, f);
            sent = (uint16_t)(sent + n);
        }
    }
    uint16_t want = 0, got = 0;
    int used = 0;
    for (uint32_t waited = 0; waited <= timeout_ms; waited += 10) {
        for (; used < W.bus.n_tp; used++) {
            const uint8_t *g = W.bus.tp[used];
            uint8_t type = g[0] >> 4;
            if (type == 0) { memcpy(resp, g + 1, g[0] & 15); return g[0] & 15; }
            if (type == 1) {
                want = (uint16_t)((g[0] & 15) << 8 | g[1]);
                memcpy(resp, g + 2, 6);
                got = 6;
                uint8_t fc[8] = {0x30, 0, 0, 0xCC, 0xCC, 0xCC, 0xCC, 0xCC};
                tx(PMU_ID_ISOTP_REQUEST, fc);
            } else if (type == 2 && want) {
                uint16_t n = (uint16_t)(want - got < 7 ? want - got : 7);
                memcpy(resp + got, g + 1, n);
                got = (uint16_t)(got + n);
                if (got == want) return want;
            }
        }
        run_ms(10);
    }
    return 0;
}

static uint8_t RESP[PMU_ISOTP_MAX];
static uint8_t IMAGE[20000];
static uint8_t image_sha[32];

static uint8_t begin(uint32_t size, const uint8_t sha[32], uint32_t version)
{
    uint8_t q[41] = {0x10};
    memcpy(q + 1, &size, 4);                   /* host is little endian like the bus */
    memcpy(q + 5, sha, 32);
    memcpy(q + 37, &version, 4);
    return bulk(q, 41, RESP, 1000) == 2 && RESP[0] == 0x90 ? RESP[1] : 0xEE;
}
static uint8_t data(uint32_t offset, const uint8_t *d, uint16_t n, uint32_t *next)
{
    static uint8_t q[4093];
    q[0] = 0x11;
    memcpy(q + 1, &offset, 4);
    memcpy(q + 5, d, n);
    if (bulk(q, (uint16_t)(n + 5), RESP, 1000) != 6 || RESP[0] != 0x91) return 0xEE;
    memcpy(next, RESP + 2, 4);
    return RESP[1];
}
static uint8_t simple(uint8_t svc)
{
    uint8_t q[1] = {svc};
    return bulk(q, 1, RESP, 1000) == 2 && RESP[0] == (svc | 0x80) ? RESP[1] : 0xEE;
}
static bool transfer_all(void)
{
    uint32_t next = 0;
    for (uint32_t o = 0; o < sizeof IMAGE; o += 4088) {
        uint16_t n = (uint16_t)(sizeof IMAGE - o < 4088 ? sizeof IMAGE - o : 4088);
        if (data(o, IMAGE + o, n, &next) != 0 || next != o + n) return false;
    }
    return true;
}
static void make_image(void)
{
    for (uint32_t i = 0; i < sizeof IMAGE; i++) IMAGE[i] = (uint8_t)(i * 7 + 3);
    IMAGE[0] = 0xE9;
    pmu_sha256_t s;
    pmu_sha256_init(&s);
    pmu_sha256_update(&s, IMAGE, sizeof IMAGE);
    pmu_sha256_final(&s, image_sha);
}

/* Restart of the ESP32: flash (parameters, logs, battery record) and the board stay, RAM starts over. */
static void reboot(uint32_t version, uint8_t boot, uint32_t other)
{
    W.bus.n_events = 0;
    app_start(version, 3, 0, W.t);
    pmu_app_set_update(&W.app, &PORT, boot, other);
}

static void test_bulk_reads(void)
{
    world_init();
    pmu_app_set_update(&W.app, &PORT, PMU_BOOT_NORMAL, 0);
    run_ms(300);
    uint16_t n = bulk((const uint8_t[]){0x02}, 1, RESP, 500);                     /* LOG_INFO */
    uint32_t oldest, newest;
    memcpy(&oldest, RESP + 2, 4);
    memcpy(&newest, RESP + 6, 4);
    CHECK(n == 12 && RESP[0] == 0x82 && RESP[1] == 0 && oldest == 1 && newest >= 3 && (RESP[10] | RESP[11] << 8) == 64);
    uint8_t q[6] = {0x03, 1, 0, 0, 0, 120};                                        /* LOG_READ from 1 */
    n = bulk(q, 6, RESP, 500);
    CHECK(n == 3 + 32u * RESP[2] && RESP[0] == 0x83 && RESP[1] == 0 && RESP[2] == newest);
    CHECK((RESP[3 + 12] | RESP[3 + 13] << 8) == PMU_EV_POWER_ON);                  /* first entry: power on */
    q[1] = 0;
    CHECK(bulk(q, 6, RESP, 500) == 3 && RESP[1] == 1);                             /* sequence 0 does not exist */
    n = bulk((const uint8_t[]){0x01}, 1, RESP, 1000);                              /* PARAM_TABLE */
    CHECK(n == 4 + 11u * PMU_PARAM_COUNT && (RESP[2] | RESP[3] << 8) == PMU_PARAM_COUNT && RESP[4] == 0x01 && RESP[5] == 0x00);
    CHECK(bulk((const uint8_t[]){0x55}, 1, RESP, 500) == 2 && RESP[1] == 0x7F);
}

static void test_update_transfer(void)
{
    world_init();
    memset(&OTA, 0, sizeof OTA);
    make_image();
    pmu_app_set_update(&W.app, &PORT, PMU_BOOT_NORMAL, 0);
    run_start();
    command(PMU_CMD_MOTION_ENABLE, 0, 0);
    run_ms(600);
    CHECK(status()[2] == PMU_MS_ENABLED);
    CHECK(begin(sizeof IMAGE, image_sha, 0x00010200) == PMU_US_NOT_LOCKED);        /* FW-82: motion runs */
    command(PMU_CMD_MOTION_STOP_PLANNED, 0, 0);
    W.lx.flags = PMU_HB_ARMS_PARKED | PMU_HB_MOTION_IDLE;
    run_ms(2700);
    CHECK(status()[2] == PMU_MS_LOCKED && inhibit() == 0);
    W.lx.flags = PMU_HB_MOTION_IDLE;                                               /* the drives have been used: the arms */
    run_ms(200);                                                                   /* must be reported as parked */
    CHECK(begin(sizeof IMAGE, image_sha, 0x00010200) == PMU_US_NOT_LOCKED);
    W.lx.flags = PMU_HB_ARMS_PARKED | PMU_HB_MOTION_IDLE;
    run_ms(200);
    CHECK(begin(SLOT + 1, image_sha, 0x00010200) == PMU_US_TOO_LARGE);
    CHECK(simple(0x12) == PMU_US_SEQUENCE);                                        /* END without BEGIN */

    /* Wrong checksum: transfer completes, END refuses, nothing selected. */
    uint8_t wrong[32];
    memcpy(wrong, image_sha, 32);
    wrong[0] ^= 1;
    CHECK(begin(sizeof IMAGE, wrong, 0x00010200) == PMU_US_OK && saw(&W.bus, PMU_EV_UPDATE_STARTED));
    CHECK(command(PMU_CMD_MOTION_ENABLE, 0, 0)[3] == PMU_INH_UPDATE + 1);   /* refused at once, before the next cycle */
    run_ms(20);
    CHECK(inhibit() & 1u << PMU_INH_UPDATE);
    CHECK(begin(sizeof IMAGE, image_sha, 0x00010200) == PMU_US_BUSY);
    uint32_t next = 0;
    CHECK(data(4088, IMAGE + 4088, 100, &next) == PMU_US_SEQUENCE && next == 0);   /* gap: PMU names the offset */
    CHECK(simple(0x12) == PMU_US_SEQUENCE);                                        /* not complete yet */
    CHECK(transfer_all());
    CHECK(data(0, IMAGE, 10, &next) == PMU_US_SEQUENCE && next == sizeof IMAGE);   /* repeated block: refused */
    CHECK(simple(0x12) == PMU_US_SHA_MISMATCH && event_value(PMU_EV_UPDATE_FAILED) == PMU_UF_SHA && !OTA.selected);
    run_ms(100);
    CHECK(!(inhibit() & 1u << PMU_INH_UPDATE));

    /* Not an ESP32 image. */
    IMAGE[0] = 0x00;
    pmu_sha256_t s;
    uint8_t sha0[32];
    pmu_sha256_init(&s);
    pmu_sha256_update(&s, IMAGE, sizeof IMAGE);
    pmu_sha256_final(&s, sha0);
    CHECK(begin(sizeof IMAGE, sha0, 0x00010200) == PMU_US_OK && transfer_all());
    CHECK(simple(0x12) == PMU_US_INVALID_IMAGE && event_value(PMU_EV_UPDATE_FAILED) == PMU_UF_INVALID);
    make_image();

    /* Abort, and a transfer that Linux abandons. */
    CHECK(begin(sizeof IMAGE, image_sha, 0x00010200) == PMU_US_OK && data(0, IMAGE, 4088, &next) == PMU_US_OK);
    CHECK(simple(0x13) == PMU_US_OK && event_value(PMU_EV_UPDATE_FAILED) == PMU_UF_ABORTED);
    CHECK(begin(sizeof IMAGE, image_sha, 0x00010200) == PMU_US_OK);
    int cancels = OTA.cancels;
    run_ms(PMU_UPDATE_IDLE_MS + 100);
    CHECK(event_value(PMU_EV_UPDATE_FAILED) == PMU_UF_TIMEOUT && OTA.cancels == cancels + 1);
    CHECK(!(inhibit() & 1u << PMU_INH_UPDATE));

    /* Flash error while writing. */
    CHECK(begin(sizeof IMAGE, image_sha, 0x00010200) == PMU_US_OK);
    OTA.fail_write = true;
    CHECK(data(0, IMAGE, 4088, &next) == PMU_US_FLASH && event_value(PMU_EV_UPDATE_FAILED) == PMU_UF_FLASH);
    OTA.fail_write = false;

    /* Good transfer: installed and selected, motion stays inhibited until the restart. */
    CHECK(begin(sizeof IMAGE, image_sha, 0x00010200) == PMU_US_OK && transfer_all());
    CHECK(simple(0x12) == PMU_US_OK && OTA.selected && !memcmp(OTA.slot, IMAGE, sizeof IMAGE));
    CHECK(event_value(PMU_EV_UPDATE_INSTALLED) == 0x00010200);
    run_ms(100);
    CHECK((inhibit() & 1u << PMU_INH_UPDATE) && (status()[1] & 0x0F) == PMU_ST_UPDATING);
    CHECK(command(PMU_CMD_PMU_RESTART, 0, 0)[2] == PMU_CR_DONE);
    run_ms(10);
    CHECK(W.pins.restart_requested && W.pins.main_hold);                  /* FW-83: self-hold kept for the restart */
}

static void test_update_before_first_motion(void)
{
    /* No power for the drives since the start: the joints cannot report anything, the update is accepted anyway. */
    world_init();
    memset(&OTA, 0, sizeof OTA);
    make_image();
    pmu_app_set_update(&W.app, &PORT, PMU_BOOT_NORMAL, 0);
    W.lx.state = PMU_LC_SELF_TEST;
    run_ms(500);
    CHECK(W.lx.flags == 0 && begin(sizeof IMAGE, image_sha, 0x00010200) == PMU_US_OK);
}

static void test_update_confirm_and_rollback(void)
{
    /* The new image starts pending verification: motion inhibited, confirmation after the self-test. */
    world_init();
    memset(&OTA, 0, sizeof OTA);
    W.lx.flags = PMU_HB_ARMS_PARKED | PMU_HB_MOTION_IDLE;
    reboot(0x00010200, PMU_BOOT_PENDING_VERIFY, 0);
    W.lx.alive = false;
    run_ms(1000);
    CHECK(command(PMU_CMD_UPDATE_CONFIRM, 0, 0)[2] == PMU_CR_REJECTED);              /* self-test: no heartbeat */
    W.lx.alive = true;
    run_ms(500);
    CHECK((inhibit() & 1u << PMU_INH_UPDATE) && pmu_param_get(&W.app.params, PMU_P_FIRMWARE_VERSION) == 0x00010200);
    CHECK(command(PMU_CMD_UPDATE_CONFIRM, 0, 0)[2] == PMU_CR_ACCEPTED);
    run_ms(50);
    CHECK(OTA.confirmed && event_value(PMU_EV_UPDATE_CONFIRMED) == 0x00010200 && !W.pins.rollback);
    CHECK(!(inhibit() & 1u << PMU_INH_UPDATE));
    CHECK(command(PMU_CMD_UPDATE_CONFIRM, 0, 0)[2] == PMU_CR_DONE);                  /* nothing left to confirm */
    run_ms(200000);
    CHECK(!W.pins.rollback);

    /* No confirmation within update_confirm_s (120 s): restart into the previous image. */
    reboot(0x00010300, PMU_BOOT_PENDING_VERIFY, 0);
    run_ms(119000);
    CHECK(!W.pins.rollback && (inhibit() & 1u << PMU_INH_UPDATE));
    run_ms(1100);
    CHECK(W.pins.rollback && W.pins.main_hold);
    CHECK(command(PMU_CMD_UPDATE_CONFIRM, 0, 0)[2] == PMU_CR_REJECTED);              /* too late */
    reboot(0x00010200, PMU_BOOT_AFTER_ROLLBACK, 0x00010300);
    run_ms(100);
    CHECK(event_value(PMU_EV_UPDATE_ROLLED_BACK) == 0x00010300 && !(inhibit() & 1u << PMU_INH_UPDATE));
    CHECK(pmu_param_get(&W.app.params, PMU_P_FIRMWARE_VERSION) == 0x00010200);
}


static void test_recorder_reads(void)
{
    /* REC_LIST, REC_READ, TREND_INFO and TREND_READ over ISO-TP (contracts/hardware/pmu-recorder.md). */
    memset(rec_flash, 0xFF, sizeof rec_flash);
    world_init();
    W.manual_rec = true;
    pmu_app_set_recordings(&W.app, &REC);
    CHECK(bulk((const uint8_t[]){0x04}, 1, RESP, 500) == 3 && RESP[0] == 0x84 && RESP[2] == 0);
    run_ms(5100);
    CHECK(pmu_app_rec_flush(&W.app, &REC, W.t) == 0);
    uint16_t n = bulk((const uint8_t[]){0x04}, 1, RESP, 500);
    uint16_t code;
    uint32_t seq, size;
    memcpy(&seq, RESP + 4, 4);
    memcpy(&code, RESP + 8, 2);
    memcpy(&size, RESP + 14, 4);
    CHECK(n == 18 && RESP[2] == 1 && RESP[3] == 0 && code == PMU_EV_PARAM_SET_INVALID && seq >= 1);
    CHECK(size > PMU_REC_HEADER_SIZE && size <= PMU_REC_IMAGE_MAX);
    static uint8_t img[65536];
    bool ok = true;
    for (uint32_t got = 0; got < size;) {
        uint16_t want = (uint16_t)(size - got < 4000 ? size - got : 4000);
        uint8_t q[8] = {0x05, 0};
        memcpy(q + 2, &got, 4);
        memcpy(q + 6, &want, 2);
        n = bulk(q, 8, RESP, 1000);
        ok = ok && n == 2 + want && RESP[0] == 0x85 && RESP[1] == 0;
        memcpy(img + got, RESP + 2, want);
        got += want;
    }
    uint32_t crc;
    memcpy(&crc, img + 48, 4);
    CHECK(ok && !memcmp(img, rec_flash[0], size) && crc == pmu_crc32(img + PMU_REC_HEADER_SIZE, size - PMU_REC_HEADER_SIZE));
    uint8_t q[8] = {0x05, 0};
    uint32_t off = size - 10;
    uint16_t want = 20;
    memcpy(q + 2, &off, 4);
    memcpy(q + 6, &want, 2);
    CHECK(bulk(q, 8, RESP, 500) == 2 && RESP[1] == 1);                              /* past the end */
    q[1] = 1;
    off = 0;
    memcpy(q + 2, &off, 4);
    CHECK(bulk(q, 8, RESP, 500) == 2 && RESP[1] == 1);                              /* empty slot */

    run_ms(20000);                                                                  /* trend every 10 s */
    n = bulk((const uint8_t[]){0x06}, 1, RESP, 500);
    uint32_t oldest, newest, cap;
    memcpy(&oldest, RESP + 2, 4);
    memcpy(&newest, RESP + 6, 4);
    memcpy(&cap, RESP + 10, 4);
    CHECK(n == 16 && RESP[0] == 0x86 && oldest == 1 && newest >= 2 && cap == 64 && (RESP[14] | RESP[15] << 8) == 10);
    uint8_t tq[6] = {0x07, 1, 0, 0, 0, 120};
    n = bulk(tq, 6, RESP, 1000);
    uint32_t s2;
    memcpy(&s2, RESP + 3 + 32, 4);
    CHECK(n == 3 + 32u * newest && RESP[2] == newest && s2 == 2);
}


static void test_linux_lost_poweroff(void)
{
    /* Decision 2026-12-19: without a heartbeat for linux_lost_poweroff_min (10 min) the PMU switches off. */
    world_init();
    run_ms(2000);
    W.lx.alive = false;                                        /* Linux crashes */
    run_ms(60000);                                             /* a restart of Linux takes about this long */
    CHECK(W.pins.main_hold && W.pins.led_state == PMU_LC_FAULT && !saw(&W.bus, PMU_EV_LINUX_LOST_POWEROFF));
    W.lx.alive = true;                                         /* Linux is back: the clock starts again */
    run_ms(2000);
    W.lx.alive = false;
    run_ms(9 * 60000);
    CHECK(W.pins.main_hold && !saw(&W.bus, PMU_EV_LINUX_LOST_POWEROFF));
    run_ms(60000 + 600);                                       /* heartbeat counts as lost 0.5 s after the last one */
    CHECK(saw(&W.bus, PMU_EV_LINUX_LOST_POWEROFF) && W.pins.main_hold);   /* shutdown started */
    run_ms(10000);                                             /* poweroff_after_ready_ms, nobody to wait for */
    CHECK(!W.pins.main_hold && saw(&W.bus, PMU_EV_POWER_OFF));
}

int main(int argc, char **argv)
{
    if (argc > 1) {                                            /* test_app <minutes>: only the random runs, beside the others */
        test_random_runs((uint32_t)atoi(argv[1]));
        printf("%d checks, %d failures\n", checks, failures);
        return failures ? EXIT_FAILURE : EXIT_SUCCESS;
    }
    test_start_enable_planned_stop();
    test_arms_first();
    test_current_too_high();
    test_empty_battery_under_load();
    test_old_parked_report();
    test_enable_after_start();
    test_restart_after_crash();
    test_latch_chain();
    test_main_switch_after_power_off();
    test_start_with_weak_battery();
    test_warning_before_enable();
    test_lock_after_standstill();
    test_button_held();
    test_heartbeat_and_permit_loss();
    test_cover_and_release();
    test_arms_hold_without_computer();
    test_computer_comes_back();
    test_hold_ends();
    test_drive_switch_on();
    test_drive_stop();
    test_drive_switch_fails();
    test_chopper_missing();
    test_enable_on_short();
    test_chopper_supervision();
    test_idle_current_and_ack();
    test_switch_defect();
    test_switch_partly_shorted();
    test_bus_drop_while_enabled();
    test_cause_of_hardware_stop();
    test_current_checks();
    test_param_over_can();
    test_damaged_parameter_copy();
    test_recorder_in_app();
    test_charging_in_app();
    test_station_in_app();
    test_converter_diode();
    test_charged_while_off();
    test_hall_and_soc_in_app();
    test_bus_calibration();
    test_led_test();
    test_inputs_twice();
    test_open_sensor();
    test_bulk_reads();
    test_update_transfer();
    test_update_before_first_motion();
    test_update_confirm_and_rollback();
    test_recorder_reads();
    test_linux_lost_poweroff();
    printf("%d checks, %d failures\n", checks, failures);
    return failures ? EXIT_FAILURE : EXIT_SUCCESS;
}
