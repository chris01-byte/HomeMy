#pragma once
/*
 * Motion enable and stop (FW-52, FW-60 to FW-66; contracts/hardware/pmu-can-interface.md, command MOTION_ENABLE).
 *
 * Hardware (A3 netlist): a rising edge on ESP_MOTION_RESET sets the latch U27 (MOTION_ARMED) only while
 * watchdog, permit loop J22 and all fault lines are good; the gate opens only with ESP_MOTION_REQUEST and the
 * latch set (U54). The hardware clears the latch on its own; this module never re-arms in a loop (FW-62).
 *
 * Warning (FW-69): before every enable the strip blinks for motion_warn_ms with the gate still closed; any inhibit that
 * comes up meanwhile cancels the enable. After idle_lock_min without movement (MOTION_IDLE all the time) the same
 * warning precedes a planned stop.
 *
 * Enable: switch test (motion bus clearly below the battery with the gate closed, FW-65), pulse
 * ESP_MOTION_RESET, check MOTION_ARMED_SENSE, set ESP_MOTION_REQUEST, wait for the bus ramp (FW-63), wait for the
 * chopper ready signal (FW-74), compare the battery current with the one before (FW-88). Only then the state is
 * ENABLED; Linux moves nothing before. The chopper control is supplied from the motion bus, so it can only report
 * after the gate has opened. Then wheels and lift get power through their own switch (drive.h): it must not have conducted
 * so far, and the branch must come up. Every failure before ENABLED closes the gate at once (nothing has moved yet).
 * During the ramp the platform samples the motion current every 0.2 ms and closes the gate itself above
 * ramp_limit_mv (FW-67): on a short circuit Q7 and Q8 would not survive until the hardware reacts.
 *
 * Switch test (FW-65): as long as the gate is closed and the motion bus is above PMU_MO_EMPTY_MV, the bus has to reach
 * a new low at least switch_fall_mv deeper within switch_check_time_ms, all the time and also after a start. A shorted
 * or partly shorted MOSFET holds it up. A new enable is accepted only once the bus is empty, or if Linux reports the
 * drives off and the bus has been falling steadily: before that the drives still run from the bus capacitors.
 *
 * Planned stop (FW-64): the gate stays open until Linux has laid down the arms and all drives stand still, at most
 * arms_park_max_ms. A report left over from the last time does not count: ARMS_PARKED must have been clear at the
 * request or since. Any immediate cause still closes the gate at once, and so does a battery current that stays above
 * i_stop_ma for PMU_MO_PARK_I_MS: base and lift stand still by then, so that is a fault and not work.
 *
 * Only the arms (FW-23): DRIVE_STOP_NOW takes the power from wheels and lift alone. MOTION_ENABLE gives it back after the
 * warning, once the branch is empty. If their switch trips, does not come up or drops, the power stays off, and the arms
 * go down as planned. If it does not open, everything goes off at once.
 *
 * Holding (FW-22, contracts/hardware/pmu-arms-hold.md): the computer is gone. Wheels and lift lose their power in any
 * case. If the arms were free, the gate stays open so that they keep their position, and asks for parked arms all the
 * time. A computer that comes back ends nothing: only parked arms do, any cause that stops at once, or a planned stop, at
 * the latest after arms_hold_max_min.
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/drive.h"
#include "pmu/events.h"
#include "pmu/measure.h"
#include "pmu/params.h"

#define PMU_MO_RESET_PULSE_MS 10u
#define PMU_MO_ARM_TIMEOUT_MS 50u
#define PMU_MO_BASE_MS 50u            /* battery current averaged before the gate opens */
#define PMU_MO_PROBE_MS 100u          /* after "chopper ready": wait, then average again over PMU_MO_BASE_MS */
#define PMU_MO_RAMP_MIN_MS 20u        /* a bus that is up earlier has no switch-on ramp (normal: about 47 ms) */
#define PMU_MO_BUS_UP_MV 3000         /* ramp complete: motion bus at most this far below the system bus */
#define PMU_MO_MAIN_DROP_MV 2000      /* ramp failed with this drop across the main switch: that is the cause */
#define PMU_MO_EMPTY_MV 12000         /* motion bus discharged: the drives no longer work, the switch is open */
#define PMU_MO_FALL_S 3u              /* with the drives off: enough if the bus has fallen in each of the last seconds */
#define PMU_MO_FALL_MV 200            /* ... by this much */
#define PMU_MO_DROP_MS 20u            /* motion bus below the system bus while the gate is open */
#define PMU_MO_PARK_I_MS 1000u        /* planned stop: at most this long above i_stop_ma without a break */
#define PMU_MO_CABLE_A2S 13200        /* what the thinnest outgoing cable bears: 1.0 mm2 copper from 70 to 160 degC */
#define PMU_MO_HOLD_STILL_MS 3000u    /* holding: from now on nothing moves any more, so the idle current check counts */
#define PMU_MO_FLT_UNDER_MV 30500     /* U601 off below this motion bus voltage: undervoltage, not a short */
#define PMU_MO_BLIND_MS 600000u       /* enabled this long without one MOTION_IDLE: the checks that need it are blind */

