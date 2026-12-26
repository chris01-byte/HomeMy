#pragma once
/*
 * Battery current checked against the state of the motion gate (FW-53, FW-54): faults that no fuse and no hardware
 * threshold sees, because the current is too small or flows the wrong way.
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/events.h"
#include "pmu/measure.h"
#include "pmu/params.h"

#define PMU_CUR_FILTER_MS 1000u
#define PMU_CUR_MOTION_ABOVE_MA 7000    /* motion current this far above the battery current: one reading is wrong */
#define PMU_REV_DETECT_MS 300u          /* a healthy reverse blocking conducts for up to 0.19 s after a current peak */
#define PMU_REV_END_MS 1000u
#define PMU_REV_REPEAT_MS 600000u       /* a second reverse current within this time stops motion */

typedef struct {
    pmu_delay_t f_other, f_motion_above, f_locked, f_reverse;
    bool reverse, had_reverse, stop_reverse;
    uint32_t reverse_end_ms;
    int64_t reverse_mams;               /* charge of the running event */
} pmu_currents_t;

void pmu_cur_init(pmu_currents_t *c, uint32_t now_ms);
/* open: motion is enabled or parking; locked: gate closed and nothing in progress. Returns true if the self-hold has
 * to be released at once: the battery delivers current that must not flow with the drives locked. */
bool pmu_cur_update(pmu_currents_t *c, const pmu_params_t *p, const pmu_meas_t *x, bool open, bool locked, pmu_events_t *e,
                    uint32_t now_ms, uint32_t dt_ms);
