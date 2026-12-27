#include "pmu/drive.h"

#include <string.h>

static void restart(pmu_drive_t *d, uint32_t now)
{
    d->since_ms = d->low_ms = now;
    d->low_mv = PMU_MEAS_INVALID;
    d->up = d->gone = d->opened = false;
    pmu_delay_init(&d->f_drop, now);
    pmu_delay_init(&d->f_flt, now);
}

void pmu_dr_init(pmu_drive_t *d, uint32_t now_ms)
{
    memset(d, 0, sizeof *d);
    restart(d, now_ms);
}

void pmu_dr_on(pmu_drive_t *d, uint32_t now_ms)
{
    if (d->request) return;
    restart(d, now_ms);
    d->request = true;
}

void pmu_dr_off(pmu_drive_t *d, bool moving, uint32_t now_ms)
{
    if (!d->request) return;
    restart(d, now_ms);
    d->request = false;
    d->moving = moving;
}

void pmu_dr_watch(pmu_drive_t *d, uint32_t now_ms)
{
    restart(d, now_ms);
    d->request = d->moving = false;
}

static pmu_dr_result_t closed_switch(pmu_drive_t *d, const pmu_dr_input_t *in, uint32_t now)
{
    if (pmu_delay_update(&d->f_flt, in->flt, now, PMU_DR_FLT_MS, 0)) return PMU_DR_TRIPPED;
    if (in->motion_mv == PMU_MEAS_INVALID) return PMU_DR_OK;          /* seen by the checks of the motion bus */
    int32_t drop = in->motion_mv - (in->drive_mv == PMU_MEAS_INVALID ? 0 : in->drive_mv);
    if (!d->up) {
        if (drop < PMU_DR_UP_MV) {
            d->up = true;
            pmu_delay_init(&d->f_drop, now);
            return PMU_DR_UP;
        }
        return (uint32_t)(now - d->since_ms) >= PMU_DR_RAMP_MS ? PMU_DR_DEAD : PMU_DR_OK;
    }
    return pmu_delay_update(&d->f_drop, drop > in->drop_mv, now, PMU_DR_DROP_MS, 0) ? PMU_DR_DROP : PMU_DR_OK;
}

static pmu_dr_result_t open_switch(pmu_drive_t *d, const pmu_dr_input_t *in, uint32_t now)
{
    int32_t v = in->drive_mv;
    if (v == PMU_MEAS_INVALID)                                        /* without a measurement nothing is proved */
        return (uint32_t)(now - d->low_ms) >= PMU_DR_FALL_MS ? PMU_DR_STUCK : PMU_DR_OK;
    if (d->low_mv == PMU_MEAS_INVALID) d->low_mv = v;
    if (v > d->low_mv + PMU_DR_RISE_MV) return PMU_DR_STUCK;
    if (in->motion_mv != PMU_MEAS_INVALID && v > in->motion_mv + PMU_DR_RISE_MV) return PMU_DR_STUCK;
    if (v < PMU_DR_OFF_MV) {
        d->gone = d->opened = true;
        if (v < d->low_mv) d->low_mv = v;
        d->low_ms = now;
        return PMU_DR_OK;
    }
    if (in->motion_mv != PMU_MEAS_INVALID && v <= in->motion_mv - PMU_DR_UP_MV) d->opened = true;
    if (d->moving && !d->opened && (uint32_t)(now - d->since_ms) >= PMU_DR_OPEN_MS) return PMU_DR_STUCK;
    if (v <= d->low_mv - PMU_DR_FALL_MV) {
        d->low_mv = v;
        d->low_ms = now;
    }
    return (uint32_t)(now - d->low_ms) >= PMU_DR_FALL_MS ? PMU_DR_STUCK : PMU_DR_OK;
}

pmu_dr_result_t pmu_dr_update(pmu_drive_t *d, const pmu_dr_input_t *in, uint32_t now_ms)
{
    return d->request ? closed_switch(d, in, now_ms) : open_switch(d, in, now_ms);
}
