#include "pmu/app.h"

#include <string.h>

#define P(name) ((int32_t)pmu_param_get(&a->params, PMU_P_##name))
#define VALID(v) ((v) != PMU_MEAS_INVALID)
#define PMU_CAL_MIN_MA 500           /* FW-34: calibrate the bus readings only at small current, not while braking */
#define PMU_CAL_MAX_MA 10000
#define PMU_CAL_MAX_OFF_MV 2500
#define PMU_LED_TEST_MAX_S 10
#define STATUS_MIN_GAP_MS 10u

static void send(pmu_app_t *a, uint16_t id, const uint8_t f[8])
{
    if (a->send) a->send(a->send_ctx, id, f);
}

static void notify(void *ctx, uint16_t code, uint8_t sev, uint32_t seq, int32_t value)
{
    pmu_app_t *a = ctx;
    uint8_t f[8];
    pmu_encode_event(code, sev, seq, value, f);
    send(a, PMU_ID_EVENT, f);
    if (code != PMU_EV_RECORDING_SAVED && code != PMU_EV_RECORDING_FAILED && !a->restoring)
        pmu_rec_trigger(&a->rec, code, sev, seq, pmu_ev_unix_s(&a->ev, a->now), (uint8_t)P(REC_TRIGGER_SEVERITY), a->now);
}

static void isotp_out(void *ctx, const uint8_t f[8]) { send(ctx, PMU_ID_ISOTP_RESPONSE, f); }

static void param_log(void *ctx, uint16_t id, int64_t old_value, int64_t new_value, uint8_t source)
{
    pmu_app_t *a = ctx;
    pmu_ev_log_param(&a->ev, id, old_value, new_value, source, source != PMU_SRC_RESTORE, a->now);
}

static const uint16_t DEFECT_EVENT[] = {PMU_EV_MOTION_SWITCH_DEFECT, PMU_EV_MAIN_SWITCH_STUCK};   /* bit = index */

/* Stores a new or cleared defect at once: the PMU may switch off in the next cycle. */
static void store_defects(pmu_app_t *a)
{
    uint32_t flags = 0;
    for (size_t i = 0; i < sizeof DEFECT_EVENT / sizeof DEFECT_EVENT[0]; i++)
        if (pmu_ev_active(&a->ev, DEFECT_EVENT[i])) flags |= 1u << i;
    if (flags == a->defects) return;
    a->defects = flags;
    if (a->defect_store.save) a->defect_store.save(a->defect_store.ctx, flags);
}

void pmu_app_init(pmu_app_t *a, const pmu_app_config_t *cfg, uint32_t now)
{
    memset(a, 0, sizeof *a);
    pmu_rec_init(&a->rec, cfg->trend, cfg->firmware_version, PMU_PARAM_TABLE_CRC32, now);
    a->send = cfg->send;
    a->send_ctx = cfg->send_ctx;
    a->now = a->start_ms = a->last_step_ms = now;
    a->button_prev = true;
    a->in_prev_raw = a->in_settled = PMU_IN_IDLE;
    for (int k = 0; k < 3; k++) a->past_motion_ma[k] = a->past_sys_mv[k] = PMU_MEAS_INVALID;
    /* Commands that arrive before the first control step find these reasons, not an empty list. */
    a->inhibit = 1u << PMU_INH_NO_HEARTBEAT | 1u << PMU_INH_START_DELAY;
    a->was_locked = true;
    a->wdi_pause = true;                 /* after a crash the latch may still be set */
    a->wdi_pause_ms = now;
    pmu_ev_init(&a->ev, cfg->log, notify, a);
    pmu_params_init(&a->params, cfg->params, param_log, a);
    pmu_params_set_info(&a->params, PMU_P_FIRMWARE_VERSION, cfg->firmware_version);
    pmu_param_service_init(&a->psvc, now);
    pmu_monitor_init(&a->mon, now);
    pmu_cur_init(&a->cur, now);
    if (cfg->off) pmu_lc_init_off(&a->lc, now);
    else pmu_lc_init(&a->lc, now);
    a->lc.start_check = cfg->cold_start && !cfg->off;
    pmu_mo_init(&a->mo, now);
    pmu_hb_init(&a->hb);
    pmu_bat_init(&a->bat, cfg->battery, now);
    pmu_isotp_init(&a->tp, isotp_out, a);
    pmu_up_init(&a->up, cfg->firmware_version);
    pmu_ev_log(&a->ev, PMU_EV_POWER_ON, cfg->reset_reason, now);
    a->defect_store = cfg->defects;
    a->defects = cfg->defects.load ? cfg->defects.load(cfg->defects.ctx) : 0;
    a->restoring = true;                                       /* known defects: no new recording for them */
    for (size_t i = 0; i < sizeof DEFECT_EVENT / sizeof DEFECT_EVENT[0]; i++)
        if (a->defects & 1u << i) pmu_ev_restore(&a->ev, DEFECT_EVENT[i], 0, now);
    a->restoring = false;
    if (cfg->crash_count >= PMU_CRASH_LIMIT) pmu_ev_set(&a->ev, PMU_EV_FIRMWARE_CRASHES, true, cfg->crash_count, now);
    for (uint16_t i = 0; i < a->params.migrated_count && i < PMU_PARAM_REPLACED_MAX; i++)
        pmu_ev_log(&a->ev, PMU_EV_PARAM_DEFAULTS_RESTORED, a->params.replaced[i], now);
    if (a->params.copy_damaged) {
        pmu_ev_set(&a->ev, PMU_EV_PARAM_COPY_DAMAGED, true, (int32_t)a->params.revision, now);
        pmu_ev_set(&a->ev, PMU_EV_PARAM_COPY_DAMAGED, false, (int32_t)a->params.revision, now);
    }
}

static int32_t vmax(const pmu_meas_t *x)
{
    int32_t m = PMU_MEAS_INVALID;
    if (VALID(x->batt_mv) && x->batt_mv > m) m = x->batt_mv;
    if (VALID(x->sys_mv) && x->sys_mv > m) m = x->sys_mv;
    if (VALID(x->motion_mv) && x->motion_mv > m) m = x->motion_mv;
    return m;
}

/* Both bus readings are set to the INA228 value, or none of them. Conditions: motion enabled, some current so that both
 * switches conduct, but no braking (the buses would really be higher), and both readings already roughly right: a
 * larger deviation is a fault that a calibration would hide. */
static uint8_t calibrate_bus(pmu_app_t *a, uint8_t *reason, uint32_t *detail)
{
    const pmu_meas_t *x = &a->meas;
    *reason = PMU_REASON_STATE;
    if (!pmu_mo_open(&a->mo) || !VALID(x->batt_mv) || !VALID(x->batt_ma) || !VALID(x->sys_mv) || !VALID(x->motion_mv) ||
        x->batt_ma < PMU_CAL_MIN_MA || x->batt_ma > PMU_CAL_MAX_MA || a->chop_on_last_s || a->chop_on_ms ||
        x->sys_mv - x->batt_mv > PMU_CAL_MAX_OFF_MV || x->batt_mv - x->sys_mv > PMU_CAL_MAX_OFF_MV ||
        x->motion_mv - x->batt_mv > PMU_CAL_MAX_OFF_MV || x->batt_mv - x->motion_mv > PMU_CAL_MAX_OFF_MV)
        return PMU_CR_REJECTED;
    int64_t g_sys = ((int64_t)x->batt_mv - P(SYS_ADC_OFFSET_MV)) * 1000000000 /
                    ((int64_t)a->raw.adc_sys_mv * PMU_BUS_DIVIDER_E3);
    int64_t g_mot = ((int64_t)x->batt_mv - P(MOTION_ADC_OFFSET_MV)) * 1000000000 /
                    ((int64_t)a->raw.adc_motion_mv * PMU_BUS_DIVIDER_E3);
    int64_t old = P(SYS_ADC_GAIN_PPM);
    pmu_param_status_t s1 = pmu_param_write(&a->params, 0x0601, g_sys, true, PMU_SRC_CALIBRATION);
    pmu_param_status_t s2 = s1 == PMU_PS_OK ? pmu_param_write(&a->params, 0x0603, g_mot, true, PMU_SRC_CALIBRATION) : PMU_PS_OK;
    if (s2 != PMU_PS_OK) pmu_param_write(&a->params, 0x0601, old, true, PMU_SRC_CALIBRATION);
    *detail = (uint32_t)s1 | ((uint32_t)s2 << 8);
    if (s1 != PMU_PS_OK || s2 != PMU_PS_OK) return PMU_CR_REJECTED;
    *reason = 0;
    return PMU_CR_DONE;
}

