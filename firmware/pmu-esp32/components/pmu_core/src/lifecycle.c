#include "pmu/lifecycle.h"

#include <string.h>

#include "pmu/monitor.h"
#include "pmu/proto.h"

#define P(name) ((uint32_t)pmu_param_get(p, PMU_P_##name))
#define VALID(v) ((v) != PMU_MEAS_INVALID)

void pmu_lc_init(pmu_lifecycle_t *lc, uint32_t now_ms)
{
    memset(lc, 0, sizeof *lc);
    lc->start_ms = lc->bus_rise_ms = now_ms;
    lc->start_rest_mv = PMU_MEAS_INVALID;
    lc->out.main_hold = true;            /* FW-10: take over the self-hold at once */
    lc->out.pmu_state = PMU_ST_WAIT_LINUX;
    lc->out.led_state = PMU_LC_BOOTING;
}

void pmu_lc_init_off(pmu_lifecycle_t *lc, uint32_t now_ms)
{
    pmu_lc_init(lc, now_ms);
    lc->off = lc->off_decided = true;
    lc->off_low_mv = INT32_MAX;
    lc->out.main_hold = false;
    lc->out.released = true;
    lc->out.pmu_state = PMU_ST_OFF;
    lc->out.led_state = PMU_LC_UNKNOWN;
}

static void start_shutdown(pmu_lifecycle_t *lc, uint16_t cause, bool linux_absent, uint32_t now)
{
    lc->shutting_down = true;
    lc->shutdown_cause = cause;
    lc->shutdown_start_ms = now;
    if (linux_absent) {                  /* nobody to wait for */
        lc->poweroff_ready = lc->nobody_to_wait_for = true;
        lc->poweroff_ready_ms = now;
    }
}

static void release(pmu_lifecycle_t *lc, uint16_t cause, const pmu_meas_t *x, pmu_events_t *e, uint32_t now)
{
    pmu_ev_log(e, PMU_EV_POWER_OFF, cause, now);
    lc->out.main_hold = false;
    lc->out.released = true;
    lc->released_ms = lc->fall_ms = now;
    lc->fall_mv = x && VALID(x->sys_mv) ? x->sys_mv : 0;
}

/* System bus history: on or off, last rise, and whether the main switch has opened without being asked. */
static bool watch_main_switch(pmu_lifecycle_t *lc, const pmu_meas_t *x, uint32_t now)
{
    if (!x || !VALID(x->sys_mv)) return false;
    if (x->sys_mv >= PMU_BUS_ON_MV) lc->bus_was_on = true;
    bool high = x->sys_mv >= PMU_MAIN_OPEN_MV;
    if (high && !lc->bus_high) lc->bus_rise_ms = now;
    lc->bus_high = high;
    if (!lc->bus_was_on || !pmu_main_open(x)) lc->main_open_cycles = 0;
    else if (lc->main_open_cycles < 255) lc->main_open_cycles++;
    return lc->main_open_cycles >= 2;
}

/* After releasing the self-hold the ESP32 normally loses its supply within milliseconds. If it still runs, either
 * the main switch has not opened (it is also the second way to switch the drives off), or the 5 V come from
 * somewhere else, for example a bench supply at J11. */
static void check_main_switch(pmu_lifecycle_t *lc, const pmu_meas_t *x, pmu_events_t *e, uint32_t now)
{
    pmu_lc_output_t *o = &lc->out;
    if (lc->off) {                       /* on again when the bus rises; right after switching off it may still be falling */
        if (!x || !VALID(x->sys_mv)) return;
        if (x->sys_mv < lc->off_low_mv) lc->off_low_mv = x->sys_mv;
        if (x->sys_mv >= PMU_BUS_ON_MV && x->sys_mv - lc->off_low_mv >= PMU_OFF_RISE_MV) o->restart_on = true;
        return;
    }
    if (lc->off_decided || !x) return;
    if (pmu_bus_fed_back(x)) {           /* the charging station holds the bus up (CONVERTER_DIODE): judge the switch afterwards */
        lc->released_ms = lc->fall_ms = now;
        lc->fall_mv = x->sys_mv;
        return;
    }
    uint32_t t = now - lc->released_ms;
    /* Within the start window the hardware itself still keeps the main switch closed. */
    bool window = lc->bus_high && (uint32_t)(now - lc->bus_rise_ms) < PMU_START_WINDOW_MS;
    if (!lc->early_done && t >= PMU_OFF_CHECK_EARLY_MS) {
        lc->early_done = true;
        if (!window && VALID(x->batt_ma) && x->batt_ma > PMU_MAIN_OPEN_MA)
            pmu_ev_log(e, PMU_EV_MAIN_OFF_LATE, x->batt_ma, now);
    }
    if ((uint32_t)(now - lc->fall_ms) >= 1000u) {
        lc->fell_mv = VALID(x->sys_mv) ? lc->fall_mv - x->sys_mv : 0;
        lc->fall_mv = VALID(x->sys_mv) ? x->sys_mv : lc->fall_mv;
        lc->fall_ms = now;
    }
    if (t < PMU_OFF_CHECK_MS || window) return;
    bool current = VALID(x->batt_ma) && x->batt_ma > PMU_MAIN_OPEN_MA;
    bool bus = VALID(x->sys_mv) && x->sys_mv > PMU_MAIN_OPEN_MV && lc->fell_mv < PMU_OFF_FALL_MV;
    lc->off_decided = true;
    if (current || bus) pmu_ev_set(e, PMU_EV_MAIN_SWITCH_STUCK, true, current ? x->batt_ma : x->sys_mv, now);
    else o->restart_off = true;
}

