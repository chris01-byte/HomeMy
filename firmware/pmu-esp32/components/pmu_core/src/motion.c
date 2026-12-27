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
    m->out_request = false;
    m->out_reset = false;
    m->fall_valid = m->bus_ready = m->idle_warning = m->held = m->hold_over = false;
    pmu_dr_off(&m->dr, false, now);
    phase(m, PMU_MO_PH_LOCKED, now);
}

/* The gate is open, wheels and lift are off, and nothing else is going on. */
static bool arms_only(const pmu_motion_t *m)
{
    return m->phase == PMU_MO_PH_ARMS_ONLY || m->phase == PMU_MO_PH_ARMS_WARN || m->phase == PMU_MO_PH_ARMS_DRIVE;
}

static void average_start(pmu_motion_t *m) { m->sum_ma = 0; m->sum_n = 0; }
static void average_add(pmu_motion_t *m, int32_t ma)
{
    if (ma == PMU_MEAS_INVALID) return;
    m->sum_ma += ma;
    m->sum_n++;
}
static int32_t average(const pmu_motion_t *m) { return m->sum_n ? (int32_t)(m->sum_ma / m->sum_n) : PMU_MEAS_INVALID; }

void pmu_mo_init(pmu_motion_t *m, uint32_t now_ms)
{
    memset(m, 0, sizeof *m);
    phase(m, PMU_MO_PH_LOCKED, now_ms);
    pmu_delay_init(&m->idle, now_ms);
    pmu_dr_init(&m->dr, now_ms);
}

uint8_t pmu_mo_enable(pmu_motion_t *m, uint16_t inhibit, uint8_t *reason, uint32_t now_ms)
{
    if (m->phase == PMU_MO_PH_ENABLED) return PMU_CR_DONE;
    if (m->phase == PMU_MO_PH_PARKING || m->phase == PMU_MO_PH_HOLDING) { *reason = PMU_REASON_STATE; return PMU_CR_REJECTED; }
    if (m->phase != PMU_MO_PH_LOCKED && m->phase != PMU_MO_PH_ARMS_ONLY) return PMU_CR_ACCEPTED;          /* already on its way */
    if (inhibit) {
        uint16_t real = (uint16_t)(inhibit & ~(1u << PMU_INH_START_DELAY));    /* a mere wait is named last */
        if (real) inhibit = real;
        uint8_t bit = 0;
        while (!(inhibit & (1u << bit))) bit++;
        *reason = (uint8_t)(bit + 1);
        return PMU_CR_REJECTED;
    }
    phase(m, m->phase == PMU_MO_PH_LOCKED ? PMU_MO_PH_WARN : PMU_MO_PH_ARMS_WARN, now_ms);
    return PMU_CR_ACCEPTED;
}

void pmu_mo_stop_planned(pmu_motion_t *m, uint32_t now_ms)
{
    if (m->phase == PMU_MO_PH_ENABLED || m->phase == PMU_MO_PH_HOLDING || arms_only(m)) {
        if (m->phase == PMU_MO_PH_ARMS_DRIVE) pmu_dr_off(&m->dr, false, now_ms);
        phase(m, PMU_MO_PH_PARKING, now_ms);
        pmu_delay_init(&m->f_park_i, now_ms);
    }
    else if (m->phase != PMU_MO_PH_LOCKED && m->phase != PMU_MO_PH_PARKING) lock(m, now_ms);
}

void pmu_mo_stop_now(pmu_motion_t *m, uint32_t now_ms)
{
    if (m->phase != PMU_MO_PH_LOCKED) lock(m, now_ms);
}

void pmu_mo_drive_stop(pmu_motion_t *m, bool base_moving, uint32_t now_ms)
{
    if (m->phase == PMU_MO_PH_LOCKED) return;
    if (!pmu_mo_open(m)) { lock(m, now_ms); return; }        /* still being enabled: nothing has moved yet */
    pmu_dr_off(&m->dr, base_moving, now_ms);
    if (m->phase == PMU_MO_PH_ENABLED || arms_only(m)) phase(m, PMU_MO_PH_ARMS_ONLY, now_ms);
}