/* FW-74: the chopper control is supplied from the motion bus. The motion module waits for its ready signal before it
 * reports ENABLED. While the gate is open, missing times add up and fade ten times slower, and five losses in 10 s
 * count as well: an overloaded supply makes the signal flicker, and every gap leaves the bus without a brake. */
static bool chopper_lost(pmu_app_t *a, bool ready, uint32_t now, uint32_t dt)
{
    bool open = pmu_mo_open(&a->mo);
    if (!open) {
        a->chop_missing = 0;
        a->chop_drops = 0;
    } else if (!ready) {
        a->chop_missing += 10u * dt;
        if (a->chop_ready_prev) {
            a->chop_drop_ms[a->chop_drop_next] = now;
            a->chop_drop_next = (uint8_t)((a->chop_drop_next + 1) % PMU_CHOP_DROPS);
            if (a->chop_drops < PMU_CHOP_DROPS) a->chop_drops++;
        }
    } else {
        a->chop_missing -= a->chop_missing < dt ? a->chop_missing : dt;
    }
    a->chop_ready_prev = ready;
    /* the entry to be overwritten next is the oldest of the last five */
    bool flicker = a->chop_drops == PMU_CHOP_DROPS && (uint32_t)(now - a->chop_drop_ms[a->chop_drop_next]) <= PMU_CHOP_DROPS_MS;
    return open && (flicker || a->chop_missing >= 10u * (uint32_t)P(CHOP_READY_WAIT_MS));
}

/* Input levels for the logic: MAIN_FAULT_N, MOTION_PERMIT and the button count only after two equal samples, because
 * a short dip of the supplies pulls them low without a fault. An open permit loop that has already cleared the
 * latch while the gate is open counts at once. MEAS_IO and the recorder keep the raw levels. */
#define PMU_IN_TWICE (PMU_IN_MAIN_FAULT_N | PMU_IN_PERMIT | PMU_IN_BUTTON_INT_N)
static uint16_t settle_inputs(pmu_app_t *a, uint16_t raw)
{
    uint16_t same = (uint16_t)~(raw ^ a->in_prev_raw);
    if (a->mo.out_request && !(raw & PMU_IN_MOTION_ARMED)) same |= PMU_IN_PERMIT;
    a->in_prev_raw = raw;
    uint16_t take = (uint16_t)(~PMU_IN_TWICE | same);
    a->in_settled = (uint16_t)((raw & take) | (a->in_settled & ~take));
    return a->in_settled;
}

/* Self-test of a new image before UPDATE_CONFIRM is accepted (FW-83): Linux heartbeat received, battery
 * measurement working, parameter set valid, event log writable. */
static bool self_test_ok(pmu_app_t *a)
{
    return pmu_hb_valid(&a->hb, a->now, (uint32_t)P(HEARTBEAT_STALE_MS)) && VALID(a->meas.batt_mv) &&
           pmu_params_set_valid(&a->params) && a->ev.log_write_errors == 0;
}

/* What the last heartbeat that knew it said about the wheels; without one they count as moving. */
static bool base_moving(const pmu_app_t *a) { return !(a->known_flags & PMU_HB_MOTION_IDLE); }

static bool led_test_refused(const pmu_app_t *a)
{
    return a->lc.shutting_down || a->lc.out.released || a->lc.out.led_state == PMU_LC_FAULT ||
           !pmu_hb_valid(&a->hb, a->now, (uint32_t)P(HEARTBEAT_STALE_MS));
}

static void handle_command(pmu_app_t *a, const uint8_t d[8])
{
    if (a->have_cmd && memcmp(d, a->last_cmd, 8) == 0) {
        send(a, PMU_ID_COMMAND_REPLY, a->last_cmd_reply);
        return;
    }
    pmu_command_frame_t c;
    pmu_decode_command(d, &c);
    pmu_command_reply_t r = {c.command, c.sequence, PMU_CR_DONE, 0, 0};
    switch (c.command) {
    case PMU_CMD_MOTION_ENABLE: {                /* an update accepted since the last cycle inhibits at once */
        uint16_t inh = (uint16_t)(a->inhibit | (pmu_up_active(&a->up) ? 1u << PMU_INH_UPDATE : 0u));
        r.result = pmu_mo_enable(&a->mo, inh, &r.reason, a->now);
        break;
    }
    case PMU_CMD_MOTION_STOP_PLANNED: pmu_mo_stop_planned(&a->mo, a->now); r.result = PMU_CR_ACCEPTED; break;
    case PMU_CMD_MOTION_STOP_NOW: pmu_mo_stop_now(&a->mo, a->now); break;
    case PMU_CMD_DRIVE_STOP_NOW:                     /* FW-23: whatever happens to the arms, wheels and lift stop */
        if (a->mo.dr.request) pmu_ev_log(&a->ev, PMU_EV_DRIVE_STOPPED, a->meas.motion_ma, a->now);
        pmu_mo_drive_stop(&a->mo, base_moving(a), a->now);
        break;
    case PMU_CMD_SHUTDOWN_REQUEST: a->cmd_shutdown = true; r.result = PMU_CR_ACCEPTED; break;
    case PMU_CMD_POWEROFF_READY: a->cmd_poweroff_ready = true; r.result = PMU_CR_ACCEPTED; break;
    case PMU_CMD_FAULT_ACKNOWLEDGE:
        r.detail = (uint32_t)pmu_ev_acknowledge(&a->ev, (uint16_t)(c.args[0] | (c.args[1] << 8)));
        break;
    case PMU_CMD_SERVICE_CLEAR:                      /* a person has repaired or checked it; the test must pass */
        r.detail = (uint32_t)(c.args[0] | c.args[1] << 8);
        if (!pmu_mo_locked(&a->mo) || !pmu_ev_service_clear(&a->ev, (uint16_t)r.detail)) {
            r.result = PMU_CR_REJECTED;
            r.reason = PMU_REASON_STATE;
        } else if (r.detail == PMU_EV_MOTION_SWITCH_DEFECT) {
            a->mo.switch_defect = a->drives_off_wait = false;
        }
        break;
    case PMU_CMD_CALIBRATE_BUS_ADC: r.result = calibrate_bus(a, &r.reason, &r.detail); break;
    case PMU_CMD_CALIBRATE_HALL_ZERO:                /* FW-93: only while surely not charging */
        /* Sensor and converter may be off by more than the charging threshold. With argument 1 a person confirms
         * that the charging plug is out; then the limits of hall_zero_mv decide, not the displayed current. */
        if (!VALID(a->bat.hall_avg_mv) || !VALID(a->meas.charge_ma) ||
            (c.args[0] != 1 && (pmu_bat_charging(&a->bat) || a->meas.charge_ma > P(CHARGE_THRESHOLD_MA) ||
                                a->meas.charge_ma < -P(CHARGE_THRESHOLD_MA)))) {
            r.result = PMU_CR_REJECTED;
            r.reason = PMU_REASON_STATE;
        } else {
            pmu_param_status_t s = pmu_param_write(&a->params, 0x0506, a->bat.hall_avg_mv, true, PMU_SRC_CALIBRATION);
            r.detail = (uint32_t)s;
            if (s != PMU_PS_OK) { r.result = PMU_CR_REJECTED; r.reason = PMU_REASON_STATE; }
        }
        break;
    case PMU_CMD_PMU_RESTART:
        if (!pmu_mo_locked(&a->mo)) { r.result = PMU_CR_REJECTED; r.reason = PMU_REASON_MOTION_NOT_LOCKED; }
        else if (a->lc.shutting_down || a->lc.out.released || a->mo.switch_defect) {   /* would forget it */
            r.result = PMU_CR_REJECTED;
            r.reason = PMU_REASON_STATE;
        } else a->restart_requested = true;
        break;
    case PMU_CMD_LED_TEST:
        if (c.args[0] > PMU_LC_SHUTTING_DOWN || c.args[1] > PMU_LED_TEST_MAX_S) { r.result = PMU_CR_BAD_ARGUMENT; break; }
        if (led_test_refused(a)) { r.result = PMU_CR_REJECTED; r.reason = PMU_REASON_STATE; break; }
        a->led_test_state = c.args[0];
        a->led_test_ms = a->now;
        a->led_test_len = 1000u * c.args[1];
        break;
    case PMU_CMD_UPDATE_CONFIRM:                 /* FW-83: self-test passed and Linux has checked the version */
        r.result = pmu_up_confirm(&a->up, self_test_ok(a), a->now);
        if (r.result == PMU_CR_REJECTED) r.reason = PMU_REASON_STATE;
        break;
    default: r.result = PMU_CR_UNKNOWN_COMMAND; break;
    }
    pmu_encode_command_reply(&r, a->last_cmd_reply);
    memcpy(a->last_cmd, d, 8);
    a->have_cmd = true;
    send(a, PMU_ID_COMMAND_REPLY, a->last_cmd_reply);
}

