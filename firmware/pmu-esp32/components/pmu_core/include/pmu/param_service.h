#pragma once
/* PARAM_REQUEST (0x320) -> PARAM_REPLY (0x321), contracts/hardware/pmu-can-interface.md "Parameter Access". */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/params.h"

enum { PMU_POP_READ = 1, PMU_POP_WRITE = 2, PMU_POP_READ_STORED = 3, PMU_POP_READ_START = 4,
       PMU_POP_SAVE_ALL = 7, PMU_POP_REVERT_ALL = 8, PMU_POP_RESTORE_START = 9 };

typedef struct {
    bool have_last;
    uint8_t last_request[8];
    uint8_t last_reply[8];
} pmu_param_service_t;

void pmu_param_service_init(pmu_param_service_t *s);

/* Handles one request frame and fills the reply frame. A request identical to the previous one is answered
 * with the previous reply and not executed again. motion_locked: motion state is LOCKED. */
void pmu_param_service_handle(pmu_param_service_t *s, pmu_params_t *p, const uint8_t request[8], bool motion_locked,
                              uint8_t reply[8]);