static void defect(pmu_motion_t *m, pmu_events_t *e, int32_t motion_mv, uint32_t now)
{
    m->switch_defect = true;
    pmu_ev_set(e, PMU_EV_MOTION_SWITCH_DEFECT, true, motion_mv, now);
}

static void watch_closed_gate(pmu_motion_t *m, const pmu_mo_input_t *in, const pmu_params_t *p, pmu_events_t *e, uint32_t now)
{
    int32_t v = in->motion_mv;
    if (v == PMU_MEAS_INVALID) { m->fall_valid = m->bus_ready = false; return; }
    if (!m->fall_valid) {
        m->fall_valid = true;
        m->low_mv = m->sec_mv = v;
        m->low_ms = m->sec_ms = now;
        m->fall_seconds = 0;
    }
    if (v < PMU_MO_EMPTY_MV || v <= m->low_mv - P(SWITCH_FALL_MV)) {
        m->low_mv = v;
        m->low_ms = now;
        pmu_ev_set(e, PMU_EV_MOTION_SWITCH_DEFECT, false, v, now);      /* test passed: a person may clear a stored defect */
    } else if ((uint32_t)(now - m->low_ms) >= (uint32_t)P(SWITCH_CHECK_TIME_MS)) {
        defect(m, e, v, now);
        m->low_ms = now;
    }
    if ((uint32_t)(now - m->sec_ms) >= 1000u) {
        m->fall_seconds = m->sec_mv - v < PMU_MO_FALL_MV ? 0 : m->fall_seconds < 255 ? m->fall_seconds + 1 : 255;
        m->sec_mv = v;
        m->sec_ms = now;
    }
    m->bus_ready = v < PMU_MO_EMPTY_MV || (in->drives_off && m->fall_seconds >= PMU_MO_FALL_S);
}

static bool bus_up(const pmu_mo_input_t *in)
{
    return in->sys_mv != PMU_MEAS_INVALID && in->motion_mv != PMU_MEAS_INVALID &&
           in->motion_mv > in->sys_mv - PMU_MO_BUS_UP_MV;
}

/* A fault found while enabling: event of class "quittung", gate closed. */
static void fail(pmu_motion_t *m, pmu_events_t *e, uint16_t code, int32_t value, uint32_t now)
{
    pmu_ev_set(e, code, true, value, now);
    pmu_ev_set(e, code, false, value, now);
    lock(m, now);
}

static pmu_dr_result_t watch_branch(pmu_motion_t *m, const pmu_mo_input_t *in, const pmu_params_t *p, uint32_t now)
{
    pmu_dr_input_t i = {.drive_mv = in->drive_mv, .motion_mv = in->motion_mv, .flt = in->drive_flt, .drop_mv = P(BUS_DROP_STOP_MV)};
    return pmu_dr_update(&m->dr, &i, now);
}

/* The branch has failed (drive.h): which event says so? Its value goes to *value. */
static uint16_t branch_event(pmu_dr_result_t r, const pmu_mo_input_t *in, int32_t *value)
{
    *value = in->drive_mv;
    if (r == PMU_DR_STUCK) return PMU_EV_DRIVE_SWITCH_DEFECT;
    if (r == PMU_DR_TRIPPED && (in->motion_mv == PMU_MEAS_INVALID || in->motion_mv >= PMU_MO_FLT_UNDER_MV)) {
        *value = in->motion_ma_before;
        return PMU_EV_HW_DRIVE_OVERCURRENT;
    }
    return PMU_EV_DRIVE_NO_POWER;
}

/* The outgoing cables have no fuses (E3). Does the thinnest one last until the arms are down? 20 s: up to 24.5 A. */
static bool cable_lasts(int32_t ma, const pmu_params_t *p)
{
    return (int64_t)ma * ma / 1000000 * (P(IDLE_CHECK_MS) + P(ARMS_PARK_MAX_MS)) / 1000 <= PMU_MO_CABLE_A2S;
}