/* ---- bulk services (ISO-TP) ------------------------------------------------------------------------------- */
static void put16(uint8_t *b, uint16_t v) { b[0] = (uint8_t)v; b[1] = (uint8_t)(v >> 8); }
static void put32(uint8_t *b, uint32_t v) { put16(b, (uint16_t)v); put16(b + 2, (uint16_t)(v >> 16)); }
static uint32_t get32(const uint8_t *b)
{
    return (uint32_t)b[0] | ((uint32_t)b[1] << 8) | ((uint32_t)b[2] << 16) | ((uint32_t)b[3] << 24);
}

static uint16_t bulk_param_table(pmu_app_t *a, uint8_t *o)
{
    put16(o + 2, PMU_PARAM_COUNT);
    uint16_t n = 4;
    for (int i = 0; i < PMU_PARAM_COUNT; i++) {
        int64_t act = a->params.active[i], sto = a->params.stored[i];
        put16(o + n, pmu_param_defs[i].id);
        put32(o + n + 2, (uint32_t)act);
        put32(o + n + 6, (uint32_t)sto);
        o[n + 10] = (uint8_t)((act != pmu_param_defs[i].start ? 1u : 0u) | (act != sto ? 2u : 0u));
        n = (uint16_t)(n + 11);
    }
    return n;
}

static uint16_t bulk_log_read(pmu_app_t *a, const uint8_t *q, uint16_t len, uint8_t *o)
{
    uint32_t first = len >= 6 ? get32(q + 1) : 0, oldest = pmu_log_oldest(&a->ev), newest = pmu_log_newest(&a->ev);
    uint8_t want = len >= 6 ? q[5] : 0;
    o[2] = 0;
    if (want == 0 || want > 120 || newest == 0 || first < oldest || first > newest) { o[1] = 1; return 3; }
    uint16_t n = 3;
    for (uint32_t seq = first; seq <= newest && o[2] < want; seq++) {
        if (!pmu_log_read(&a->ev, seq, o + n)) continue;               /* lost in a power failure; each carries its number */
        n = (uint16_t)(n + PMU_LOG_ENTRY_SIZE);
        o[2]++;
    }
    return n;
}

static uint16_t bulk_rec_list(pmu_app_t *a, uint8_t *o)
{
    uint16_t n = 3;
    uint8_t h[PMU_REC_HEADER_SIZE];
    o[2] = 0;
    for (uint16_t slot = 0; a->recs && slot < a->recs->slots; slot++) {
        if (!pmu_rec_read_header(a->recs, slot, h)) continue;
        o[n] = (uint8_t)slot;
        memcpy(o + n + 1, h + 8, 4);                         /* trigger sequence */
        memcpy(o + n + 5, h + 12, 2);                        /* trigger code */
        memcpy(o + n + 7, h + 16, 4);                        /* Unix time */
        memcpy(o + n + 11, h + 44, 4);                       /* image size */
        n = (uint16_t)(n + 15);
        o[2]++;
    }
    return n;
}

static uint16_t bulk_rec_read(pmu_app_t *a, const uint8_t *q, uint16_t len, uint8_t *o)
{
    uint8_t h[PMU_REC_HEADER_SIZE];
    if (len < 8 || !pmu_rec_read_header(a->recs, q[1], h)) { o[1] = 1; return 2; }
    uint32_t off = get32(q + 2), size = get32(h + 44);
    uint16_t want = (uint16_t)(q[6] | q[7] << 8);
    if (want == 0 || want > 4000 || off > size || want > size - off) { o[1] = 1; return 2; }
    if (!a->recs->read(a->recs->ctx, q[1], off, o + 2, want)) { o[1] = 2; return 2; }
    return (uint16_t)(2 + want);
}

static uint16_t bulk_trend_read(pmu_app_t *a, const uint8_t *q, uint16_t len, uint8_t *o)
{
    uint32_t first = len >= 6 ? get32(q + 1) : 0, oldest = pmu_trend_oldest(&a->rec), newest = pmu_trend_newest(&a->rec);
    uint8_t want = len >= 6 ? q[5] : 0;
    o[2] = 0;
    if (want == 0 || want > 120 || newest == 0 || first < oldest || first > newest) { o[1] = 1; return 3; }
    uint16_t n = 3;
    for (uint32_t seq = first; seq <= newest && o[2] < want; seq++) {
        if (!pmu_trend_read(&a->rec, seq, o + n)) continue;
        n = (uint16_t)(n + PMU_TREND_ENTRY_SIZE);
        o[2]++;
    }
    return n;
}

