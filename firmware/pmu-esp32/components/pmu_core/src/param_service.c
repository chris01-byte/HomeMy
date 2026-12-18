#include "pmu/param_service.h"

#include <string.h>

static void put32(uint8_t *b, uint32_t v)
{
    for (int i = 0; i < 4; i++) b[i] = (uint8_t)(v >> (8 * i));
}

void pmu_param_service_init(pmu_param_service_t *s) { memset(s, 0, sizeof *s); }

void pmu_param_service_handle(pmu_param_service_t *s, pmu_params_t *p, const uint8_t request[8], bool motion_locked,
                              uint8_t reply[8])
{
    if (s->have_last && memcmp(request, s->last_request, 8) == 0) {
        memcpy(reply, s->last_reply, 8);
        return;
    }
    uint8_t op = request[0] >> 4;
    uint16_t id = (uint16_t)(request[2] | (request[3] << 8));
    uint32_t raw = (uint32_t)request[4] | ((uint32_t)request[5] << 8) | ((uint32_t)request[6] << 16) |
                   ((uint32_t)request[7] << 24);
    int i = pmu_param_index(id);
    pmu_param_status_t st = PMU_PS_OK;
    int64_t value = 0;

    switch (op) {
    case PMU_POP_READ:
    case PMU_POP_READ_STORED:
    case PMU_POP_READ_START:
        if (i < 0) { st = PMU_PS_UNKNOWN_ID; break; }
        value = op == PMU_POP_READ ? p->active[i] : op == PMU_POP_READ_STORED ? p->stored[i] : pmu_param_defs[i].start;
        break;
    case PMU_POP_WRITE:
        if (i < 0) { st = PMU_PS_UNKNOWN_ID; break; }
        st = pmu_param_write(p, id, pmu_param_from_wire(&pmu_param_defs[i], raw), motion_locked, PMU_SRC_PARAM_ACCESS);
        value = p->active[i];
        break;
    case PMU_POP_SAVE_ALL:
        st = pmu_params_save(p);
        value = p->revision;
        id = 0;
        break;
    case PMU_POP_REVERT_ALL:
        value = pmu_params_revert(p);
        id = 0;
        break;
    case PMU_POP_RESTORE_START:
        value = pmu_params_restore_start(p);
        id = 0;
        break;
    default:
        st = PMU_PS_BAD_OPERATION;
        break;
    }
    reply[0] = request[0];
    reply[1] = (uint8_t)st;
    reply[2] = (uint8_t)id;
    reply[3] = (uint8_t)(id >> 8);
    put32(reply + 4, (uint32_t)value);
    memcpy(s->last_request, request, 8);
    memcpy(s->last_reply, reply, 8);
    s->have_last = true;
}