void pmu_mo_update(pmu_motion_t *m, const pmu_mo_input_t *in, const pmu_params_t *p, pmu_events_t *e, uint32_t now)
{
    if (m->phase == PMU_MO_PH_LOCKED) {
        watch_closed_gate(m, in, p, e, now);
        pmu_ev_set(e, PMU_EV_STANDSTILL_UNKNOWN, false, 0, now);
        pmu_ev_set(e, PMU_EV_ARMS_HELD, false, 0, now);
    }
    if (!in->arms_parked) m->park_news = true;
    else if (m->phase != PMU_MO_PH_PARKING && m->phase != PMU_MO_PH_HOLDING) m->park_news = false;

    if (m->phase != PMU_MO_PH_LOCKED && in->stop_now) lock(m, now);
    if (m->phase != PMU_MO_PH_LOCKED && m->phase != PMU_MO_PH_PARKING && in->stop_planned) pmu_mo_stop_planned(m, now);
    /* Wheels keep their last speed without a signal: no computer, no power for them. The arms are another matter. */
    if (in->linux_down) pmu_dr_off(&m->dr, in->base_moving, now);
    if ((m->phase == PMU_MO_PH_ENABLED || arms_only(m)) && in->hold) {
        m->held = true;
        pmu_ev_set(e, PMU_EV_ARMS_HELD, true, in->hold_value, now);
        phase(m, PMU_MO_PH_HOLDING, now);
    }
    /* Until the branch is asked for it must not come up with the motion bus. */
    if (m->phase == PMU_MO_PH_RAMP || m->phase == PMU_MO_PH_WAIT_CHOPPER || m->phase == PMU_MO_PH_PROBE) {
        if (watch_branch(m, in, p, now) == PMU_DR_STUCK) fail(m, e, PMU_EV_DRIVE_SWITCH_DEFECT, in->drive_mv, now);
    }
    uint32_t dt = now - m->phase_ms;     /* after the stop handling: a new phase starts at 0 */

    switch (m->phase) {
    case PMU_MO_PH_LOCKED:
        break;
    case PMU_MO_PH_WARN:
        if (in->inhibited) lock(m, now);
        else if (dt >= (uint32_t)P(MOTION_WARN_MS)) {
            average_start(m);
            phase(m, PMU_MO_PH_CHECK, now);
        }
        break;
    case PMU_MO_PH_CHECK:
        average_add(m, in->batt_ma);
        if (in->armed_sense) {                             /* the read-back proves nothing if it was set before */
            pmu_ev_set(e, PMU_EV_SELF_TEST_FAILED, true, 3, now);
            lock(m, now);
        } else if (dt >= PMU_MO_BASE_MS) {
            m->base_ma = average(m);
            m->out_reset = true;
            phase(m, PMU_MO_PH_PULSE, now);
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
            pmu_dr_watch(&m->dr, now);
            phase(m, PMU_MO_PH_RAMP, now);
        } else if (dt >= PMU_MO_ARM_TIMEOUT_MS) {
            fail(m, e, PMU_EV_LATCH_CLEARED, 1, now);      /* 1: latch could not be set */
        }
        break;
    case PMU_MO_PH_RAMP: {
        int32_t i = in->ramp_trip_ma != PMU_MEAS_INVALID ? in->ramp_trip_ma : in->motion_ma;
        if (in->ramp_trip_ma != PMU_MEAS_INVALID || (i != PMU_MEAS_INVALID && i > P(I_ENABLE_MAX_MA))) {
            fail(m, e, PMU_EV_ENABLE_OVERCURRENT, i, now);
        } else if (!in->armed_sense) {
            fail(m, e, PMU_EV_LATCH_CLEARED, in->latch_value, now);   /* cleared by the hardware */
        } else if (bus_up(in)) {
            if (dt <= PMU_MO_RAMP_MIN_MS) {                /* C400, R400 or R416 open: the next start hits hard */
                fail(m, e, PMU_EV_RAMP_TOO_FAST, (int32_t)dt, now);
                break;
            }
            phase(m, PMU_MO_PH_WAIT_CHOPPER, now);
        } else if (dt >= (uint32_t)P(RAMP_TIMEOUT_MS)) {
            int32_t drop = in->batt_mv != PMU_MEAS_INVALID && in->sys_mv != PMU_MEAS_INVALID ? in->batt_mv - in->sys_mv : 0;
            if (drop > PMU_MO_MAIN_DROP_MV) fail(m, e, PMU_EV_MAIN_SWITCH_DROP, drop, now);
            else fail(m, e, PMU_EV_RAMP_TIMEOUT, in->motion_mv, now);
        }
        break;
    }
    case PMU_MO_PH_WAIT_CHOPPER:
        if (!in->armed_sense) {
            fail(m, e, PMU_EV_LATCH_CLEARED, in->latch_value, now);
        } else if (in->chopper_ready) {
            average_start(m);
            phase(m, PMU_MO_PH_PROBE, now);
        } else if (dt >= (uint32_t)P(CHOP_READY_WAIT_MS)) {
            fail(m, e, PMU_EV_CHOP_NOT_READY, in->motion_mv, now);
        }
        break;
    case PMU_MO_PH_PROBE: {
        /* Resistor bank on the battery: 7 to 10 A more than before the gate opened, while the drives stand still. */
        if (!in->armed_sense) {
            fail(m, e, PMU_EV_LATCH_CLEARED, in->latch_value, now);
            break;
        }
        if (!in->chopper_ready) {
            fail(m, e, PMU_EV_CHOP_NOT_READY, in->motion_mv, now);
            break;
        }
        if (dt < PMU_MO_PROBE_MS) break;
        average_add(m, in->batt_ma);
        if (dt < PMU_MO_PROBE_MS + PMU_MO_BASE_MS) break;
        int32_t after = average(m);
        if (after != PMU_MEAS_INVALID && m->base_ma != PMU_MEAS_INVALID && after - m->base_ma > P(I_CHOP_STUCK_MA)) {
            fail(m, e, PMU_EV_CHOP_STUCK_ON, after - m->base_ma, now);
            break;
        }
        pmu_dr_on(&m->dr, now);
        phase(m, PMU_MO_PH_DRIVE, now);
        break;
    }
    case PMU_MO_PH_DRIVE: {
        if (!in->armed_sense) {
            fail(m, e, PMU_EV_LATCH_CLEARED, in->latch_value, now);
            break;
        }
        if (!in->chopper_ready) {
            fail(m, e, PMU_EV_CHOP_NOT_READY, in->motion_mv, now);
            break;
        }
        pmu_dr_result_t r = watch_branch(m, in, p, now);
        if (r == PMU_DR_OK) break;
        if (r != PMU_DR_UP) {
            int32_t value;
            uint16_t code = branch_event(r, in, &value);
            fail(m, e, code, value, now);
            break;
        }
        phase(m, PMU_MO_PH_ENABLED, now);
        m->enabled_ms = m->moved_ms = now;
        m->idle_seen = false;
        pmu_delay_init(&m->idle, now);
        pmu_delay_init(&m->idle_hard, now);
        pmu_delay_init(&m->f_drop, now);
        break;
    }
    case PMU_MO_PH_ENABLED:
    case PMU_MO_PH_ARMS_ONLY:
    case PMU_MO_PH_ARMS_WARN:
    case PMU_MO_PH_ARMS_DRIVE:
    case PMU_MO_PH_HOLDING:
    case PMU_MO_PH_PARKING: {
        if (!in->armed_sense) {
            fail(m, e, PMU_EV_LATCH_CLEARED, in->latch_value, now);
            break;
        }
        /* FW-68: a bad contact at the gate driver leaves the MOSFETs half open. */
        int32_t drop = in->sys_mv != PMU_MEAS_INVALID && in->motion_mv != PMU_MEAS_INVALID ? in->sys_mv - in->motion_mv : 0;
        if (pmu_delay_update(&m->f_drop, drop > P(BUS_DROP_STOP_MV), now, PMU_MO_DROP_MS, 0)) {
            fail(m, e, PMU_EV_MOTION_BUS_DROP, drop, now);
            break;
        }
        /* FW-23: the switch for wheels and lift. One that does not open takes everything down. One that fails while it is
         * on is off by now: the arms go down as planned, they are not to blame. */
        pmu_dr_result_t r = watch_branch(m, in, p, now);
        if (r == PMU_DR_STUCK) {
            fail(m, e, PMU_EV_DRIVE_SWITCH_DEFECT, in->drive_mv, now);
            break;
        }
        if (r == PMU_DR_UP && m->phase == PMU_MO_PH_ARMS_DRIVE) {
            phase(m, PMU_MO_PH_ENABLED, now);
            m->moved_ms = now;
            dt = 0;
        } else if (r != PMU_DR_OK && r != PMU_DR_UP) {
            int32_t value;
            uint16_t code = branch_event(r, in, &value);
            pmu_ev_set(e, code, true, value, now);
            pmu_ev_set(e, code, false, value, now);
            pmu_dr_off(&m->dr, !in->motion_idle, now);
            if (m->phase != PMU_MO_PH_PARKING) {
                pmu_mo_stop_planned(m, now);
                dt = 0;
            }
        }
        /* Idle current check (FW-52): current flows although Linux reports standstill. The event asks for a planned stop:
         * arms that hold something heavy must not drop. If a cable would not last that long, the gate closes at once. */
        bool still_now = in->motion_idle || (m->phase == PMU_MO_PH_HOLDING && dt >= PMU_MO_HOLD_STILL_MS);
        int32_t i_idle = still_now && in->motion_ma != PMU_MEAS_INVALID ? in->motion_ma : 0;
        uint32_t ic = (uint32_t)P(IDLE_CHECK_MS);
        if (pmu_delay_update(&m->idle_hard, !cable_lasts(i_idle, p), now, ic, 0)) {
            fail(m, e, PMU_EV_IDLE_CURRENT, in->motion_ma, now);
            break;
        }
        if (pmu_delay_update(&m->idle, i_idle > P(IDLE_CURRENT_MA), now, ic, 0) && !pmu_ev_active(e, PMU_EV_IDLE_CURRENT)) {
            pmu_ev_set(e, PMU_EV_IDLE_CURRENT, true, in->motion_ma, now);
            pmu_ev_set(e, PMU_EV_IDLE_CURRENT, false, in->motion_ma, now);
        }
        if (in->motion_idle) m->idle_seen = true;
        else m->moved_ms = now;
        uint32_t enabled_for = now - m->enabled_ms, still = now - m->moved_ms, limit = (uint32_t)P(IDLE_LOCK_MIN) * 60000u;
        pmu_ev_set(e, PMU_EV_STANDSTILL_UNKNOWN, !m->idle_seen && enabled_for >= PMU_MO_BLIND_MS,
                   (int32_t)(enabled_for / 60000u), now);
        if (m->phase == PMU_MO_PH_ARMS_WARN) {
            if (in->inhibited) phase(m, PMU_MO_PH_ARMS_ONLY, now);
            else if (dt >= (uint32_t)P(MOTION_WARN_MS)) {
                pmu_dr_on(&m->dr, now);
                phase(m, PMU_MO_PH_ARMS_DRIVE, now);
            }
            break;
        }
        if (m->phase == PMU_MO_PH_ENABLED || arms_only(m)) {
            m->idle_warning = limit && still >= limit;
            if (m->idle_warning && still >= limit + (uint32_t)P(MOTION_WARN_MS)) {
                pmu_ev_log(e, PMU_EV_IDLE_LOCK, P(IDLE_LOCK_MIN), now);
                pmu_mo_stop_planned(m, now);
                m->idle_warning = false;
            }
            break;
        }
        m->idle_warning = false;
        /* Wheels and lift without power stand, and nobody can measure that any more. */
        bool parked = m->park_news && in->arms_parked && (in->motion_idle || m->dr.gone);
        if (m->phase == PMU_MO_PH_HOLDING) {
            if (parked) {
                pmu_ev_log(e, PMU_EV_MOTION_STOPPED_PLANNED, 0, now);
                lock(m, now);
            } else if (dt >= (uint32_t)P(ARMS_HOLD_MAX_MIN) * 60000u) {
                m->hold_over = true;
                pmu_mo_stop_planned(m, now);
            }
            break;
        }
        int32_t i = in->batt_ma != PMU_MEAS_INVALID ? in->batt_ma : in->motion_ma;
        bool high = pmu_delay_update(&m->f_park_i, i != PMU_MEAS_INVALID && i > P(I_STOP_MA), now, PMU_MO_PARK_I_MS, 0);
        if (parked || high || dt >= (uint32_t)P(ARMS_PARK_MAX_MS)) {
            pmu_ev_log(e, PMU_EV_MOTION_STOPPED_PLANNED, parked ? 0 : high ? 2 : 1, now);  /* 1: time limit, 2: current */
            lock(m, now);
        }
        break;
    }
    }
}

