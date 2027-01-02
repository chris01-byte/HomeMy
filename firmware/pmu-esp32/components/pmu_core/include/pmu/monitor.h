#pragma once
/*
 * Threshold monitoring in stages (FW-40 to FW-44, FW-50, temperature stages of 2026-12-18). Every check uses
 * a delay filter with the delay of its parameter in both directions; temperature stages clear only below
 * threshold minus t_hysteresis_dc. Events are raised and cleared through pmu_events_t.
 * A missing value neither trips nor clears a check: its state and its running delay stay as they are until the
 * value is back or MEAS_INVALID has been raised.
 * Whether an event stops motion, at once or as planned, is a property of the event table (pmu_ev_stop).
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/events.h"
#include "pmu/measure.h"
#include "pmu/params.h"

#define PMU_MEAS_LOSS_MS 1000u      /* a measurement missing or implausible this long raises MEAS_INVALID */
#define PMU_DIP_MEMORY_MS 600000u   /* after a voltage dip stop Linux is asked for less load this long */
#define PMU_I_MEAN_MS 5000          /* time constant of the mean battery current */
#define PMU_I_MEAN_HYST_MA 2000     /* the warning from the mean ends this far below i_warn_ma */
#define PMU_SYS_BELOW_BATT_MV 3000  /* system bus further below the battery: one of the two readings is wrong */
#define PMU_MAIN_OPEN_MV 15000      /* system bus below this and ... */
#define PMU_MAIN_OPEN_MA 20         /* ... battery current below this: the main switch is open */
#define PMU_BUS_ABOVE_BATT_MV 1000  /* system bus further above the battery with motion locked, for PMU_BUS_ABOVE_MS: */
#define PMU_BUS_ABOVE_MS 5000u      /* the charging station feeds back through a shorted diode at J9 or J10 (FW-97) */
#define PMU_BUS_ABOVE_MIN_MV 20000  /* below this there is no battery but a bench supply */
#define PMU_INA_DISTURBED_PERMILLE 10
#define PMU_INA_UNUSABLE_PERMILLE 100
#define PMU_T_BELOW_INA_DC 350      /* board sensor further below the INA228 chip temperature: implausible */
/* Values of MEAS_INVALID (pmu-events.yaml). */
enum { PMU_MI_BATTERY = 1, PMU_MI_SYS = 2, PMU_MI_MOTION = 3, PMU_MI_SYS_BATTERY = 4, PMU_MI_INA_MEMORY = 5,
       PMU_MI_INA_ERRORS = 6 };

typedef struct {
    pmu_delay_t f_uv[3], f_dip, f_ov_warn, f_ov_stop, f_i_warn, f_i_stop, f_t[3], f_t_sensor, f_chop_temp, f_chop_stop,
                f_chop_sensor, f_main_hot;
    pmu_delay_t loss_batt, loss_sys, loss_motion, f_sys_batt, f_fed_back;
    int64_t i_mean_q16;          /* mean battery current, mA * 65536 */
    int32_t i_last_ma;           /* stands in for a missing reading */
    uint32_t last_ms;
    bool i_mean_warn, i_mean_stop;
    uint8_t uv_stage;   /* 0..3 */
    uint8_t t_stage;    /* 0..3 */
    uint8_t i_stage;    /* 0 none, 1 warning, 2 stop */
    bool after_dip;     /* a dip stop within the last PMU_DIP_MEMORY_MS */
    bool switched_off;  /* input: the self-hold is released */
    bool motion_locked; /* input: no drive can lift the system bus */
    uint32_t dip_ms;
    bool dip, ov_warning, ov_stop, t_sensor_invalid, meas_invalid;
    bool chop_sensor_invalid;   /* J15: no new enable; a running motion goes on, or the arms would drop */
} pmu_monitor_t;

void pmu_monitor_init(pmu_monitor_t *m, uint32_t now_ms);
/* The main switch is open: no voltage behind it and no battery current. False while a value is missing. */
bool pmu_main_open(const pmu_meas_t *x);
/* Something else than the battery holds the system bus up, so the main switch blocks. False while a value is missing. */
bool pmu_bus_fed_back(const pmu_meas_t *x);
void pmu_monitor_update(pmu_monitor_t *m, const pmu_params_t *p, const pmu_meas_t *x, pmu_events_t *e, uint32_t now_ms);

/* Requests to Linux from the monitor (PMU_RQ_GO_TO_DOCK, PMU_RQ_REDUCE_LOAD). */
uint8_t pmu_monitor_requests(const pmu_monitor_t *m);
/* Motion inhibit bits from the monitor (PMU_INH_UNDERVOLTAGE, _OVERVOLTAGE, _TEMPERATURE). */
uint16_t pmu_monitor_inhibit(const pmu_monitor_t *m);
