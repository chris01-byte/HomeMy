#include "pmu/param_service.h"

#include <string.h>

static void put32(uint8_t *b, uint32_t v)
{
    for (int i = 0; i < 4; i++) b[i] = (uint8_t)(v >> (8 * i));
}

void pmu_param_service_init(pmu_param_service_t *s, uint32_t now)
{
    memset(s, 0, sizeof *s);
    s->tokens = PMU_WRITE_BURST;
    s->refill_ms = now;
}

/* Every accepted write is logged in flash; a flood of writes must not wear it out or hold up the control task. */
static bool take_token(pmu_param_service_t *s, uint32_t now)
{
    uint32_t n = (uint32_t)(now - s->refill_ms) / PMU_WRITE_REFILL_MS;
    s->refill_ms += n * PMU_WRITE_REFILL_MS;
    s->tokens = n >= PMU_WRITE_BURST - s->tokens ? PMU_WRITE_BURST : s->tokens + n;
    if (s->tokens == 0) return false;
    s->tokens--;
    return true;
}

void pmu_param_service_handle(pmu_param_service_t *s, pmu_params_t *p, const uint8_t request[8], bool motion_locked,
                              uint32_t now, uint8_t reply[8])
{
    if (s->have_last && memcmp(request, s->last_request, 8) == 0) {
        memcpy(reply, s->last_reply, 8);
        return;
    }
    uint8_t op = request[0] >> 4;
    uint16_t id = (uint16_t)(request[2] | (request[3] << 8)), changed = 0;
    uint32_t raw = (uint32_t)request[4] | ((uint32_t)request[5] << 8) | ((uint32_t)request[6] << 16) |
                   ((uint32_t)request[7] << 24);
    int i = pmu_param_index(id);
    pmu_param_status_t st = PMU_PS_OK;
    int64_t value = 0;
    /* protection_change_motion_off: no way around it while motion is not locked, neither by a collective command nor
     * by switching it off first. */
    bool guarded = !motion_locked && p->active[PMU_P_PROTECTION_CHANGE_MOTION_OFF] != 0;
    /* Whether a charging sensor is fitted never changes while motion is not locked, not by these two either. */
    int64_t sensor = op == PMU_POP_REVERT_ALL ? p->stored[PMU_P_CHARGE_SENSOR_PRESENT]
                                              : pmu_param_defs[PMU_P_CHARGE_SENSOR_PRESENT].start;
    bool refuse_all = guarded || (!motion_locked && sensor != p->active[PMU_P_CHARGE_SENSOR_PRESENT]);

    switch (op) {
    case PMU_POP_READ:
    case PMU_POP_READ_STORED:
    case PMU_POP_READ_START:
        if (i < 0) { st = PMU_PS_UNKNOWN_ID; break; }
        value = op == PMU_POP_READ ? p->active[i] : op == PMU_POP_READ_STORED ? p->stored[i] : pmu_param_defs[i].start;
        break;
    case PMU_POP_WRITE:
        if (i < 0) { st = PMU_PS_UNKNOWN_ID; break; }
        if (guarded && i == PMU_P_PROTECTION_CHANGE_MOTION_OFF) st = PMU_PS_MOTION_ACTIVE;
        else if (!take_token(s, now)) st = PMU_PS_BUSY;
        else st = pmu_param_write(p, id, pmu_param_from_wire(&pmu_param_defs[i], raw), motion_locked, PMU_SRC_PARAM_ACCESS);
        value = p->active[i];
        break;
    case PMU_POP_SAVE_ALL:
        if (!motion_locked) st = PMU_PS_MOTION_ACTIVE;
        else if (s->saved && (uint32_t)(now - s->save_ms) < PMU_SAVE_GAP_MS) st = PMU_PS_BUSY;
        else {
            st = pmu_params_save(p);
            s->saved = true;
            s->save_ms = now;
        }
        value = p->revision;
        id = 0;
        break;
    case PMU_POP_REVERT_ALL:
        if (refuse_all) st = PMU_PS_MOTION_ACTIVE;
        else value = pmu_params_revert(p);
        id = 0;
        break;
    case PMU_POP_RESTORE_START:
        st = refuse_all ? PMU_PS_MOTION_ACTIVE : pmu_params_restore_start(p, &changed);
        value = changed;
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
    if (st == PMU_PS_BUSY) { s->have_last = false; return; }   /* the same request may be repeated later */
    memcpy(s->last_request, request, 8);
    memcpy(s->last_reply, reply, 8);
    s->have_last = true;
}