uint8_t pmu_mo_state(const pmu_motion_t *m)
{
    switch (m->phase) {
    case PMU_MO_PH_WARN:
    case PMU_MO_PH_CHECK: return PMU_MS_CHECKING;
    case PMU_MO_PH_PULSE:
    case PMU_MO_PH_WAIT_ARMED:
    case PMU_MO_PH_RAMP:
    case PMU_MO_PH_WAIT_CHOPPER:
    case PMU_MO_PH_PROBE:
    case PMU_MO_PH_DRIVE: return PMU_MS_ARMING;
    case PMU_MO_PH_ENABLED: return PMU_MS_ENABLED;
    case PMU_MO_PH_ARMS_ONLY:
    case PMU_MO_PH_ARMS_WARN:
    case PMU_MO_PH_ARMS_DRIVE: return PMU_MS_ARMS_ONLY;
    case PMU_MO_PH_PARKING: return PMU_MS_STOPPING_PLANNED;
    case PMU_MO_PH_HOLDING: return PMU_MS_HOLDING;
    default: return PMU_MS_LOCKED;
    }
}

bool pmu_mo_locked(const pmu_motion_t *m) { return m->phase == PMU_MO_PH_LOCKED; }
bool pmu_mo_park_request(const pmu_motion_t *m) { return m->phase == PMU_MO_PH_PARKING || m->phase == PMU_MO_PH_HOLDING; }