/* True once: the battery is too weak to start the computer. */
static bool start_refused(pmu_lifecycle_t *lc, const pmu_meas_t *x, const pmu_params_t *p, pmu_events_t *e, uint32_t now)
{
    if (!lc->start_check) return false;
    if (x && VALID(x->rest_mv) && x->batt_mv >= PMU_START_BATT_MV) {
        lc->start_sum_mv += x->rest_mv;
        lc->start_n++;
    }
    if (lc->start_n < PMU_START_SAMPLES) {
        lc->start_check = (uint32_t)(now - lc->start_ms) < PMU_START_GIVE_UP_MS;
        return false;
    }
    lc->start_check = false;
    int32_t rest = lc->start_rest_mv = lc->start_sum_mv / (int32_t)lc->start_n;
    if (rest >= (int32_t)P(UV_SHUTDOWN_MV) + PMU_START_MARGIN_MV) return false;
    pmu_ev_log(e, PMU_EV_START_REFUSED, rest, now);
    return true;
}

void pmu_lc_update(pmu_lifecycle_t *lc, const pmu_lc_input_t *in, const pmu_params_t *p, pmu_events_t *e,
                   uint32_t now)
{
    pmu_lc_output_t *o = &lc->out;
    bool opened = watch_main_switch(lc, in->meas, now);
    if (o->released) {
        check_main_switch(lc, in->meas, e, now);
        if (pmu_ev_active(e, PMU_EV_MAIN_SWITCH_STUCK) ||        /* "disconnect the battery" */
            pmu_ev_active(e, PMU_EV_CONVERTER_DIODE)) {
            o->pmu_state = PMU_ST_FAULT;
            o->led_state = PMU_LC_FAULT;
        }
        return;
    }
    if (start_refused(lc, in->meas, p, e, now)) {
        release(lc, PMU_EV_START_REFUSED, in->meas, e, now);
        o->pmu_state = PMU_ST_SHUTTING_DOWN;
        o->led_state = PMU_LED_BATTERY_EMPTY;
        return;
    }
    bool hb_rise = in->hb_valid && !lc->hb_prev;
    lc->hb_prev = in->hb_valid;
    if (in->hb_valid) lc->linux_seen = true;

    bool start_timeout = !lc->linux_seen && (uint32_t)(now - lc->start_ms) >= P(LINUX_START_TIMEOUT_S) * 1000u;
    pmu_ev_set(e, PMU_EV_LINUX_START_TIMEOUT, start_timeout, 0, now);
    bool lost = lc->linux_seen && !in->hb_valid && !in->arms_held;
    pmu_ev_set(e, PMU_EV_HEARTBEAT_LOST, lost, 0, now);

    /* Idle power-off: Linux ready but not operating, motion locked, for idle_poweroff_min (0 = never). Neither at
     * the charging station nor during an update; the time starts again afterwards. */
    bool idle = P(IDLE_POWEROFF_MIN) > 0 && in->hb_valid && in->motion_locked && !in->at_station && !in->update_running &&
                (in->linux_state == PMU_LC_READY || in->linux_state == PMU_LC_READY_LIMITED);
    if (!idle) lc->idle_tracking = false;
    else if (!lc->idle_tracking) { lc->idle_tracking = true; lc->idle_since_ms = now; }
    bool idle_due = idle && (uint32_t)(now - lc->idle_since_ms) >= P(IDLE_POWEROFF_MIN) * 60000u;

    /* Decision 2026-12-19: Linux crashed or hangs. A restart of Linux (about a minute) stays well below this. */
    if (!lost) lc->lost_tracking = false;
    else if (!lc->lost_tracking) { lc->lost_tracking = true; lc->lost_since_ms = now; }
    bool lost_due = lost && (uint32_t)(now - lc->lost_since_ms) >= P(LINUX_LOST_POWEROFF_MIN) * 60000u;

    if (!lc->shutting_down) {
        /* A silent computer may still be booting: only after the start time limit nobody is waited for. An empty
         * battery and a hot board do not leave that time. */
        bool absent = start_timeout, silent = !lc->linux_seen;
        if (in->button_short) {
            pmu_ev_log(e, PMU_EV_BUTTON_SHUTDOWN, 0, now);
            start_shutdown(lc, PMU_EV_BUTTON_SHUTDOWN, absent, now);
        } else if (in->cmd_shutdown) {
            start_shutdown(lc, 0, absent, now);
        } else if (pmu_ev_active(e, PMU_EV_UV_SHUTDOWN)) {
            start_shutdown(lc, PMU_EV_UV_SHUTDOWN, silent, now);
        } else if (pmu_ev_active(e, PMU_EV_T_SHUTDOWN)) {
            start_shutdown(lc, PMU_EV_T_SHUTDOWN, silent, now);
        } else if (pmu_ev_active(e, PMU_EV_FIRMWARE_CRASHES)) {
            start_shutdown(lc, PMU_EV_FIRMWARE_CRASHES, absent, now);
        } else if (in->shutdown_cause) {
            start_shutdown(lc, in->shutdown_cause, absent, now);
        } else if (lost_due) {                   /* nobody to wait for: switch off without the shutdown grace */
            pmu_ev_set(e, PMU_EV_LINUX_LOST_POWEROFF, true, (int32_t)P(LINUX_LOST_POWEROFF_MIN), now);
            start_shutdown(lc, PMU_EV_LINUX_LOST_POWEROFF, true, now);
        } else if (idle_due) {
            pmu_ev_set(e, PMU_EV_IDLE_POWEROFF, true, (int32_t)P(IDLE_POWEROFF_MIN), now);
            start_shutdown(lc, PMU_EV_IDLE_POWEROFF, absent, now);
        }
    }

    if (lc->shutting_down) {
        if (hb_rise && !lc->deadline_restarted && (!lc->poweroff_ready || lc->nobody_to_wait_for)) {
            /* The computer has only now finished booting or restarting: give it the full time to shut down, once. */
            lc->deadline_restarted = true;
            lc->poweroff_ready = lc->nobody_to_wait_for = false;
            lc->shutdown_start_ms = now;
        }
        if (in->cmd_poweroff_ready && !lc->poweroff_ready) {
            lc->poweroff_ready = true;
            lc->poweroff_ready_ms = now;
        }
        bool ready_done = lc->poweroff_ready && (uint32_t)(now - lc->poweroff_ready_ms) >= P(POWEROFF_AFTER_READY_MS);
        bool timeout = (uint32_t)(now - lc->shutdown_start_ms) >= P(SHUTDOWN_TIMEOUT_S) * 1000u;
        if (in->button_held_ms >= PMU_BUTTON_FORCE_MS && !lc->forced) {
            lc->forced = true;
            pmu_ev_log(e, PMU_EV_BUTTON_FORCED_OFF, 0, now);
        }
        if (lc->forced && in->motion_locked) {
            release(lc, PMU_EV_BUTTON_FORCED_OFF, in->meas, e, now);
        } else if ((ready_done && in->motion_locked) || timeout) {       /* the arms may still be on their way down */
            if (!ready_done) pmu_ev_log(e, PMU_EV_SHUTDOWN_TIMEOUT, 0, now);
            release(lc, lc->shutdown_cause, in->meas, e, now);
        }
    }
    if (!o->released && in->force_off) release(lc, in->force_off, in->meas, e, now);
    /* The hardware has opened the main switch: do not close it again when the cause is gone (FW-14). */
    if (!o->released && opened) release(lc, PMU_EV_MAIN_SWITCH_OPENED, in->meas, e, now);

    bool fault = pmu_ev_count(e, PMU_SEV_FAULT) > 0;
    o->stop_planned = lc->shutting_down;
    o->shutdown_pending = lc->shutting_down;
    if (lc->shutting_down || o->released) o->pmu_state = PMU_ST_SHUTTING_DOWN;
    else if (in->update_running) o->pmu_state = PMU_ST_UPDATING;
    else if (fault) o->pmu_state = PMU_ST_FAULT;
    else o->pmu_state = lc->linux_seen ? PMU_ST_RUN : PMU_ST_WAIT_LINUX;

    /* LED precedence: SHUTTING_DOWN, FAULT, Linux state with a valid heartbeat, else BOOTING. */
    if (lc->shutting_down || o->released) o->led_state = PMU_LC_SHUTTING_DOWN;
    else if (fault || pmu_ev_active(e, PMU_EV_HEARTBEAT_LOST) || (in->arms_held && !in->hb_valid)) o->led_state = PMU_LC_FAULT;
    else if (in->hb_valid && in->linux_state != PMU_LC_UNKNOWN && in->linux_state <= PMU_LC_SHUTTING_DOWN)
        o->led_state = in->linux_state;
    else o->led_state = PMU_LC_BOOTING;
}
