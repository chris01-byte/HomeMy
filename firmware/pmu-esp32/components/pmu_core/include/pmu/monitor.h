#pragma once
/*
 * Threshold monitoring in stages (FW-40 to FW-44, FW-50, temperature stages of 2026-12-18). Every check uses
 * a delay filter with the delay of its parameter in both directions; temperature stages clear only below
 * threshold minus t_hysteresis_dc. Events are raised and cleared through pmu_events_t.
 * The motion switch itself is not handled here; the monitor only reports what must inhibit or stop motion.
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/events.h"
#include "pmu/measure.h"
#include "pmu/params.h"

#define PMU_MEAS_LOSS_MS 1000u      /* a measurement missing this long raises MEAS_INVALID */

typedef struct {
    pmu_delay_t f_uv[3], f_dip, f_ov_warn, f_ov_stop, f_i_warn, f_i_stop, f_t[3], f_t_sensor, f_chop_temp;
    pmu_delay_t loss_batt, loss_sys, loss_motion;
    uint8_t uv_stage;   /* 0..3 */
    uint8_t t_stage;    /* 0..3 */
    uint8_t i_stage;    /* 0 none, 1 warning, 2 stop */
    bool dip, ov_warning, ov_stop, t_sensor_invalid, meas_invalid;
} pmu_monitor_t;

void pmu_monitor_init(pmu_monitor_t *m, uint32_t now_ms);
void pmu_monitor_update(pmu_monitor_t *m, const pmu_params_t *p, const pmu_meas_t *x, pmu_events_t *e, uint32_t now_ms);

/* Requests to Linux from the monitor (PMU_RQ_GO_TO_DOCK, PMU_RQ_REDUCE_LOAD). */
uint8_t pmu_monitor_requests(const pmu_monitor_t *m);
/* Motion inhibit bits from the monitor (PMU_INH_UNDERVOLTAGE, _OVERVOLTAGE, _TEMPERATURE). */
uint16_t pmu_monitor_inhibit(const pmu_monitor_t *m);
/* True if motion must stop immediately (voltage dip, overvoltage, current stop, missing measurement). */
bool pmu_monitor_stop_now(const pmu_monitor_t *m);
/* True if motion must stop as planned (temperature stage 2 or higher, FW-64). */
bool pmu_monitor_stop_planned(const pmu_monitor_t *m);
