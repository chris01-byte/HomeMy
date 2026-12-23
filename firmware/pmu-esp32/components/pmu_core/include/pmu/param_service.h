#pragma once
/* PARAM_REQUEST (0x320) -> PARAM_REPLY (0x321), contracts/hardware/pmu-can-interface.md "Parameter Access". */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/params.h"

enum { PMU_POP_READ = 1, PMU_POP_WRITE = 2, PMU_POP_READ_STORED = 3, PMU_POP_READ_START = 4,
       PMU_POP_SAVE_ALL = 7, PMU_POP_REVERT_ALL = 8, PMU_POP_RESTORE_START = 9 };

#define PMU_WRITE_BURST 100u          /* parameter writes: so many at once ... */
#define PMU_WRITE_REFILL_MS 100u      /* ... and one more after each of these intervals, otherwise BUSY */
#define PMU_SAVE_GAP_MS 1000u         /* SAVE_ALL erases a flash sector and holds up the control task */

typedef struct {
    uint32_t tokens, refill_ms, save_ms;
    bool saved;
    bool have_last;
    uint8_t last_request[8];
    uint8_t last_reply[8];
} pmu_param_service_t;

void pmu_param_service_init(pmu_param_service_t *s, uint32_t now_ms);

/* Handles one request frame and fills the reply frame. A request identical to the previous one is answered
 * with the previous reply and not executed again, except after BUSY. motion_locked: motion state is LOCKED. */
void pmu_param_service_handle(pmu_param_service_t *s, pmu_params_t *p, const uint8_t request[8], bool motion_locked,
                              uint32_t now_ms, uint8_t reply[8]);
