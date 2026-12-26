#include "pmu/update.h"

#include <string.h>

#include "pmu/proto.h"

enum { JOB_FREE = 0, JOB_PENDING = 1, JOB_DONE = 2 };
enum { INT_NONE = 0, INT_CANCEL = 1, INT_CONFIRM = 2 };

static uint32_t get32(const uint8_t *b)
{
    return (uint32_t)b[0] | ((uint32_t)b[1] << 8) | ((uint32_t)b[2] << 16) | ((uint32_t)b[3] << 24);
}
static void put32(uint8_t *b, uint32_t v)
{
    b[0] = (uint8_t)v; b[1] = (uint8_t)(v >> 8); b[2] = (uint8_t)(v >> 16); b[3] = (uint8_t)(v >> 24);
}

void pmu_up_init(pmu_update_t *u, uint32_t running_version)
{
    memset(u, 0, sizeof *u);
    atomic_store(&u->job_state, JOB_FREE);
    u->running_version = running_version;
}

void pmu_up_set_port(pmu_update_t *u, const pmu_update_port_t *port, uint8_t boot_state, uint32_t now)
{
    u->port = *port;
    u->have_port = true;
    if (boot_state == PMU_BOOT_PENDING_VERIFY) {
        u->state = PMU_UP_PENDING_VERIFY;
        u->verify_start_ms = now;
    }
}

static bool reply(uint8_t svc, uint8_t status, uint8_t *resp, uint16_t *len)
{
    resp[0] = (uint8_t)(svc | 0x80);
    resp[1] = status;
    *len = 2;
    return true;
}

static bool reply_offset(pmu_update_t *u, uint8_t status, uint8_t *resp, uint16_t *len)
{
    reply(0x11, status, resp, len);
    put32(resp + 2, u->received);
    *len = 6;
    return true;
}

static void queue(pmu_update_t *u, uint8_t service, uint8_t internal)
{
    u->job_service = service;
    u->job_internal = internal;
    atomic_store(&u->job_state, JOB_PENDING);
}

bool pmu_up_request(pmu_update_t *u, const uint8_t *req, uint16_t len, bool motion_ok, uint32_t now,
                    uint8_t *resp, uint16_t *resp_len)
{
    uint8_t svc = req[0];
    if (atomic_load(&u->job_state) != JOB_FREE) {
        if (svc == 0x11) return reply_offset(u, PMU_US_BUSY, resp, resp_len);
        return reply(svc, PMU_US_BUSY, resp, resp_len);
    }
    switch (svc) {
    case 0x10: {                                                   /* UPDATE_BEGIN */
        if (len != 41) return reply(svc, PMU_US_SEQUENCE, resp, resp_len);
        if (!u->have_port) return reply(svc, PMU_US_FLASH, resp, resp_len);
        if (u->state != PMU_UP_IDLE) return reply(svc, PMU_US_BUSY, resp, resp_len);
        if (!motion_ok) return reply(svc, PMU_US_NOT_LOCKED, resp, resp_len);
        uint32_t size = get32(req + 1);
        if (size == 0 || size > u->port.slot_size) return reply(svc, PMU_US_TOO_LARGE, resp, resp_len);
        u->size = size;
        memcpy(u->sha_expected, req + 5, 32);
        u->version = get32(req + 37);
        u->received = 0;
        u->last_request_ms = now;
        u->state = PMU_UP_RECEIVING;          /* inhibits motion from now on, also while the area is erased */
        queue(u, svc, INT_NONE);
        return false;
    }
    case 0x11: {                                                   /* UPDATE_DATA */
        if (u->state != PMU_UP_RECEIVING || len < 6) return reply_offset(u, PMU_US_SEQUENCE, resp, resp_len);
        uint32_t offset = get32(req + 1);
        uint32_t n = (uint32_t)len - 5;
        u->last_request_ms = now;
        if (offset != u->received || n > PMU_UPDATE_DATA_MAX || u->received + n > u->size)
            return reply_offset(u, PMU_US_SEQUENCE, resp, resp_len);
        u->job_offset = offset;
        u->job_len = (uint16_t)n;
        memcpy(u->job_data, req + 5, n);
        queue(u, svc, INT_NONE);
        return false;
    }
    case 0x12:                                                     /* UPDATE_END */
        if (u->state != PMU_UP_RECEIVING || u->received != u->size) return reply(svc, PMU_US_SEQUENCE, resp, resp_len);
        u->last_request_ms = now;
        queue(u, svc, INT_NONE);
        return false;
    case 0x13:                                                     /* UPDATE_ABORT */
        if (u->state != PMU_UP_RECEIVING && u->state != PMU_UP_INSTALLED) return reply(svc, PMU_US_OK, resp, resp_len);
        queue(u, svc, INT_NONE);
        return false;
    default:
        return reply(svc, 0x7F, resp, resp_len);
    }
}

