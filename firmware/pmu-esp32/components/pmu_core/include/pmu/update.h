#pragma once
/*
 * Firmware update over CAN (FW-82, FW-83; contracts/hardware/pmu-update.md).
 *
 * The bulk services UPDATE_BEGIN, UPDATE_DATA, UPDATE_END and UPDATE_ABORT arrive in the 10 ms cycle. Their flash
 * work (erasing the second program area takes seconds) is handed over as a job: the platform calls
 * pmu_up_work() from a worker task when pmu_up_work_pending() is true; the cycle picks up the result and sends the
 * response. Only the job fields and the SHA-256 state are touched by the worker.
 *
 * After a restart into the new image the platform reports PMU_BOOT_PENDING_VERIFY. Motion stays inhibited until
 * Linux sends UPDATE_CONFIRM; without it within update_confirm_s the PMU asks for a restart into the previous image.
 */
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>

#include "pmu/events.h"
#include "pmu/sha256.h"

#define PMU_UPDATE_IDLE_MS 60000u       /* a transfer without requests this long is abandoned */
#define PMU_UPDATE_DATA_MAX 4088u

/* Platform access to the second program area. All calls come from the worker task. */
typedef struct {
    uint32_t slot_size;                                                     /* largest image */
    bool (*begin)(void *ctx, uint32_t size);                                /* erase the target area */
    bool (*write)(void *ctx, uint32_t offset, const uint8_t *data, uint32_t len);
    bool (*finish)(void *ctx);           /* image complete: check its format; false = image invalid */
    bool (*select)(void *ctx);           /* start the new image at the next restart, pending verification */
    void (*cancel)(void *ctx);           /* forget the transfer, keep the running image selected */
    bool (*confirm)(void *ctx);          /* accept the running image after an update */
    void *ctx;
} pmu_update_port_t;

enum { PMU_BOOT_NORMAL = 0, PMU_BOOT_PENDING_VERIFY, PMU_BOOT_AFTER_ROLLBACK };
enum { PMU_UP_IDLE = 0, PMU_UP_RECEIVING, PMU_UP_INSTALLED, PMU_UP_PENDING_VERIFY };
/* Response status of the update services (byte 1). */
enum { PMU_US_OK = 0, PMU_US_NOT_LOCKED = 1, PMU_US_TOO_LARGE = 2, PMU_US_BUSY = 3, PMU_US_FLASH = 4,
       PMU_US_SHA_MISMATCH = 5, PMU_US_INVALID_IMAGE = 6, PMU_US_SEQUENCE = 7 };
/* Value of UPDATE_FAILED. */
enum { PMU_UF_ABORTED = 1, PMU_UF_TIMEOUT = 2, PMU_UF_FLASH = 3, PMU_UF_SHA = 5, PMU_UF_INVALID = 6 };

typedef struct {
    pmu_update_port_t port;
    bool have_port;
    uint8_t state;                     /* PMU_UP_* */
    uint32_t size, received, version, running_version;
    uint8_t sha_expected[32];
    uint32_t last_request_ms, verify_start_ms;
    bool rollback;                     /* restart into the previous image requested */
    /* job: written by the cycle while free, by the worker while pending */
    _Atomic uint8_t job_state;         /* 0 free, 1 pending, 2 done */
    uint8_t job_service;               /* 0x10..0x13, or 0 for internal jobs */
    uint8_t job_internal;              /* 0 none, 1 cancel after timeout, 2 confirm */
    uint32_t job_offset;
    uint16_t job_len;
    uint8_t job_data[PMU_UPDATE_DATA_MAX];
    uint8_t job_status;
    pmu_sha256_t sha;
} pmu_update_t;

void pmu_up_init(pmu_update_t *u, uint32_t running_version);
/* Platform: program area access and what the boot loader started (after init, before the first cycle). */
void pmu_up_set_port(pmu_update_t *u, const pmu_update_port_t *port, uint8_t boot_state, uint32_t now_ms);

/* A bulk request for services 0x10..0x13. Returns true if resp holds the response now; false if a job runs
 * and the response follows from pmu_up_poll(). motion_ok: motion locked and arms parked. */
bool pmu_up_request(pmu_update_t *u, const uint8_t *req, uint16_t len, bool motion_ok, uint32_t now_ms,
                    uint8_t *resp, uint16_t *resp_len);
/* Every cycle: finishes jobs (events, response), abandons stale transfers. Returns true if resp holds a response. */
bool pmu_up_poll(pmu_update_t *u, pmu_events_t *e, uint32_t now_ms, uint8_t *resp, uint16_t *resp_len);
/* UPDATE_CONFIRM. Returns a command result (PMU_CR_*). */
uint8_t pmu_up_confirm(pmu_update_t *u, bool self_test_ok, uint32_t now_ms);
/* True once the confirmation deadline has passed without UPDATE_CONFIRM: restart into the previous image. */
bool pmu_up_rollback_due(pmu_update_t *u, uint32_t now_ms, uint32_t confirm_s);

static inline bool pmu_up_work_pending(pmu_update_t *u) { return atomic_load(&u->job_state) == 1; }
/* Worker task: runs the pending job. Never call it from the cycle on the ESP32 (flash erase takes seconds). */
void pmu_up_work(pmu_update_t *u);
static inline bool pmu_up_active(const pmu_update_t *u) { return u->state != PMU_UP_IDLE; }