static void handle_bulk(pmu_app_t *a)
{
    const uint8_t *q = a->tp.rx;
    uint16_t len = a->tp.rx_len, n = 2;
    uint8_t *o = a->bulk_resp;
    o[0] = (uint8_t)(q[0] | 0x80);
    o[1] = 0;
    bool now_reply = true;
    switch (q[0]) {
    case 0x01: n = bulk_param_table(a, o); break;
    case 0x02:
        put32(o + 2, pmu_log_oldest(&a->ev));
        put32(o + 6, pmu_log_newest(&a->ev));
        put16(o + 10, (uint16_t)a->ev.log.capacity);
        n = 12;
        break;
    case 0x03: n = bulk_log_read(a, q, len, o); break;
    case 0x04: n = bulk_rec_list(a, o); break;
    case 0x05: n = bulk_rec_read(a, q, len, o); break;
    case 0x06:
        put32(o + 2, pmu_trend_oldest(&a->rec));
        put32(o + 6, pmu_trend_newest(&a->rec));
        put32(o + 10, a->rec.trend.capacity);
        put16(o + 14, (uint16_t)P(REC_TREND_PERIOD_S));
        n = 16;
        break;
    case 0x07: n = bulk_trend_read(a, q, len, o); break;
    case 0x10: case 0x11: case 0x12: case 0x13: {
        bool hb = pmu_hb_valid(&a->hb, a->now, (uint32_t)P(HEARTBEAT_STALE_MS));
        /* FW-82: arms parked. Drives that have had no power since the start hold nothing up, and the joints cannot
         * report their positions then; the person at the service page confirms it. */
        bool motion_ok = pmu_mo_locked(&a->mo) && hb && (!a->motion_used || (a->hb.last.flags & PMU_HB_ARMS_PARKED));
        now_reply = pmu_up_request(&a->up, q, len, motion_ok, a->now, o, &n);
        break;
    }
    default: o[1] = 0x7F; break;                 /* unknown service */
    }
    pmu_isotp_request_done(&a->tp);
    if (now_reply) pmu_isotp_send(&a->tp, o, n, a->now);
}

void pmu_app_set_update(pmu_app_t *a, const pmu_update_port_t *port, uint8_t boot_state, uint32_t other_version)
{
    pmu_up_set_port(&a->up, port, boot_state, a->now);
    if (boot_state == PMU_BOOT_AFTER_ROLLBACK) pmu_ev_log(&a->ev, PMU_EV_UPDATE_ROLLED_BACK, (int32_t)other_version, a->now);
}

void pmu_app_update_work(pmu_app_t *a) { pmu_up_work(&a->up); }

void pmu_app_set_recordings(pmu_app_t *a, const pmu_rec_storage_t *st) { a->recs = st; }

void pmu_app_poll_bulk(pmu_app_t *a, uint32_t now) { pmu_isotp_poll(&a->tp, now); }

/* Every fresh heartbeat: may the arms hold without the computer from now on? (FW-22, contracts/hardware/pmu-arms-hold.md) */
static void follow_arms(pmu_app_t *a)
{
    if (!pmu_hb_knows_robot(&a->hb)) { a->free_frames = 0; return; }       /* just started, or in fault: says nothing */
    a->known_flags = a->hb.last.flags;
    if (!(a->known_flags & PMU_HB_ARMS_FREE)) {
        a->free_frames = 0;
        a->covered = false;
    } else if (a->free_frames < PMU_FREE_FRAMES) a->free_frames++;
    if (a->free_frames == PMU_FREE_FRAMES) a->covered = true;
}

void pmu_app_can_rx(pmu_app_t *a, uint16_t id, uint8_t dlc, const uint8_t d[8], uint32_t now)
{
    if (id < 0x300 || id > 0x33F) return;
    a->now = now;
    if (dlc != PMU_CAN_DLC) { a->can_errors++; return; }
    switch (id) {
    case PMU_ID_HEARTBEAT:
        if (!pmu_hb_on_frame(&a->hb, d, now)) break;
        follow_arms(a);
        if (a->stepped && now != a->hb_last_ms) {
            a->hb_last_ms = now;
            if (a->hb_cycles < 255) a->hb_cycles++;
        }
        break;
    case PMU_ID_TIME_SYNC: pmu_ev_set_time(&a->ev, pmu_decode_time_sync(d), now); break;
    case PMU_ID_COMMAND: handle_command(a, d); break;
    case PMU_ID_ISOTP_REQUEST:
        if (pmu_isotp_on_frame(&a->tp, d, (uint8_t)P(ISOTP_STMIN_MS), now)) handle_bulk(a);
        break;
    case PMU_ID_PARAM_REQUEST: {
        uint8_t r[8];
        pmu_param_service_handle(&a->psvc, &a->params, d, pmu_mo_locked(&a->mo), now, r);
        send(a, PMU_ID_PARAM_REPLY, r);
        if (r[1] == PMU_PS_OK && d[0] >> 4 == PMU_POP_SAVE_ALL)            /* FW-02, events table 0x0702 */
            pmu_ev_log(&a->ev, PMU_EV_PARAM_SAVED, (int32_t)a->params.revision, now);
        else if (r[1] == PMU_PS_OK && d[0] >> 4 == PMU_POP_RESTORE_START)  /* events table 0x0704 */
            pmu_ev_log(&a->ev, PMU_EV_PARAM_DEFAULTS_RESTORED, 0, now);
        break;
    }
    default: break;                              /* own frames, reserved */
    }
}

void pmu_app_bus_off(pmu_app_t *a, uint32_t n, uint32_t now)
{
    a->now = now;
    a->bus_offs += n;
    pmu_ev_set(&a->ev, PMU_EV_CAN_BUS_OFF, n > 0, (int32_t)a->bus_offs, now);
}

/* Watchdog service (FW-20; FW-22: also while the arms are held) and proof of the clearing chain. After a start and after every stop ESP_WDI rests until
 * the latch U27 has fallen; that clears a latch left set by a crash and tests watchdog, gates and latch each time. */
static void watchdog(pmu_app_t *a, bool serve, uint16_t in, uint32_t now)
{
    bool armed = in & PMU_IN_MOTION_ARMED, locked = pmu_mo_locked(&a->mo);
    if (locked && !a->was_locked) {
        a->wdi_pause = true;
        a->wdi_pause_ms = now;
    }
    a->was_locked = locked;
    if (a->wdi_pause) {
        if (!armed) a->wdi_pause = false;
        else if ((uint32_t)(now - a->wdi_pause_ms) >= PMU_LATCH_FALL_MS)
            pmu_ev_set(&a->ev, PMU_EV_SELF_TEST_FAILED, true, PMU_ST_LATCH_STAYS_SET, now);
    }
    /* The permit loop clears the latch directly: both read high together for at most one sample. */
    if (armed && !(in & PMU_IN_PERMIT)) {
        if (a->permit_latch_cycles < 255) a->permit_latch_cycles++;
        if (a->permit_latch_cycles >= 2)
            pmu_ev_set(&a->ev, PMU_EV_SELF_TEST_FAILED, true, PMU_ST_LATCH_IGNORES_PERMIT, now);
    } else {
        a->permit_latch_cycles = 0;
    }
    bool on = serve && !a->wdi_pause && !a->lc.out.released;
    if (on && !a->wdi_on) a->wdi_on_ms = now;
    a->wdi_on = on;
}

/* Inhibit bit 10: waiting times after a start or a stop (pmu-behavior.md, "Enabling motion"). */
static bool must_wait(const pmu_app_t *a, uint32_t now)
{
    return a->hb_cycles < 2 || !a->sys_seen || (uint32_t)(now - a->delay_from_ms) < (uint32_t)P(MOTION_START_DELAY_MS) ||
           !a->wdi_on || (uint32_t)(now - a->wdi_on_ms) < PMU_WDI_SETTLE_MS ||
           (pmu_mo_locked(&a->mo) && pmu_rec_busy(&a->rec)) ||       /* is written only while motion is locked */
           pmu_mo_wait(&a->mo);
}