typedef struct {
    bool stop_now;        /* immediate stop required (computed by the caller from all causes) */
    bool stop_planned;    /* planned stop required (FW-64) */
    bool linux_down;      /* no computer that is ready: wheels and lift lose their power, whatever the arms do */
    bool hold;            /* the computer is gone, but the arms are free: hold instead of a stop */
    int32_t hold_value;   /* value of ARMS_HELD */
    bool inhibited;       /* an inhibit bit is set */
    bool armed_sense;     /* MOTION_ARMED_SENSE */
    bool chopper_ready;   /* CHOP_READY_GPIO_N low: the chopper control runs (FW-74) */
    bool motion_idle;     /* heartbeat flag MOTION_IDLE: all drives stand still */
    bool arms_parked;     /* heartbeat flag ARMS_PARKED */
    bool drives_off;      /* heartbeat flag DRIVES_OFF */
    bool base_moving;     /* the last heartbeat that knew it did not report MOTION_IDLE */
    bool drive_flt;       /* DRIVE_FLT_N low */
    int32_t latch_value;  /* value of LATCH_CLEARED if the latch falls and no other event names the cause */
    int32_t batt_mv, sys_mv, motion_mv, drive_mv, motion_ma, batt_ma;
    int32_t motion_ma_before;   /* highest motion current of the last cycles: value of HW_DRIVE_OVERCURRENT */
    int32_t ramp_trip_ma;   /* the platform has closed the gate during the ramp at this current, else PMU_MEAS_INVALID */
} pmu_mo_input_t;

typedef enum { PMU_MO_PH_LOCKED, PMU_MO_PH_WARN, PMU_MO_PH_CHECK, PMU_MO_PH_PULSE, PMU_MO_PH_WAIT_ARMED, PMU_MO_PH_RAMP,
               PMU_MO_PH_WAIT_CHOPPER, PMU_MO_PH_PROBE, PMU_MO_PH_DRIVE, PMU_MO_PH_ENABLED,
               PMU_MO_PH_ARMS_ONLY, PMU_MO_PH_ARMS_WARN, PMU_MO_PH_ARMS_DRIVE,   /* wheels and lift off; about to get power again */
               PMU_MO_PH_PARKING, PMU_MO_PH_HOLDING } pmu_mo_phase_t;

typedef struct {
    pmu_mo_phase_t phase;
    uint32_t phase_ms;
    bool switch_defect;       /* found since the start (FW-66); older defects are in the event table */
    /* bus with the gate closed */
    bool fall_valid, bus_ready;
    int32_t low_mv, sec_mv;   /* deepest value; value one second ago */
    uint32_t low_ms, sec_ms;
    uint8_t fall_seconds;
    pmu_delay_t f_drop, f_park_i, idle_hard;
    uint32_t enabled_ms;      /* time the bus ramp completed */
    uint32_t moved_ms;        /* last time MOTION_IDLE was not reported while enabled */
    bool idle_seen;           /* MOTION_IDLE was reported since the enable */
    bool idle_warning;        /* the planned stop after standstill is about to begin */
    bool park_news;           /* ARMS_PARKED was clear at the request for a planned stop or since: a later report is new */
    bool held;                /* holding, or the planned stop that followed: until the gate has closed */
    bool hold_over;           /* that planned stop has begun because the time was over */
    pmu_delay_t idle;
    int64_t sum_ma;           /* battery current while averaging */
    uint32_t sum_n;
    int32_t base_ma;          /* battery current before the gate opened */
    /* outputs */
    bool out_request;         /* ESP_MOTION_REQUEST */
    bool out_reset;           /* ESP_MOTION_RESET */
    pmu_drive_t dr;           /* the switch for wheels and lift; dr.request is ESP_DRIVE_REQUEST */
} pmu_motion_t;

void pmu_mo_init(pmu_motion_t *m, uint32_t now_ms);

/* Command handling. Returns PMU_CR_*; *reason is set for PMU_CR_REJECTED. inhibit: motion inhibit bits. */
uint8_t pmu_mo_enable(pmu_motion_t *m, uint16_t inhibit, uint8_t *reason, uint32_t now_ms);
void pmu_mo_stop_planned(pmu_motion_t *m, uint32_t now_ms);
void pmu_mo_stop_now(pmu_motion_t *m, uint32_t now_ms);
void pmu_mo_drive_stop(pmu_motion_t *m, bool base_moving, uint32_t now_ms);   /* only wheels and lift; the arms go on */

void pmu_mo_update(pmu_motion_t *m, const pmu_mo_input_t *in, const pmu_params_t *p, pmu_events_t *e, uint32_t now_ms);

uint8_t pmu_mo_state(const pmu_motion_t *m);        /* PMU_MS_* for PMU_STATUS */
bool pmu_mo_locked(const pmu_motion_t *m);
bool pmu_mo_park_request(const pmu_motion_t *m);    /* request bit PMU_RQ_PARK_ARMS */
bool pmu_mo_warning(const pmu_motion_t *m);         /* something is about to move: blink */
bool pmu_mo_wait(const pmu_motion_t *m);            /* what is to be enabled still runs from its capacitors: not yet */
bool pmu_mo_ramp(const pmu_motion_t *m);            /* the platform watches the current every 0.2 ms */
bool pmu_mo_open(const pmu_motion_t *m);            /* gate open: ENABLED, only the arms, parking or holding */
uint16_t pmu_mo_hold_left_s(const pmu_motion_t *m, const pmu_params_t *p, uint32_t now_ms);  /* until the power goes, PMU_INVALID_U16 if not held */
uint32_t pmu_mo_open_since(const pmu_motion_t *m);  /* valid while pmu_mo_open() */
