#include "pmu/motion.h"

#include <string.h>

#include "pmu/proto.h"

#define P(name) ((int32_t)pmu_param_get(p, PMU_P_##name))

static void phase(pmu_motion_t *m, pmu_mo_phase_t ph, uint32_t now)
{
    m->phase = ph;
    m->phase_ms = now;
}

static void lock(pmu_motion_t *m, uint32_t now)
{
    bool was_open = m->phase >= PMU_MO_PH_RAMP;
    m->out_request = false;
    m->out_reset = false;
    phase(m, PMU_MO_PH_LOCKED, now);
    if (was_open) {                      /* FW-65: test the switch after every stop */
        m->post_check = true;
        m->post_check_ms = now;
    }
}

void pmu_mo_init(pmu_motion_t *m, uint32_t now_ms)
{
    memset(m, 0, sizeof *m);
    phase(m, PMU_MO_PH_LOCKED, now_ms);
    pmu_delay_init(&m->idle, now_ms);
}

uint8_t pmu_mo_enable(pmu_motion_t *m, uint16_t inhibit, uint8_t *reason, uint32_t now_ms)
{
    if (m->phase == PMU_MO_PH_ENABLED) return PMU_CR_DONE;
    if (m->phase == PMU_MO_PH_PARKING) { *reason = PMU_REASON_STATE; return PMU_CR_REJECTED; }
    if (m->phase != PMU_MO_PH_LOCKED) return PMU_CR_ACCEPTED;          /* already on its way */
    if (inhibit) {
        uint16_t real = (uint16_t)(inhibit & ~(1u << PMU_INH_START_DELAY));    /* a mere wait is named last */
        if (real) inhibit = real;
        uint8_t bit = 0;
        while (!(inhibit & (1u << bit))) bit++;
        *reason = (uint8_t)(bit + 1);
        return PMU_CR_REJECTED;
    }
    m->post_check = false;               /* the check before enabling covers it */
    phase(m, PMU_MO_PH_CHECK, now_ms);
    return PMU_CR_ACCEPTED;
}

void pmu_mo_stop_planned(pmu_motion_t *m, uint32_t now_ms)
{
    if (m->phase == PMU_MO_PH_ENABLED) phase(m, PMU_MO_PH_PARKING, now_ms);
    else if (m->phase != PMU_MO_PH_LOCKED && m->phase != PMU_MO_PH_PARKING) lock(m, now_ms);
}

void pmu_mo_stop_now(pmu_motion_t *m, uint32_t now_ms)
{
    if (m->phase != PMU_MO_PH_LOCKED) lock(m, now_ms);
}

static bool switch_open(const pmu_mo_input_t *in, const pmu_params_t *p)
{
    return in->batt_mv != PMU_MEAS_INVALID && in->motion_mv != PMU_MEAS_INVALID &&
           in->motion_mv <= in->batt_mv - P(SWITCH_CHECK_DROP_MV);
}

static bool bus_up(const pmu_mo_input_t *in, const pmu_params_t *p)
{
    return in->batt_mv != PMU_MEAS_INVALID && in->motion_mv != PMU_MEAS_INVALID &&
           in->motion_mv > in->batt_mv - P(SWITCH_CHECK_DROP_MV);
}

