#pragma once
/*
 * Motion enable and stop (FW-52, FW-60 to FW-66; contracts/hardware/pmu-can-interface.md, command MOTION_ENABLE).
 *
 * Hardware (A3 netlist): a rising edge on ESP_MOTION_RESET sets the latch U27 (MOTION_ARMED) only while
 * watchdog, permit loop J22 and all fault lines are good; the gate opens only with ESP_MOTION_REQUEST and the
 * latch set (U54). The hardware clears the latch on its own; this module never re-arms in a loop (FW-62).
 *
 * Enable: switch test (motion bus clearly below the battery with the gate closed, FW-65), pulse
 * ESP_MOTION_RESET, check MOTION_ARMED_SENSE, set ESP_MOTION_REQUEST, wait for the bus ramp (FW-63), wait for the
 * chopper ready signal (FW-74). Only then the state is ENABLED; Linux moves nothing before. The chopper control is
 * supplied from the motion bus, so it can only report after the gate has opened. Without the report within
 * chop_ready_wait_ms the gate closes at once (nothing has moved yet).
 * Every stop is followed by the same switch test.
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/events.h"
#include "pmu/measure.h"
#include "pmu/params.h"

#define PMU_MO_RESET_PULSE_MS 10u
#define PMU_MO_ARM_TIMEOUT_MS 50u

typedef struct {
    bool stop_now;        /* immediate stop required (computed by the caller from all causes) */
    bool stop_planned;    /* planned stop required (FW-64) */
    bool armed_sense;     /* MOTION_ARMED_SENSE */
    bool chopper_ready;   /* CHOP_READY_GPIO_N low: the chopper control runs (FW-74) */
    bool motion_idle;     /* heartbeat flag MOTION_IDLE */
    bool arms_parked;     /* heartbeat flag ARMS_PARKED */
    int32_t batt_mv, motion_mv, motion_ma;
} pmu_mo_input_t;

typedef enum { PMU_MO_PH_LOCKED, PMU_MO_PH_CHECK, PMU_MO_PH_PULSE, PMU_MO_PH_WAIT_ARMED, PMU_MO_PH_RAMP,
               PMU_MO_PH_WAIT_CHOPPER, PMU_MO_PH_ENABLED, PMU_MO_PH_PARKING } pmu_mo_phase_t;

typedef struct {
    pmu_mo_phase_t phase;
    uint32_t phase_ms;
    bool post_check;          /* switch test after a stop is running */
    uint32_t post_check_ms;
    bool switch_defect;       /* FW-66: latched until the next start */
    uint32_t enabled_ms;      /* time the bus ramp completed */
    pmu_delay_t idle;
    /* outputs */
    bool out_request;         /* ESP_MOTION_REQUEST */
    bool out_reset;           /* ESP_MOTION_RESET */
} pmu_motion_t;

void pmu_mo_init(pmu_motion_t *m, uint32_t now_ms);

/* Command handling. Returns PMU_CR_*; *reason is set for PMU_CR_REJECTED. inhibit: motion inhibit bits. */
uint8_t pmu_mo_enable(pmu_motion_t *m, uint16_t inhibit, uint8_t *reason, uint32_t now_ms);
void pmu_mo_stop_planned(pmu_motion_t *m, uint32_t now_ms);
void pmu_mo_stop_now(pmu_motion_t *m, uint32_t now_ms);

void pmu_mo_update(pmu_motion_t *m, const pmu_mo_input_t *in, const pmu_params_t *p, pmu_events_t *e, uint32_t now_ms);

uint8_t pmu_mo_state(const pmu_motion_t *m);        /* PMU_MS_* for PMU_STATUS */
bool pmu_mo_locked(const pmu_motion_t *m);
bool pmu_mo_park_request(const pmu_motion_t *m);    /* request bit PMU_RQ_PARK_ARMS */
bool pmu_mo_open(const pmu_motion_t *m);            /* gate open: ENABLED or parking */
uint32_t pmu_mo_open_since(const pmu_motion_t *m);  /* valid while pmu_mo_open() */
