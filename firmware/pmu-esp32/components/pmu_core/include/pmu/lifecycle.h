#pragma once
/*
 * Power lifecycle of the PMU: self-hold, Linux start window, heartbeat loss, controlled shutdown, idle power-off
 * and the displayed LED state (FW-10 to FW-15, FW-21, contracts/hardware/pmu-can-interface.md "Sequences").
 * Hardware access stays outside: the caller drives ESP_MAIN_HOLD from out.main_hold.
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/events.h"
#include "pmu/params.h"

typedef struct {
    bool hb_valid;           /* heartbeat valid now (pmu_hb_valid) */
    uint8_t linux_state;     /* from the last heartbeat */
    bool button_short;       /* short press since the previous update (BUTTON_INT_N falling edge) */
    bool cmd_shutdown;       /* SHUTDOWN_REQUEST received since the previous update */
    bool cmd_poweroff_ready; /* POWEROFF_READY received since the previous update */
    bool motion_locked;
    bool update_running;
    uint16_t shutdown_cause; /* nonzero: start the controlled shutdown with this event code as cause */
    bool force_off;          /* release the self-hold now (FW-66: drives not confirmed off) */
} pmu_lc_input_t;

typedef struct {
    uint8_t pmu_state;       /* PMU_ST_* */
    uint8_t led_state;       /* PMU_LC_* */
    bool main_hold;          /* level of ESP_MAIN_HOLD */
    bool stop_planned;       /* motion must stop as planned (shutdown) */
    bool shutdown_pending;   /* request bit PMU_RQ_SHUTDOWN_PENDING */
    bool released;           /* self-hold released; the PMU switches off */
} pmu_lc_output_t;

typedef struct {
    uint32_t start_ms;
    bool linux_seen;
    bool shutting_down;
    uint16_t shutdown_cause;  /* event code that started the shutdown */
    uint32_t shutdown_start_ms;
    bool poweroff_ready;
    uint32_t poweroff_ready_ms;
    bool lost_tracking;      /* heartbeat lost after Linux was seen */
    uint32_t lost_since_ms;
    bool idle_tracking;
    uint32_t idle_since_ms;
    pmu_lc_output_t out;
} pmu_lifecycle_t;

void pmu_lc_init(pmu_lifecycle_t *lc, uint32_t now_ms);
void pmu_lc_update(pmu_lifecycle_t *lc, const pmu_lc_input_t *in, const pmu_params_t *p, pmu_events_t *e,
                   uint32_t now_ms);