void pmu_up_work(pmu_update_t *u)
{
    if (atomic_load(&u->job_state) != JOB_PENDING) return;
    const pmu_update_port_t *p = &u->port;
    uint8_t st = PMU_US_OK;
    if (u->job_internal == INT_CANCEL) {
        if (p->cancel) p->cancel(p->ctx);
    } else if (u->job_internal == INT_CONFIRM) {
        st = p->confirm && p->confirm(p->ctx) ? PMU_US_OK : PMU_US_FLASH;
    } else if (u->job_service == 0x10) {
        st = p->begin && p->begin(p->ctx, u->size) ? PMU_US_OK : PMU_US_FLASH;
        pmu_sha256_init(&u->sha);
    } else if (u->job_service == 0x11) {
        st = p->write && p->write(p->ctx, u->job_offset, u->job_data, u->job_len) ? PMU_US_OK : PMU_US_FLASH;
        if (st == PMU_US_OK) pmu_sha256_update(&u->sha, u->job_data, u->job_len);
        else if (p->cancel) p->cancel(p->ctx);
    } else if (u->job_service == 0x12) {
        uint8_t h[32];
        pmu_sha256_final(&u->sha, h);
        if (memcmp(h, u->sha_expected, 32) != 0) st = PMU_US_SHA_MISMATCH;     /* E13: checksum, no signature */
        else if (!p->finish || !p->finish(p->ctx)) st = PMU_US_INVALID_IMAGE;
        else if (!p->select || !p->select(p->ctx)) st = PMU_US_FLASH;
        if (st != PMU_US_OK && p->cancel) p->cancel(p->ctx);
    } else if (u->job_service == 0x13) {
        if (p->cancel) p->cancel(p->ctx);
    }
    u->job_status = st;
    atomic_store(&u->job_state, JOB_DONE);
}

bool pmu_up_poll(pmu_update_t *u, pmu_events_t *e, uint32_t now, uint8_t *resp, uint16_t *resp_len)
{
    bool have = false;
    if (atomic_load(&u->job_state) == JOB_DONE) {
        uint8_t st = u->job_status;
        if (u->job_internal == INT_CANCEL) {
            u->state = PMU_UP_IDLE;
            pmu_ev_log(e, PMU_EV_UPDATE_FAILED, PMU_UF_TIMEOUT, now);
        } else if (u->job_internal == INT_CONFIRM) {
            if (st == PMU_US_OK) {
                u->state = PMU_UP_IDLE;
                pmu_ev_log(e, PMU_EV_UPDATE_CONFIRMED, (int32_t)u->running_version, now);
            } else {
                pmu_ev_log(e, PMU_EV_UPDATE_FAILED, PMU_UF_FLASH, now);   /* stays pending: rollback at deadline */
            }
        } else {
            switch (u->job_service) {
            case 0x10:
                if (st == PMU_US_OK) {
                    pmu_ev_log(e, PMU_EV_UPDATE_STARTED, (int32_t)u->size, now);
                } else {
                    u->state = PMU_UP_IDLE;
                    pmu_ev_log(e, PMU_EV_UPDATE_FAILED, PMU_UF_FLASH, now);
                }
                have = reply(0x10, st, resp, resp_len);
                break;
            case 0x11:
                if (st == PMU_US_OK) {
                    u->received += u->job_len;
                } else {
                    u->state = PMU_UP_IDLE;
                    pmu_ev_log(e, PMU_EV_UPDATE_FAILED, PMU_UF_FLASH, now);
                }
                have = reply_offset(u, st, resp, resp_len);
                break;
            case 0x12:
                if (st == PMU_US_OK) {
                    u->state = PMU_UP_INSTALLED;
                    pmu_ev_log(e, PMU_EV_UPDATE_INSTALLED, (int32_t)u->version, now);
                } else {
                    u->state = PMU_UP_IDLE;
                    pmu_ev_log(e, PMU_EV_UPDATE_FAILED, st == PMU_US_SHA_MISMATCH ? PMU_UF_SHA
                                                        : st == PMU_US_INVALID_IMAGE ? PMU_UF_INVALID : PMU_UF_FLASH, now);
                }
                have = reply(0x12, st, resp, resp_len);
                break;
            default:                                               /* 0x13 */
                u->state = PMU_UP_IDLE;
                pmu_ev_log(e, PMU_EV_UPDATE_FAILED, PMU_UF_ABORTED, now);
                have = reply(0x13, PMU_US_OK, resp, resp_len);
                break;
            }
        }
        atomic_store(&u->job_state, JOB_FREE);
    }
    if (u->state == PMU_UP_RECEIVING && atomic_load(&u->job_state) == JOB_FREE &&
        (uint32_t)(now - u->last_request_ms) >= PMU_UPDATE_IDLE_MS)
        queue(u, 0, INT_CANCEL);
    return have;
}

uint8_t pmu_up_confirm(pmu_update_t *u, bool self_test_ok, uint32_t now)
{
    (void)now;
    if (u->state != PMU_UP_PENDING_VERIFY) return PMU_CR_DONE;        /* nothing to confirm */
    if (u->rollback || !self_test_ok || atomic_load(&u->job_state) != JOB_FREE) return PMU_CR_REJECTED;
    queue(u, 0, INT_CONFIRM);
    return PMU_CR_ACCEPTED;
}

bool pmu_up_rollback_due(pmu_update_t *u, uint32_t now, uint32_t confirm_s)
{
    if (u->state == PMU_UP_PENDING_VERIFY && !u->rollback && atomic_load(&u->job_state) == JOB_FREE &&
        (uint32_t)(now - u->verify_start_ms) >= confirm_s * 1000u)
        u->rollback = true;
    return u->rollback;
}
