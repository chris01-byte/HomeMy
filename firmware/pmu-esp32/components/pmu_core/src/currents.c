#include "pmu/currents.h"

#include <string.h>

#define P(name) ((int32_t)pmu_param_get(p, PMU_P_##name))
#define VALID(v) ((v) != PMU_MEAS_INVALID)

void pmu_cur_init(pmu_currents_t *c, uint32_t now)
{
    memset(c, 0, sizeof *c);
    pmu_delay_init(&c->f_other, now);
    pmu_delay_init(&c->f_motion_above, now);
    pmu_delay_init(&c->f_locked, now);
    pmu_delay_init(&c->f_reverse, now);
}

bool pmu_cur_update(pmu_currents_t *c, const pmu_params_t *p, const pmu_meas_t *x, bool open, bool locked, pmu_events_t *e,
                    uint32_t now, uint32_t dt)
{
    /* Gate open: what the battery delivers and the drives do not take goes to the computer and the small outputs. More
     * than that is a partial short between main switch and outputs, or a broken measuring connection. */
    bool both = VALID(x->batt_ma) && VALID(x->motion_ma);
    int32_t other = both ? x->batt_ma - x->motion_ma : 0;
    bool a = pmu_delay_update(&c->f_other, open && other > P(I_OTHER_MAX_MA), now, PMU_CUR_FILTER_MS, 0);
    bool b = pmu_delay_update(&c->f_motion_above, open && other < -PMU_CUR_MOTION_ABOVE_MA, now, PMU_CUR_FILTER_MS, 0);
    pmu_ev_set(e, PMU_EV_CURRENT_MISMATCH, a || b, other, now);

    /* Gate closed: the drives cannot take it. */
    bool leak = pmu_delay_update(&c->f_locked, locked && VALID(x->batt_ma) && x->batt_ma > P(I_LOCKED_MAX_MA), now,
                                 PMU_CUR_FILTER_MS, 0);
    pmu_ev_set(e, PMU_EV_LOCKED_CURRENT, leak, x->batt_ma, now);

    /* Current into the battery: braking energy that the reverse blocking should keep away from it (BAT-003). */
    bool rev = VALID(x->batt_ma) && x->batt_ma < -P(I_REVERSE_MA);
    if (rev) c->reverse_mams += -(int64_t)x->batt_ma * dt;
    bool was = c->reverse;
    if (VALID(x->batt_ma)) c->reverse = pmu_delay_update(&c->f_reverse, rev, now, PMU_REV_DETECT_MS, PMU_REV_END_MS);
    if (c->reverse && !was && c->had_reverse && (uint32_t)(now - c->reverse_end_ms) < PMU_REV_REPEAT_MS) c->stop_reverse = true;
    if (c->reverse && c->reverse_mams > (int64_t)P(REVERSE_CHARGE_MAX_MAS) * 1000) c->stop_reverse = true;
    pmu_ev_set(e, PMU_EV_REVERSE_CURRENT, c->reverse, x->batt_ma, now);
    pmu_ev_set(e, PMU_EV_REVERSE_STOP, c->stop_reverse, (int32_t)(c->reverse_mams / 1000), now);
    if (!c->reverse && was) {
        pmu_ev_log(e, PMU_EV_REVERSE_CHARGE, (int32_t)(c->reverse_mams / 1000), now);
        c->had_reverse = true;
        c->reverse_end_ms = now;
        c->stop_reverse = false;
    }
    if (!rev && !c->reverse) c->reverse_mams = 0;
    return leak;
}