bool pmu_mo_warning(const pmu_motion_t *m)
{
    return m->phase == PMU_MO_PH_WARN || m->phase == PMU_MO_PH_ARMS_WARN || m->idle_warning || m->hold_over;
}
bool pmu_mo_wait(const pmu_motion_t *m)
{
    return m->phase == PMU_MO_PH_LOCKED ? !m->bus_ready : m->phase == PMU_MO_PH_ARMS_ONLY && !m->dr.gone;
}
bool pmu_mo_ramp(const pmu_motion_t *m) { return m->phase == PMU_MO_PH_RAMP; }
bool pmu_mo_open(const pmu_motion_t *m)
{
    return m->phase == PMU_MO_PH_ENABLED || arms_only(m) || m->phase == PMU_MO_PH_PARKING || m->phase == PMU_MO_PH_HOLDING;
}

uint16_t pmu_mo_hold_left_s(const pmu_motion_t *m, const pmu_params_t *p, uint32_t now)
{
    if (!m->held) return PMU_INVALID_U16;
    uint32_t limit = m->phase == PMU_MO_PH_HOLDING ? (uint32_t)P(ARMS_HOLD_MAX_MIN) * 60000u : (uint32_t)P(ARMS_PARK_MAX_MS);
    uint32_t dt = now - m->phase_ms;
    return dt >= limit ? 0 : (uint16_t)((limit - dt + 999u) / 1000u);
}

uint32_t pmu_mo_open_since(const pmu_motion_t *m) { return m->enabled_ms; }
