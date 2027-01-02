#pragma once
/*
 * Charging and state of charge (FW-45, FW-90 to FW-96; contracts/hardware/pmu-battery.md).
 *
 * - Charging: Hall current above charge_threshold_ma for charge_detect_ms; ends after charge_release_ms below it.
 * - Hall signal outside hall_valid_min_mv..hall_valid_max_mv for PMU_HALL_FILTER_MS: HALL_SIGNAL_INVALID.
 * - Station supply: at the charging station the computer runs from the supply there, also while the battery is not being
 *   charged. Seen by a running computer that takes less than PMU_STATION_MA from the battery; only with motion locked,
 *   because enabled drives take more.
 * - State of charge by counting: charge current (Hall) in, battery current (INA228) out. The count is relative
 *   to the last "full" point. "Full" is set once when, while not charging, the voltage without load drop stays at
 *   or above soc_full_mv for PMU_SOC_FULL_FILTER_MS; the state of charge is then soc_full_permille.
 * - Undervoltage stage 3 is "empty" (0 %). Reaching it after a full point measures the capacity.
 * - After switching on the count is raised if the voltage shows clearly more: nothing is counted while the PMU is off.
 * - The count, the measured capacity and the number of full points survive a power-off in a ring of 32-byte
 *   records (flash area "battery").
 * Without battery_capacity_mah (0 = not learned) there is no state of charge; only the voltage stages apply.
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/events.h"
#include "pmu/measure.h"
#include "pmu/params.h"

#define PMU_BAT_ENTRY_SIZE 32u
#define PMU_HALL_FILTER_MS 200u        /* short spikes on the sensor cable are not a fault */
#define PMU_SOC_FULL_FILTER_MS 10000u  /* voltage must stay high this long before "full" is set */
#define PMU_SOC_DOCK_HYST 10           /* 1 %: GO_TO_DOCK from the state of charge clears this much above */
#define PMU_BAT_SAVE_STEP_MAH 100      /* write a record after this much change of the count */
#define PMU_BAT_MIN_MEASURED_MAH 1000  /* smaller "capacities" from a cycle are not reported */
#define PMU_BAT_LOSS_MS 1000u          /* battery current missing this long: state of charge unknown */
#define PMU_STATION_MA 100             /* a running computer takes 0.6 A or more from the battery; the PMU alone 20 mA */
#define PMU_STATION_END_MA 300         /* less than this is what the station cannot deliver: still docked */
#define PMU_STATION_DETECT_MS 3000u    /* ends after charge_release_ms, like charging */
#define PMU_SOC_REST_MARGIN 100        /* 10 %: so much below the voltage curve the count is raised to after switching on */

typedef struct {
    int32_t hall_mv;    /* raw Hall sensor voltage */
    int32_t charge_ma;  /* Hall current, PMU_MEAS_INVALID outside the valid range */
    int32_t batt_ma;    /* INA228, positive = out of the battery */
    int32_t rest_mv;    /* battery voltage without load drop (FW-43) */
    uint8_t uv_stage;   /* monitor stage 0..3 (voltage) */
    bool linux_alive;   /* heartbeat valid: the computer runs */
} pmu_bat_input_t;

typedef struct {
    pmu_log_storage_t store;
    uint32_t next_seq, write_errors;
    pmu_delay_t f_charge, f_hall_low, f_hall_high, f_full, f_batt_loss, f_station;
    bool no_signal;                      /* charging could not be seen: no enable (FW-93) */
    bool charging, full_prev, stage3_prev, ref, dock;
    bool station;                        /* the charging station supplies the computer (FW-95) */
    bool raised;                         /* count raised since the last full point: no capacity from this cycle */
    int64_t rel_mams;            /* charge relative to the last full point, mA*ms (negative = discharged) */
    int64_t session_mams;        /* charged in the current charging session */
    int32_t saved_rel_mah;
    bool saved_ref, saved_once;
    uint32_t capacity_measured_mah, full_count;
    int32_t hall_avg_mv;         /* Hall voltage averaged over about 1 s, PMU_MEAS_INVALID if unknown */
    int32_t hall_avg_q8;         /* the same in 1/256 mV */
    uint16_t soc_permille;       /* PMU_INVALID_U16 if unknown */
} pmu_battery_t;

/* Restores the newest valid record from the store (none: no full point known). */
void pmu_bat_init(pmu_battery_t *b, pmu_log_storage_t store, uint32_t now_ms);
void pmu_bat_update(pmu_battery_t *b, const pmu_params_t *p, const pmu_bat_input_t *in, pmu_events_t *e,
                    uint32_t now_ms, uint32_t dt_ms);
/* Once after switching on, with the voltage without load drop and without the rise from a charge current: raises the count
 * to PMU_SOC_REST_MARGIN below the voltage curve if it is lower (FW-96). Never lowers it. */
void pmu_bat_switched_on(pmu_battery_t *b, const pmu_params_t *p, int32_t rest_mv, pmu_events_t *e, uint32_t now_ms);
/* Writes a record if the count changed since the last one (before the self-hold is released). */
void pmu_bat_save(pmu_battery_t *b, bool force);

static inline bool pmu_bat_charging(const pmu_battery_t *b) { return b->charging; }
static inline bool pmu_bat_station(const pmu_battery_t *b) { return b->station; }
static inline uint16_t pmu_bat_soc(const pmu_battery_t *b) { return b->soc_permille; }
static inline bool pmu_bat_dock(const pmu_battery_t *b) { return b->dock; }
static inline int32_t pmu_bat_rel_mah(const pmu_battery_t *b) { return (int32_t)(b->rel_mams / 3600000); }