static void measure(pmu_app_t *a, const pmu_raw_t *r)
{
    pmu_meas_t *x = &a->meas;
    x->batt_mv = r->ina_mv;
    x->batt_ma = VALID(r->ina_ma) ? (int32_t)((int64_t)r->ina_ma * PMU_SHUNT_NOMINAL_UOHM / P(SHUNT_MAIN_UOHM))
                                  : PMU_MEAS_INVALID;
    x->ina_dc = r->ina_dc;
    x->sys_mv = pmu_bus_mv(r->adc_sys_mv, P(SYS_ADC_GAIN_PPM), P(SYS_ADC_OFFSET_MV));
    x->motion_mv = pmu_bus_mv(r->adc_motion_mv, P(MOTION_ADC_GAIN_PPM), P(MOTION_ADC_OFFSET_MV));
    x->drive_mv = pmu_bus_mv(r->adc_drive_mv, 1000000, 0);         /* on or off is all it has to tell: no calibration */
    x->motion_ma = pmu_imon_ma(r->adc_imon_mv, P(IMON_OFFSET_MV), P(IMON_UV_PER_A));
    bool hall_ok = P(CHARGE_SENSOR_PRESENT) && VALID(r->adc_hall_mv) && r->adc_hall_mv >= P(HALL_VALID_MIN_MV) &&
                   r->adc_hall_mv <= P(HALL_VALID_MAX_MV);
    x->charge_ma = hall_ok ? pmu_hall_ma(r->adc_hall_mv, P(HALL_ZERO_MV), P(HALL_SENSITIVITY_UV_PER_A)) : PMU_MEAS_INVALID;
    x->th20_dc = pmu_ntc_dc(r->adc_th20_mv, PMU_NTC_SUPPLY_MV, PMU_NTC_PULLUP_OHM, P(NTC_R25_OHM), P(NTC_BETA_K));
    x->th21_dc = pmu_ntc_dc(r->adc_th21_mv, PMU_NTC_SUPPLY_MV, PMU_NTC_PULLUP_OHM, P(NTC_R25_OHM), P(NTC_BETA_K));
    x->j15_dc = pmu_ntc_dc(r->adc_j15_mv, PMU_NTC_SUPPLY_MV, PMU_NTC_PULLUP_OHM, P(CHOP_NTC_R25_OHM), P(CHOP_NTC_BETA_K));
    x->j15_mv = !VALID(r->adc_j15_mv) ? 0 : r->adc_j15_mv == PMU_ADC_OVERRANGE ? PMU_NTC_SUPPLY_MV : r->adc_j15_mv;
    x->ina_error_permille = r->ina_error_permille;
    x->ina_memory_fault = r->ina_memory_fault;
    x->rest_mv = pmu_rest_mv(x->batt_mv, x->batt_ma, P(SOURCE_RESISTANCE_MOHM));
}

static uint8_t outputs(const pmu_app_t *a)
{
    return (uint8_t)((a->lc.out.main_hold ? 1u : 0u) | (a->mo.out_request ? 2u : 0u) | (a->mo.out_reset ? 4u : 0u) |
                     (a->wdi_on ? 8u : 0u) | (a->mo.dr.request ? 16u : 0u));
}

static void send_frames(pmu_app_t *a, uint8_t requests, uint32_t now)
{
    const pmu_meas_t *x = &a->meas;
    pmu_status_frame_t s = {
        .counter = a->status_counter, .pmu_state = a->lc.out.pmu_state, .led_state = a->led_shown,
        .motion_state = pmu_mo_state(&a->mo), .requests = requests, .inhibit = a->inhibit,
        .uv_stage = a->mon.uv_stage, .temp_stage = a->mon.t_stage, .current_stage = a->mon.i_stage,
        .ov_warning = a->mon.ov_warning, .unsaved = pmu_params_unsaved(&a->params),
        .active_events = pmu_ev_count(&a->ev, PMU_SEV_STOP)};
    uint8_t f[8];
    pmu_encode_status(&s, f);
    bool changed = memcmp(f + 1, a->last_status + 1, 7) != 0;
    uint32_t since = now - a->t_status;
    if (since >= (uint32_t)P(STATUS_PERIOD_MS) || (changed && since >= STATUS_MIN_GAP_MS)) {
        send(a, PMU_ID_STATUS, f);
        memcpy(a->last_status, f, 8);
        a->status_counter++;
        a->t_status = now;
    }
    pmu_encode_hold_status(a->mo.held ? PMU_HOLD_HOLDING : a->covered ? PMU_HOLD_COVERED : PMU_HOLD_NONE,
                           !VALID(x->drive_mv) ? PMU_DP_UNKNOWN : x->drive_mv < PMU_DR_OFF_MV ? PMU_DP_OFF : PMU_DP_ON,
                           pmu_sat_u16(x->drive_mv), pmu_mo_hold_left_s(&a->mo, &a->params, now), f);
    since = now - a->t_hold;
    if (since >= (uint32_t)P(STATUS_PERIOD_MS) || (memcmp(f, a->last_hold, 2) != 0 && since >= STATUS_MIN_GAP_MS)) {
        send(a, PMU_ID_HOLD_STATUS, f);
        memcpy(a->last_hold, f, 8);
        a->t_hold = now;
    }
    if ((uint32_t)(now - a->t_meas) >= (uint32_t)P(MEAS_PERIOD_MS)) {
        a->t_meas = now;
        pmu_encode_meas_battery(pmu_sat_u16(x->batt_mv), pmu_sat_s16(VALID(x->batt_ma) ? x->batt_ma / 10 : INT32_MAX),
                                pmu_sat_s16(VALID(x->charge_ma) ? x->charge_ma / 10 : INT32_MAX),
                                pmu_bat_soc(&a->bat), f);
        send(a, PMU_ID_MEAS_BATTERY, f);
        pmu_encode_meas_buses(pmu_sat_u16(x->sys_mv), pmu_sat_u16(x->motion_mv),
                              pmu_sat_s16(VALID(x->motion_ma) ? x->motion_ma / 10 : INT32_MAX), pmu_sat_u16(x->rest_mv), f);
        send(a, PMU_ID_MEAS_BUSES, f);
    }
    if ((uint32_t)(now - a->t_temp) >= 500u) {
        a->t_temp = now;
        pmu_encode_meas_temperatures(pmu_sat_s16(VALID(x->th20_dc) ? x->th20_dc : INT32_MAX),
                                     pmu_sat_s16(VALID(x->th21_dc) ? x->th21_dc : INT32_MAX),
                                     pmu_sat_s16(VALID(x->j15_dc) ? x->j15_dc : INT32_MAX),
                                     pmu_sat_s16(VALID(x->ina_dc) ? x->ina_dc : INT32_MAX), f);
        send(a, PMU_ID_MEAS_TEMPERATURES, f);
    }
    if ((uint32_t)(now - a->t_energy) >= 1000u) {
        a->t_energy = now;
        pmu_encode_meas_energy((int32_t)(a->charge_mams / 3600000), (int32_t)(a->energy_mwms / 36000000), f);
        send(a, PMU_ID_MEAS_ENERGY, f);
    }
    bool io_changed = a->raw.inputs != a->last_inputs;
    uint32_t io_since = now - a->t_io;
    if (io_since >= 500u || (io_changed && io_since >= STATUS_MIN_GAP_MS)) {
        a->t_io = now;
        a->last_inputs = a->raw.inputs;
        uint8_t outs = outputs(a);
        pmu_encode_meas_io(a->raw.inputs, outs, (uint16_t)a->chop_on_last_s, a->chop_switch_ons, f);
        send(a, PMU_ID_MEAS_IO, f);
    }
}

