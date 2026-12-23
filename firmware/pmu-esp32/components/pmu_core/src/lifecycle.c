#include "pmu/lifecycle.h"

#include <string.h>

#include "pmu/proto.h"

#define P(name) ((uint32_t)pmu_param_get(p, PMU_P_##name))

void pmu_lc_init(pmu_lifecycle_t *lc, uint32_t now_ms)
{
    memset(lc, 0, sizeof *lc);
    lc->start_ms = now_ms;
    lc->out.main_hold = true;            /* FW-10: take over the self-hold at once */
    lc->out.pmu_state = PMU_ST_WAIT_LINUX;
    lc->out.led_state = PMU_LC_BOOTING;
}

static void start_shutdown(pmu_lifecycle_t *lc, uint16_t cause, bool linux_absent, uint32_t now)
{
    lc->shutting_down = true;
    lc->shutdown_cause = cause;
    lc->shutdown_start_ms = now;
    if (linux_absent) {                  /* Linux never reported: nobody to wait for */
        lc->poweroff_ready = true;
        lc->poweroff_ready_ms = now;
    }
}

void pmu_lc_update(pmu_lifecycle_t *lc, const pmu_lc_input_t *in, const pmu_params_t *p, pmu_events_t *e,
                   uint32_t now)
{
    pmu_lc_output_t *o = &lc->out;
    if (o->released) return;
    if (in->hb_valid) lc->linux_seen = true;

    bool start_timeout = !lc->linux_seen && (uint32_t)(now - lc->start_ms) >= P(LINUX_START_TIMEOUT_S) * 1000u;
    pmu_ev_set(e, PMU_EV_LINUX_START_TIMEOUT, start_timeout, 0, now);
    pmu_ev_set(e, PMU_EV_HEARTBEAT_LOST, lc->linux_seen && !in->hb_valid, 0, now);

    /* Idle power-off: Linux ready but not operating, motion locked, for idle_poweroff_min (0 = never). */
    bool idle = P(IDLE_POWEROFF_MIN) > 0 && in->hb_valid && in->motion_locked &&
                (in->linux_state == PMU_LC_READY || in->linux_state == PMU_LC_READY_LIMITED);
    if (!idle) lc->idle_tracking = false;
    else if (!lc->idle_tracking) { lc->idle_tracking = true; lc->idle_since_ms = now; }
    bool idle_due = idle && (uint32_t)(now - lc->idle_since_ms) >= P(IDLE_POWEROFF_MIN) * 60000u;

    /* Decision 2026-12-19: Linux crashed or hangs. A restart of Linux (about a minute) stays well below this. */
    bool lost = lc->linux_seen && !in->hb_valid;
    if (!lost) lc->lost_tracking = false;
    else if (!lc->lost_tracking) { lc->lost_tracking = true; lc->lost_since_ms = now; }
    bool lost_due = lost && (uint32_t)(now - lc->lost_since_ms) >= P(LINUX_LOST_POWEROFF_MIN) * 60000u;

    if (!lc->shutting_down) {
        bool absent = !lc->linux_seen;
        if (in->button_short) {
            pmu_ev_log(e, PMU_EV_BUTTON_SHUTDOWN, 0, now);
            start_shutdown(lc, PMU_EV_BUTTON_SHUTDOWN, absent, now);
        } else if (in->cmd_shutdown) {
            start_shutdown(lc, 0, absent, now);
        } else if (pmu_ev_active(e, PMU_EV_UV_SHUTDOWN)) {
            start_shutdown(lc, PMU_EV_UV_SHUTDOWN, absent, now);
        } else if (pmu_ev_active(e, PMU_EV_T_SHUTDOWN)) {
            start_shutdown(lc, PMU_EV_T_SHUTDOWN, absent, now);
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
        if (in->cmd_poweroff_ready && !lc->poweroff_ready) {
            lc->poweroff_ready = true;
            lc->poweroff_ready_ms = now;
        }
        bool ready_done = lc->poweroff_ready && (uint32_t)(now - lc->poweroff_ready_ms) >= P(POWEROFF_AFTER_READY_MS);
        bool timeout = (uint32_t)(now - lc->shutdown_start_ms) >= P(SHUTDOWN_TIMEOUT_S) * 1000u;
        if (in->force_off) ready_done = true;
        if (ready_done || timeout) {
            if (!ready_done) pmu_ev_log(e, PMU_EV_SHUTDOWN_TIMEOUT, 0, now);
            pmu_ev_log(e, PMU_EV_POWER_OFF, lc->shutdown_cause, now);
            o->main_hold = false;
            o->released = true;
        }
    }

    bool fault = pmu_ev_count(e, PMU_SEV_FAULT) > 0;
    o->stop_planned = lc->shutting_down;
    o->shutdown_pending = lc->shutting_down;
    if (lc->shutting_down) o->pmu_state = PMU_ST_SHUTTING_DOWN;
    else if (in->update_running) o->pmu_state = PMU_ST_UPDATING;
    else if (fault) o->pmu_state = PMU_ST_FAULT;
    else o->pmu_state = lc->linux_seen ? PMU_ST_RUN : PMU_ST_WAIT_LINUX;

    /* LED precedence: SHUTTING_DOWN, FAULT, Linux state with a valid heartbeat, else BOOTING. */
    if (lc->shutting_down) o->led_state = PMU_LC_SHUTTING_DOWN;
    else if (fault || pmu_ev_active(e, PMU_EV_HEARTBEAT_LOST)) o->led_state = PMU_LC_FAULT;
    else if (in->hb_valid && in->linux_state != PMU_LC_UNKNOWN && in->linux_state <= PMU_LC_SHUTTING_DOWN)
        o->led_state = in->linux_state;
    else o->led_state = PMU_LC_BOOTING;
}
