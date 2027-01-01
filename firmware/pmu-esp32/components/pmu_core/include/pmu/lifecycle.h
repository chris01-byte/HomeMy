#pragma once
/*
 * Power lifecycle of the PMU: self-hold, Linux start window, heartbeat loss, controlled shutdown, idle power-off
 * and the displayed LED state (FW-10 to FW-15, FW-21, contracts/hardware/pmu-behavior.md).
 * Hardware access stays outside: the caller drives ESP_MAIN_HOLD from out.main_hold.
 *
 * Cold start (FW-16): the self-hold is taken over first, then the battery is measured. Less than PMU_START_MARGIN_MV
 * above undervoltage stage 3 the hold is released again and the hardware switches off at the end of its start window,
 * before the computer writes anything. Otherwise stage 3 would cut its supply in the middle of booting.
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/events.h"
#include "pmu/measure.h"
#include "pmu/params.h"

#define PMU_OFF_CHECK_EARLY_MS 100u   /* after releasing the self-hold: a first look at the battery current */
#define PMU_OFF_CHECK_MS 2000u        /* ... and the decision whether the main switch has opened */
#define PMU_START_WINDOW_MS 6100u     /* the hardware keeps the main switch closed up to 5.6 s after switching on */
#define PMU_OFF_FALL_MV 1000          /* an open main switch lets the system bus fall by at least this per second */
#define PMU_BUS_ON_MV 25000
#define PMU_OFF_RISE_MV 3000          /* switched off, still supplied: a bus that rises by this much means "on again" */
#define PMU_BUTTON_WARN_MS 3000u      /* button held this long: the strip warns (FW-15) */
#define PMU_BUTTON_FORCE_MS 5000u     /* ... and this long: off as soon as motion is locked, without waiting for Linux */
#define PMU_START_SAMPLES 20u         /* cold start: battery voltage averaged over so many cycles */
#define PMU_START_GIVE_UP_MS 2000u    /* no battery reading until then: start anyway, MEAS_INVALID takes over */
#define PMU_START_BATT_MV 20000       /* below this there is no battery but a bench supply: no decision */
#define PMU_START_MARGIN_MV 500       /* switch on only this far above undervoltage stage 3 */

typedef struct {
    bool arms_held;           /* the computer is gone, but the arms hold (FW-22): that is no lost heartbeat yet */
    bool hb_valid;           /* heartbeat valid now (pmu_hb_valid) */
    uint8_t linux_state;     /* from the last heartbeat */
    bool button_short;       /* short press since the previous update (BUTTON_INT_N falling edge) */
    uint32_t button_held_ms; /* the button has been held for so long, 0 = released */
    bool cmd_shutdown;       /* SHUTDOWN_REQUEST received since the previous update */
    bool cmd_poweroff_ready; /* POWEROFF_READY received since the previous update */
    bool motion_locked;
    bool update_running;
    bool at_station;         /* charging or supplied by the charging station: no idle power-off */
    uint16_t shutdown_cause; /* nonzero: start the controlled shutdown with this event code as cause */
    uint16_t force_off;      /* nonzero: release the self-hold now, event code of the reason (FW-66) */
    const pmu_meas_t *meas;
} pmu_lc_input_t;

typedef struct {
    uint8_t pmu_state;       /* PMU_ST_* */
    uint8_t led_state;       /* PMU_LC_* */
    bool main_hold;          /* level of ESP_MAIN_HOLD */
    bool stop_planned;       /* motion must stop as planned (shutdown) */
    bool shutdown_pending;   /* request bit PMU_RQ_SHUTDOWN_PENDING */
    bool released;           /* self-hold released; the PMU switches off */
    bool restart_off;        /* the main switch has opened but the ESP32 is still supplied: restart into "off" */
    bool restart_on;         /* "off" and the main switch was closed with the button: restart normally */
} pmu_lc_output_t;

typedef struct {
    uint32_t start_ms;
    bool start_check;        /* cold start, battery voltage not judged yet (set by the caller after pmu_lc_init) */
    uint8_t start_n;
    int32_t start_sum_mv;
    int32_t start_rest_mv;   /* cold start: the battery voltage without load drop, PMU_MEAS_INVALID until it is judged */
    bool linux_seen;
    bool shutting_down;
    uint16_t shutdown_cause;  /* event code that started the shutdown */
    uint32_t shutdown_start_ms;
    bool poweroff_ready;
    bool nobody_to_wait_for;  /* poweroff_ready was set because Linux is absent, not by POWEROFF_READY */
    bool deadline_restarted;
    bool forced;              /* the button was held for PMU_BUTTON_FORCE_MS */
    uint32_t poweroff_ready_ms;
    bool hb_prev;
    bool lost_tracking;      /* heartbeat lost after Linux was seen */
    uint32_t lost_since_ms;
    bool idle_tracking;
    uint32_t idle_since_ms;
    /* main switch */
    bool bus_was_on;         /* the system bus has been above PMU_BUS_ON_MV */
    uint8_t main_open_cycles;
    bool bus_high;           /* system bus above PMU_MAIN_OPEN_MV */
    uint32_t bus_rise_ms;    /* last time it rose above it */
    uint32_t released_ms, fall_ms;
    int32_t fall_mv;         /* system bus one second ago */
    int32_t fell_mv;         /* fall within the last complete second */
    bool early_done, off_decided;
    bool off;                /* started with the main switch open on purpose */
    int32_t off_low_mv;      /* ... lowest system bus since then */
    pmu_lc_output_t out;
} pmu_lifecycle_t;

void pmu_lc_init(pmu_lifecycle_t *lc, uint32_t now_ms);
/* Start after restart_off: the self-hold stays released until the main switch is closed with the button. */
void pmu_lc_init_off(pmu_lifecycle_t *lc, uint32_t now_ms);
void pmu_lc_update(pmu_lifecycle_t *lc, const pmu_lc_input_t *in, const pmu_params_t *p, pmu_events_t *e,
                   uint32_t now_ms);