void pmu_app_step(pmu_app_t *a, const pmu_raw_t *raw, uint32_t now, pmu_pins_t *out)
{
    uint32_t dt = now - a->last_step_ms;
    a->last_step_ms = now;
    a->now = now;
    a->raw = *raw;
    measure(a, raw);
    pmu_meas_t *x = &a->meas;
    if (!a->stepped) {
        a->stepped = true;
        a->delay_from_ms = now;
    }
    if (!a->sys_seen && VALID(x->sys_mv) && x->sys_mv >= PMU_SYS_VALID_MV) {
        a->sys_seen = true;
        a->delay_from_ms = now;
    }
    if (VALID(x->batt_mv) && VALID(x->batt_ma)) {
        a->charge_mams += (int64_t)x->batt_ma * dt;
        a->energy_mwms += (int64_t)x->batt_mv * x->batt_ma / 1000 * dt;
    }
    pmu_params_set_info(&a->params, PMU_P_UPTIME_S, (now - a->start_ms) / 1000u);
    pmu_params_set_info(&a->params, PMU_P_CAN_ERROR_COUNT, a->can_errors);

    /* Hardware lines (low = active) and the chopper. The fault output of the motion gate is low for only 0.26 ms, so
     * its edge is caught by an interrupt. Edges never stop motion by themselves: they only name the cause when the
     * latch has fallen, otherwise single disturbances would cause new stops. */
    uint16_t in = settle_inputs(a, raw->inputs);
    bool latch_lost = a->mo.out_request && !(in & PMU_IN_MOTION_ARMED);
    uint16_t low = (uint16_t)(~in | (latch_lost ? raw->fell : 0));
    int32_t v = vmax(x), i_before = PMU_MEAS_INVALID, sys_min = x->sys_mv;
    for (int k = 0; k < 3; k++) {
        if (VALID(a->past_motion_ma[k]) && a->past_motion_ma[k] > i_before) i_before = a->past_motion_ma[k];
        if (VALID(a->past_sys_mv[k]) && (!VALID(sys_min) || a->past_sys_mv[k] < sys_min)) sys_min = a->past_sys_mv[k];
    }
    a->past_motion_ma[a->past_next] = x->motion_ma;
    a->past_sys_mv[a->past_next] = x->sys_mv;
    a->past_next = (uint8_t)((a->past_next + 1) % 3);
    bool flt = low & PMU_IN_MOTION_FLT_N;
    if (flt && !pmu_ev_active(&a->ev, PMU_EV_HW_MOTION_OVERCURRENT) && !pmu_ev_active(&a->ev, PMU_EV_HW_MOTION_UNDERVOLTAGE))
        a->flt_under = VALID(sys_min) && sys_min < PMU_FLT_UNDER_MV;
    pmu_ev_set(&a->ev, PMU_EV_HW_MAIN_FAULT, !(in & PMU_IN_MAIN_FAULT_N), 0, now);
    pmu_ev_set(&a->ev, PMU_EV_HW_MOTION_OVERCURRENT, flt && !a->flt_under, i_before, now);
    pmu_ev_set(&a->ev, PMU_EV_HW_MOTION_UNDERVOLTAGE, flt && a->flt_under, sys_min, now);
    pmu_ev_set(&a->ev, PMU_EV_HW_MOTION_OVERTEMP, low & PMU_IN_MOTION_TEMP_FLT_N, 0, now);
    /* While the supply of the chopper control runs out after a stop, its fault line may go low for a few ms. */
    bool running_out = pmu_mo_locked(&a->mo) && VALID(x->motion_mv) && x->motion_mv < PMU_CHOP_FAULT_MV;
    bool chop_fault = pmu_delay_update(&a->f_chop_fault, low & PMU_IN_CHOP_FAULT_N, now,
                                       running_out ? PMU_CHOP_FAULT_MS : 0, 0);
    pmu_ev_set(&a->ev, PMU_EV_HW_CHOP_FAULT, chop_fault, v, now);
    pmu_ev_set(&a->ev, PMU_EV_PERMIT_LOOP_OPEN, low & PMU_IN_PERMIT, 0, now);
    pmu_ev_set(&a->ev, PMU_EV_PC_EFUSE_FAULT, !(in & PMU_IN_PC_EFUSE_FAULT_N), 0, now);
    pmu_ev_set(&a->ev, PMU_EV_INA_ALERT, !(in & PMU_IN_INA_ALERT_N), 0, now);
    bool chop_ready = !(in & PMU_IN_CHOP_READY_N);
    pmu_ev_set(&a->ev, PMU_EV_CHOP_NOT_READY, chopper_lost(a, chop_ready, now, dt), v, now);
    bool ov_no_chop = pmu_mo_open(&a->mo) && !chop_ready && VALID(v) && v > P(OV_NO_CHOPPER_STOP_MV);
    if (raw->fast_trip == PMU_FW_BUS_VOLTAGE) {       /* the platform has already closed the gate */
        ov_no_chop = true;
        v = pmu_bus_mv(raw->fast_trip_mv, P(MOTION_ADC_GAIN_PPM), P(MOTION_ADC_OFFSET_MV));
    }
    pmu_ev_set(&a->ev, PMU_EV_OV_NO_CHOPPER_STOP, ov_no_chop, v, now);
    /* The ready signal must be able to go away: with an empty motion bus the chopper control has no supply. */
    bool stuck_ready = pmu_delay_update(&a->f_chop_stuck_ready, pmu_mo_locked(&a->mo) && chop_ready &&
                                        VALID(x->motion_mv) && x->motion_mv < PMU_CHOP_EMPTY_MV, now, 1000, 0);
    pmu_ev_set(&a->ev, PMU_EV_CHOP_READY_STUCK, stuck_ready, x->motion_mv, now);
    bool chop_active = !(in & PMU_IN_CHOP_ACTIVE_N);
    if (chop_active && !a->chop_prev_active && a->chop_switch_ons < 0xFFFF) a->chop_switch_ons++;
    a->chop_prev_active = chop_active;
    /* A chopper that brakes takes energy from the drives; one that is on while the battery delivers heats the bank. */
    bool chop_stuck = pmu_delay_update(&a->f_chop_on, chop_active && VALID(x->batt_ma) && x->batt_ma > P(I_CHOP_STUCK_MA),
                                       now, PMU_CHOP_ON_MS, 0);
    pmu_ev_set(&a->ev, PMU_EV_CHOP_STUCK_ON, chop_stuck, x->batt_ma, now);
    if (chop_active) a->chop_on_ms += dt;
    if ((uint32_t)(now - a->chop_on_window_start) >= 1000u) {
        a->chop_on_last_s = a->chop_on_ms > 0xFFFF ? 0xFFFF : a->chop_on_ms;
        a->chop_on_ms = 0;
        a->chop_on_window_start = now;
    }
    bool btn = in & PMU_IN_BUTTON_INT_N;
    bool short_press = a->button_prev && !btn;
    a->button_prev = btn;
    if (short_press) a->button_ms = now;
    uint32_t held = btn ? 0 : now - a->button_ms;

    a->mon.switched_off = a->lc.out.released;
    a->mon.motion_locked = pmu_mo_locked(&a->mo);
    pmu_monitor_update(&a->mon, &a->params, x, &a->ev, now);
    if (pmu_cur_update(&a->cur, &a->params, x, pmu_mo_open(&a->mo), pmu_mo_locked(&a->mo), &a->ev, now, dt))
        a->force_off = PMU_EV_LOCKED_CURRENT;
    bool hbv = pmu_hb_valid(&a->hb, now, (uint32_t)P(HEARTBEAT_STALE_MS));
    pmu_bat_input_t bi = {.hall_mv = raw->adc_hall_mv, .charge_ma = x->charge_ma, .batt_ma = x->batt_ma,
                          .rest_mv = x->rest_mv, .uv_stage = a->mon.uv_stage, .linux_alive = hbv};
    pmu_bat_update(&a->bat, &a->params, &bi, &a->ev, now, dt);
    pmu_params_set_info(&a->params, PMU_P_BATTERY_CAPACITY_MEASURED_MAH, a->bat.capacity_measured_mah);
    bool charging = pmu_bat_charging(&a->bat), at_station = charging || pmu_bat_station(&a->bat);
    pmu_ev_set(&a->ev, PMU_EV_PARAM_SET_INVALID, !pmu_params_set_valid(&a->params), a->params.set_state, now);

    /* Linux state. */
    uint8_t ls = hbv ? a->hb.last.linux_state : PMU_LC_UNKNOWN;
    uint8_t flags = hbv ? a->hb.last.flags : 0;
    bool ready = hbv && pmu_hb_linux_ready(&a->hb);

    /* FW-66: defective motion switch -> drives off over CAN, then shutdown. Without confirmation in time, or with the
     * emergency-stop loop open, which no longer has any effect on this switch, the main switch opens at once. A
     * confirmation stays valid when Linux stops its heartbeat while shutting down. */
    uint16_t sd_cause = 0;
    bool drives_off_req = false;
    if (a->mo.switch_defect) {
        sd_cause = PMU_EV_MOTION_SWITCH_DEFECT;
        if (!a->drives_off_wait) {
            a->drives_off_wait = true;
            a->drives_off_seen = false;
            a->drives_off_ms = now;
        }
        if (flags & PMU_HB_DRIVES_OFF) a->drives_off_seen = true;
        else if (hbv) a->drives_off_seen = false;
        drives_off_req = !a->drives_off_seen;
        if ((drives_off_req && (uint32_t)(now - a->drives_off_ms) >= (uint32_t)P(DRIVES_OFF_TIMEOUT_MS)) || !(in & PMU_IN_PERMIT))
            a->force_off = PMU_EV_MOTION_SWITCH_DEFECT;
    }

    /* FW-22: the arms are free and not down: without the computer they hold instead of dropping. Once they are held, only
     * the closed gate ends that: a computer that comes back may not know yet where they are. */
    if (!pmu_mo_open(&a->mo) || P(ARMS_HOLD_MAX_MIN) == 0) a->covered = false;
    bool hold = a->mo.held || (a->covered && !(a->known_flags & PMU_HB_ARMS_PARKED));

    watchdog(a, hbv || hold, in, now);

    /* Motion inhibit (status bytes 4-5) and stop causes. */
    uint8_t ev_stop = pmu_ev_stop(&a->ev);
    /* On this bit Linux reports FAULT, and that locks at once. While the arms are being laid down it stays clear;
     * with motion locked it blocks a new enable. */
    bool faults = pmu_ev_count(&a->ev, PMU_SEV_FAULT) > 0 && (ev_stop == PMU_STOP_NOW || !pmu_mo_open(&a->mo));
    bool ack = pmu_ev_waiting_for_ack(&a->ev);
    uint16_t inh = pmu_monitor_inhibit(&a->mon);
    if (!hbv) inh |= 1u << PMU_INH_NO_HEARTBEAT;
    else if (!ready) inh |= 1u << PMU_INH_LINUX_NOT_READY;
    if (ack) inh |= 1u << PMU_INH_FAULT_ACK;
    if (pmu_ev_active(&a->ev, PMU_EV_CHOP_NOT_READY) || stuck_ready) inh |= 1u << PMU_INH_CHOPPER;
    if (!(in & PMU_IN_PERMIT)) inh |= 1u << PMU_INH_PERMIT_LOOP;
    if (pmu_ev_active(&a->ev, PMU_EV_MOTION_SWITCH_DEFECT)) inh |= 1u << PMU_INH_SWITCH_DEFECT;
    if (must_wait(a, now)) inh |= 1u << PMU_INH_START_DELAY;
    if (!pmu_params_set_valid(&a->params)) inh |= 1u << PMU_INH_PARAM_SET;
    if (charging || a->bat.no_signal) inh |= 1u << PMU_INH_CHARGING;   /* FW-91: no latch, no MOTION_REQUEST */
    if (pmu_bat_station(&a->bat)) inh |= 1u << PMU_INH_STATION;        /* FW-95: the contacts are live without charging, too */
    if (pmu_up_active(&a->up)) inh |= 1u << PMU_INH_UPDATE;       /* transfer, installed or not yet confirmed */
    if (a->lc.shutting_down || a->lc.out.released) inh |= 1u << PMU_INH_SHUTDOWN;
    if (faults) inh |= 1u << PMU_INH_FAULT_ACTIVE;
    a->inhibit = inh;

    /* Which event stops at once and which as planned is fixed in the event table. */
    bool linux_down = !hbv || (!ready && ls != PMU_LC_SHUTTING_DOWN);
    bool stop_now = (linux_down && !hold) || a->mo.switch_defect || ev_stop == PMU_STOP_NOW;
    bool stop_planned = ev_stop == PMU_STOP_PLANNED || a->lc.out.stop_planned || ls == PMU_LC_SHUTTING_DOWN ||
                        at_station;                                                        /* FW-91, FW-95: arms first */

    pmu_mo_input_t mi = {.stop_now = stop_now, .stop_planned = stop_planned, .linux_down = linux_down, .hold = linux_down && hold,
                         .hold_value = hbv ? ls : 0, .inhibited = inh != 0, .armed_sense = in & PMU_IN_MOTION_ARMED,
                         .chopper_ready = chop_ready,
                         .motion_idle = flags & PMU_HB_MOTION_IDLE, .arms_parked = flags & PMU_HB_ARMS_PARKED,
                         .drives_off = flags & PMU_HB_DRIVES_OFF, .base_moving = base_moving(a),
                         .drive_flt = !(in & PMU_IN_DRIVE_FLT_N),
                         .latch_value = dt >= PMU_WATCHDOG_GAP_MS ? 4 : low & PMU_IN_MAIN_FAULT_N ? 3 : 2,
                         .batt_mv = x->batt_mv, .sys_mv = x->sys_mv, .motion_mv = x->motion_mv, .drive_mv = x->drive_mv,
                         .motion_ma = x->motion_ma, .batt_ma = x->batt_ma, .motion_ma_before = i_before,
                         .ramp_trip_ma = raw->fast_trip == PMU_FW_RAMP_CURRENT ? pmu_imon_ma(raw->fast_trip_mv, P(IMON_OFFSET_MV), P(IMON_UV_PER_A))
                                                        : PMU_MEAS_INVALID};
    pmu_mo_update(&a->mo, &mi, &a->params, &a->ev, now);
    if (pmu_mo_open(&a->mo)) a->motion_used = true;

    pmu_lc_input_t li = {.arms_held = hold && pmu_mo_open(&a->mo), .hb_valid = hbv, .linux_state = ls, .button_short = short_press, .button_held_ms = held,
                         .cmd_shutdown = a->cmd_shutdown, .cmd_poweroff_ready = a->cmd_poweroff_ready,
                         .motion_locked = pmu_mo_locked(&a->mo), .update_running = pmu_up_active(&a->up),
                         .at_station = at_station, .shutdown_cause = sd_cause, .force_off = a->force_off, .meas = x};
    bool judging = a->lc.start_check;
    pmu_lc_update(&a->lc, &li, &a->params, &a->ev, now);
    if (judging && !a->lc.start_check && VALID(a->lc.start_rest_mv)) {   /* FW-96: switched on, perhaps while it is charged */
        int32_t rise = VALID(x->charge_ma) && x->charge_ma > 0 ? x->charge_ma * P(SOURCE_RESISTANCE_MOHM) / 1000 : 0;
        pmu_bat_switched_on(&a->bat, &a->params, a->lc.start_rest_mv - rise, &a->ev, now);
    }
    a->cmd_shutdown = a->cmd_poweroff_ready = false;
    store_defects(a);
    /* Displayed state: the button first, then what the lifecycle says; the warning only replaces the states of Linux. */
    a->led_shown = a->lc.out.led_state;
    /* The flashing ends after 5 s: let go now. Whoever goes on holding makes the hardware cut the power while the arms go down. */
    if (held >= PMU_BUTTON_WARN_MS && held < PMU_BUTTON_FORCE_MS && !a->lc.out.released) a->led_shown = PMU_LED_BUTTON_HELD;
    else if (pmu_mo_warning(&a->mo) && (a->led_shown <= PMU_LC_OPERATING || a->mo.hold_over)) a->led_shown = PMU_LED_MOTION_WARNING;
    if (a->lc.out.released) pmu_bat_save(&a->bat, false);         /* last count before the PMU switches off */

    pmu_snapshot_t snap = {pmu_sat_u16(x->batt_mv), pmu_sat_u16(x->sys_mv), pmu_sat_u16(x->motion_mv),
                           pmu_sat_s16(VALID(x->batt_ma) ? x->batt_ma / 10 : INT32_MAX),
                           pmu_sat_s16(VALID(x->motion_ma) ? x->motion_ma / 10 : INT32_MAX),
                           pmu_sat_s16(VALID(x->th20_dc) ? x->th20_dc : INT32_MAX),
                           pmu_sat_s16(VALID(x->th21_dc) ? x->th21_dc : INT32_MAX),
                           pmu_sat_s16(VALID(x->j15_dc) ? x->j15_dc : INT32_MAX),
                           a->lc.out.pmu_state, a->led_shown};
    pmu_ev_set_snapshot(&a->ev, &snap);

    uint8_t requests = pmu_monitor_requests(&a->mon);
    if (pmu_mo_park_request(&a->mo)) requests |= PMU_RQ_PARK_ARMS;
    if (drives_off_req) requests |= PMU_RQ_DRIVES_OFF;
    if (a->lc.out.shutdown_pending) requests |= PMU_RQ_SHUTDOWN_PENDING;
    if (charging) requests |= PMU_RQ_CHARGING;
    if (pmu_bat_station(&a->bat)) requests |= PMU_RQ_STATION_SUPPLY;
    if (pmu_bat_dock(&a->bat)) requests |= PMU_RQ_GO_TO_DOCK;     /* FW-45: with uv stage 2 the more careful wins */
    send_frames(a, requests, now);

    /* Data recorder: the same values as in the status and measurement frames, every cycle. */
    pmu_rec_sample_t rs = {.batt_mv = snap.batt_mv, .sys_mv = snap.sys_mv, .motion_mv = snap.motion_mv,
                           .drive_mv = pmu_sat_u16(x->drive_mv), .inputs = raw->inputs,
                           .batt_10ma = snap.batt_10ma, .motion_10ma = snap.motion_10ma,
                           .charge_10ma = pmu_sat_s16(VALID(x->charge_ma) ? x->charge_ma / 10 : INT32_MAX),
                           .th20_dc = snap.th20_dc, .th21_dc = snap.th21_dc, .j15_dc = snap.j15_dc,
                           .pmu_state = a->lc.out.pmu_state, .led_state = a->led_shown,
                           .motion_state = pmu_mo_state(&a->mo), .uv_stage = a->mon.uv_stage, .t_stage = a->mon.t_stage,
                           .i_stage = a->mon.i_stage, .requests = requests,
                           .outputs = outputs(a)};
    pmu_rec_sample(&a->rec, &rs, now, (uint32_t)P(REC_POST_MS));
    pmu_trend_update(&a->rec, &rs, pmu_ev_unix_s(&a->ev, now), now, (uint32_t)P(REC_TREND_PERIOD_S));

    bool released = a->lc.out.released;
    out->main_hold = a->lc.out.main_hold;
    out->motion_request = a->mo.out_request && !released;
    out->motion_reset = a->mo.out_reset && !released;
    out->drive_request = a->mo.dr.request && out->motion_request;
    out->fast_watch = !out->motion_request ? PMU_FW_NONE : pmu_mo_ramp(&a->mo) ? PMU_FW_RAMP_CURRENT
                      : pmu_mo_open(&a->mo) && !chop_ready ? PMU_FW_BUS_VOLTAGE : PMU_FW_NONE;
    if (out->fast_watch == PMU_FW_BUS_VOLTAGE)
        out->fast_limit_mv = (int32_t)((int64_t)(P(OV_NO_CHOPPER_STOP_MV) - P(MOTION_ADC_OFFSET_MV)) * 1000000000 /
                                       ((int64_t)PMU_BUS_DIVIDER_E3 * P(MOTION_ADC_GAIN_PPM)));
    else
        out->fast_limit_mv = P(IMON_OFFSET_MV) + (int32_t)((int64_t)P(I_ENABLE_MAX_MA) * P(IMON_UV_PER_A) / 1000000);
    out->wdi_enable = a->wdi_on && !released;
    /* A test must not hide a fault, a warning or a shutdown, nor pretend that Linux is alive. */
    if (a->led_test_len && ((uint32_t)(now - a->led_test_ms) >= a->led_test_len || led_test_refused(a))) a->led_test_len = 0;
    out->led_state = a->led_test_len && a->led_shown <= PMU_LC_OPERATING ? a->led_test_state : a->led_shown;
    out->led_live = pmu_mo_open(&a->mo) && !released;
    out->restart_requested = a->restart_requested;
    out->restart_off = a->lc.out.restart_off;
    out->restart_on = a->lc.out.restart_on;
    uint16_t rl;
    if (pmu_up_poll(&a->up, &a->ev, now, a->bulk_resp, &rl)) pmu_isotp_send(&a->tp, a->bulk_resp, rl, now);
    pmu_isotp_poll(&a->tp, now);
    out->update_work = pmu_up_work_pending(&a->up);
    out->rollback = pmu_up_rollback_due(&a->up, now, (uint32_t)P(UPDATE_CONFIRM_S)) && !a->lc.shutting_down && !released;
    out->motion_locked = pmu_mo_locked(&a->mo);
    out->flash_quiet = !out->motion_locked && !pmu_mo_open(&a->mo);
    out->rec_pending = pmu_rec_pending(&a->rec) && out->motion_locked;
}

int pmu_app_rec_flush(pmu_app_t *a, const pmu_rec_storage_t *st, uint32_t now)
{
    if (!pmu_rec_pending(&a->rec)) return -1;
    int slot = pmu_app_rec_write(a, st);
    pmu_app_rec_done(a, slot, now);
    return slot;
}

int pmu_app_rec_write(pmu_app_t *a, const pmu_rec_storage_t *st)
{
    return pmu_rec_pending(&a->rec) ? pmu_rec_write(&a->rec, st) : -1;
}

void pmu_app_rec_done(pmu_app_t *a, int slot, uint32_t now)
{
    a->now = now;
    pmu_rec_resume(&a->rec);
    if (slot >= 0) pmu_ev_log(&a->ev, PMU_EV_RECORDING_SAVED, slot, now);
    else pmu_ev_log(&a->ev, PMU_EV_RECORDING_FAILED, 0, now);
}