void pmu_mo_update(pmu_motion_t *m, const pmu_mo_input_t *in, const pmu_params_t *p, pmu_events_t *e, uint32_t now)
{

    /* Switch test after a stop (FW-65): the bus must fall clearly below the battery within the test time. */
    if (m->phase == PMU_MO_PH_LOCKED && switch_open(in, p))      /* passed test: a stored defect may be cleared */
        pmu_ev_set(e, PMU_EV_MOTION_SWITCH_DEFECT, false, in->motion_mv, now);
    if (m->post_check && m->phase == PMU_MO_PH_LOCKED) {
        if (switch_open(in, p)) m->post_check = false;
        else if ((uint32_t)(now - m->post_check_ms) >= (uint32_t)P(SWITCH_CHECK_TIME_MS)) {
            m->post_check = false;
            m->switch_defect = true;
            pmu_ev_set(e, PMU_EV_MOTION_SWITCH_DEFECT, true, in->motion_mv, now);
        }
    }

    if (m->phase != PMU_MO_PH_LOCKED && in->stop_now) lock(m, now);
    if (m->phase != PMU_MO_PH_LOCKED && m->phase != PMU_MO_PH_PARKING && in->stop_planned) pmu_mo_stop_planned(m, now);
    uint32_t dt = now - m->phase_ms;     /* after the stop handling: a new phase starts at 0 */

    switch (m->phase) {
    case PMU_MO_PH_LOCKED:
        break;
    case PMU_MO_PH_CHECK:
        if (switch_open(in, p)) {
            m->out_reset = true;
            phase(m, PMU_MO_PH_PULSE, now);
        } else if (dt >= (uint32_t)P(SWITCH_CHECK_TIME_MS)) {
            m->switch_defect = true;
            pmu_ev_set(e, PMU_EV_MOTION_SWITCH_DEFECT, true, in->motion_mv, now);
            lock(m, now);
        }
        break;
    case PMU_MO_PH_PULSE:
        if (dt >= PMU_MO_RESET_PULSE_MS) {
            m->out_reset = false;
            phase(m, PMU_MO_PH_WAIT_ARMED, now);
        }
        break;
    case PMU_MO_PH_WAIT_ARMED:
        if (in->armed_sense) {
            m->out_request = true;
            phase(m, PMU_MO_PH_RAMP, now);
        } else if (dt >= PMU_MO_ARM_TIMEOUT_MS) {
            pmu_ev_set(e, PMU_EV_LATCH_CLEARED, true, 1, now);     /* 1: latch could not be set */
            pmu_ev_set(e, PMU_EV_LATCH_CLEARED, false, 1, now);
            lock(m, now);
        }
        break;
    case PMU_MO_PH_RAMP:
        if (!in->armed_sense) {
            pmu_ev_set(e, PMU_EV_LATCH_CLEARED, true, 2, now);     /* 2: cleared by the hardware */
            pmu_ev_set(e, PMU_EV_LATCH_CLEARED, false, 2, now);
            lock(m, now);
        } else if (bus_up(in, p)) {
            phase(m, PMU_MO_PH_WAIT_CHOPPER, now);
            pmu_delay_init(&m->idle, now);
        } else if (dt >= (uint32_t)P(RAMP_TIMEOUT_MS)) {
            pmu_ev_set(e, PMU_EV_RAMP_TIMEOUT, true, in->motion_mv, now);
            pmu_ev_set(e, PMU_EV_RAMP_TIMEOUT, false, in->motion_mv, now);
            lock(m, now);
        }
        break;
    case PMU_MO_PH_WAIT_CHOPPER:
        if (!in->armed_sense) {
            pmu_ev_set(e, PMU_EV_LATCH_CLEARED, true, 2, now);
            pmu_ev_set(e, PMU_EV_LATCH_CLEARED, false, 2, now);
            lock(m, now);
        } else if (in->chopper_ready) {
            phase(m, PMU_MO_PH_ENABLED, now);
            m->enabled_ms = now;
            pmu_delay_init(&m->idle, now);
        } else if (dt >= (uint32_t)P(CHOP_READY_WAIT_MS)) {
            pmu_ev_set(e, PMU_EV_CHOP_NOT_READY, true, in->motion_mv, now);
            lock(m, now);
        }
        break;
    case PMU_MO_PH_ENABLED:
    case PMU_MO_PH_PARKING: {
        if (!in->armed_sense) {
            pmu_ev_set(e, PMU_EV_LATCH_CLEARED, true, 2, now);
            pmu_ev_set(e, PMU_EV_LATCH_CLEARED, false, 2, now);
            lock(m, now);
            break;
        }
        /* Idle current check (FW-52): current flows although Linux reports standstill. */
        bool hi = in->motion_idle && in->motion_ma != PMU_MEAS_INVALID && in->motion_ma > P(IDLE_CURRENT_MA);
        uint32_t ic = (uint32_t)P(IDLE_CHECK_MS);
        if (pmu_delay_update(&m->idle, hi, now, ic, 0)) {
            pmu_ev_set(e, PMU_EV_IDLE_CURRENT, true, in->motion_ma, now);
            pmu_ev_set(e, PMU_EV_IDLE_CURRENT, false, in->motion_ma, now);
            lock(m, now);
            break;
        }
        if (m->phase == PMU_MO_PH_PARKING &&
            (in->arms_parked || dt >= (uint32_t)P(ARMS_PARK_MAX_MS))) {
            pmu_ev_log(e, PMU_EV_MOTION_STOPPED_PLANNED, in->arms_parked ? 0 : 1, now);  /* 1: time limit */
            lock(m, now);
        }
        break;
    }
    }
}

uint8_t pmu_mo_state(const pmu_motion_t *m)
{
    switch (m->phase) {
    case PMU_MO_PH_CHECK: return PMU_MS_CHECKING;
    case PMU_MO_PH_PULSE:
    case PMU_MO_PH_WAIT_ARMED:
    case PMU_MO_PH_RAMP:
    case PMU_MO_PH_WAIT_CHOPPER: return PMU_MS_ARMING;
    case PMU_MO_PH_ENABLED: return PMU_MS_ENABLED;
    case PMU_MO_PH_PARKING: return PMU_MS_STOPPING_PLANNED;
    default: return PMU_MS_LOCKED;
    }
}

bool pmu_mo_locked(const pmu_motion_t *m) { return m->phase == PMU_MO_PH_LOCKED; }
bool pmu_mo_park_request(const pmu_motion_t *m) { return m->phase == PMU_MO_PH_PARKING; }

bool pmu_mo_open(const pmu_motion_t *m) { return m->phase == PMU_MO_PH_ENABLED || m->phase == PMU_MO_PH_PARKING; }
uint32_t pmu_mo_open_since(const pmu_motion_t *m) { return m->enabled_ms; }
