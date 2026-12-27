#pragma once
/*
 * The own switch for wheels and lift behind the motion gate (FW-23, contracts/hardware/pmu-arms-hold.md; board A5).
 *
 * Hardware: ESP_DRIVE_REQUEST closes Q601 through U602 only while the latch U27 is set and the permit loop J22 is closed.
 * U601 ramps the branch up in about 30 ms, at most 0.6 s after the motion bus is up (its bootstrap capacitor), and
 * switches off by itself on a short circuit or an overcurrent; its fault line DRIVE_FLT_N then stays low until the request
 * is taken back. The voltage of the branch is measured behind the switch.
 *
 * This module only looks after the switch: it is on, it has failed, it does not open. What follows from that is up to
 * motion.c. An open switch is proved all the time while the motion bus is up, because a switch that conducts would let
 * the wheels run on without a computer:
 *   - the branch must not rise while the motion gate opens and nobody has asked for it,
 *   - after switching off it must lie clearly below the motion bus at once if the base was moving (wheels at work empty
 *     it quickly), and it must go on falling until wheels and lift have no power left.
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/measure.h"

#define PMU_DR_UP_MV 3000          /* on: at most this far below the motion bus; just switched off: at least */
#define PMU_DR_RAMP_MS 1000u       /* the branch has to be up this long after the request */
#define PMU_DR_OFF_MV 15000        /* below: wheels and lift no longer work */
#define PMU_DR_RISE_MV 3000        /* open switch: the branch may rise by this much at most, and lie so far above the motion
                                    * bus (more is impossible because of the diode in Q601: then the reading is wrong) */
#define PMU_DR_OPEN_MS 300u        /* the base was moving: so soon the branch has to lie PMU_DR_UP_MV below the motion bus */
#define PMU_DR_FALL_MV 400         /* open switch: a new low at least this much deeper ... */
#define PMU_DR_FALL_MS 2000u       /* ... within this time, until below PMU_DR_OFF_MV */
#define PMU_DR_DROP_MS 20u         /* on, but far below the motion bus for so long: half open or off */
#define PMU_DR_FLT_MS 20u          /* fault line low for so long: shorter, it only warns of a peak that may pass */

typedef enum {
    PMU_DR_OK,
    PMU_DR_UP,          /* reported once: the branch has followed the request */
    PMU_DR_TRIPPED,     /* U601 has switched off */
    PMU_DR_DEAD,        /* requested, but no voltage */
    PMU_DR_DROP,        /* was up and has fallen far below the motion bus */
    PMU_DR_STUCK        /* not requested, but it conducts */
} pmu_dr_result_t;

typedef struct {
    int32_t drive_mv, motion_mv;
    bool flt;                 /* DRIVE_FLT_N low */
    int32_t drop_mv;          /* limit: bus_drop_stop_mv */
} pmu_dr_input_t;

typedef struct {
    bool request;             /* ESP_DRIVE_REQUEST */
    bool up;                  /* the branch has followed the request */
    bool gone;                /* switched off, and wheels and lift have lost their power */
    bool moving, opened;      /* the base was moving when it was switched off; seen clearly below the motion bus since */
    uint32_t since_ms;        /* last change of the request */
    int32_t low_mv;
    uint32_t low_ms;
    pmu_delay_t f_drop, f_flt;
} pmu_drive_t;

void pmu_dr_init(pmu_drive_t *d, uint32_t now_ms);
void pmu_dr_on(pmu_drive_t *d, uint32_t now_ms);
void pmu_dr_off(pmu_drive_t *d, bool moving, uint32_t now_ms);
/* The motion gate is about to open with the switch open: from now on the branch must not rise. */
void pmu_dr_watch(pmu_drive_t *d, uint32_t now_ms);
/* One cycle while the motion gate is open or opening. */
pmu_dr_result_t pmu_dr_update(pmu_drive_t *d, const pmu_dr_input_t *in, uint32_t now_ms);
