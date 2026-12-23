#pragma once
/*
 * Parameter store of the PMU (contracts/hardware/pmu-can-interface.md, "Parameter Access"; FW-01 to FW-04, FW-84).
 *
 * Active values change at once on a write ("try"); stored values change only with pmu_params_save().
 * Every write is checked against min/max and all cross-parameter rules; a refused write changes nothing.
 * Platform independent: flash access goes through pmu_param_storage_t, logging through a callback.
 */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "pmu_params_gen.h"

/* Status codes of PARAM_REPLY byte 1. */
typedef enum {
    PMU_PS_OK = 0,
    PMU_PS_UNKNOWN_ID = 1,
    PMU_PS_READ_ONLY = 2,
    PMU_PS_BELOW_MIN = 3,
    PMU_PS_ABOVE_MAX = 4,
    PMU_PS_RULE_VIOLATION = 5,
    PMU_PS_MOTION_ACTIVE = 6,
    PMU_PS_STORAGE_ERROR = 7,
    PMU_PS_BUSY = 8,
    PMU_PS_BAD_OPERATION = 9,
} pmu_param_status_t;

/* Why the stored set was not used at start (event PARAM_SET_INVALID, value). */
typedef enum { PMU_SET_OK = 0, PMU_SET_MISSING = 1, PMU_SET_CORRUPT = 2, PMU_SET_TABLE_MISMATCH = 3,
               PMU_SET_CALIBRATION_LOST = 4 } pmu_set_state_t;

/* Source of a change in the log entry. */
enum { PMU_SRC_PARAM_ACCESS = 0, PMU_SRC_CALIBRATION = 1, PMU_SRC_RESTORE = 2 };

#define PMU_PARAM_BLOB_MAX 4000u      /* room for 398 parameters; one flash sector with the header of the platform */
#define PMU_PARAM_REPLACED_MAX 16

typedef struct {
    /* load: copy the stored blob into buf (at most cap bytes), set *len; return false if nothing is stored. */
    bool (*load)(void *ctx, uint8_t *buf, size_t cap, size_t *len);
    /* save: replace the stored blob atomically; return false on failure. */
    bool (*save)(void *ctx, const uint8_t *buf, size_t len);
    /* damaged: a stored copy has a wrong checksum, so load may have returned an older one. May be NULL. */
    bool (*damaged)(void *ctx);
    void *ctx;
} pmu_param_storage_t;

typedef void (*pmu_param_log_fn)(void *ctx, uint16_t id, int64_t old_value, int64_t new_value, uint8_t source);

typedef struct {
    int64_t active[PMU_PARAM_COUNT];
    int64_t stored[PMU_PARAM_COUNT];
    int64_t scratch[PMU_PARAM_COUNT];
    uint32_t revision;
    pmu_set_state_t set_state;   /* state found at start; PMU_SET_OK after a successful save */
    /* After an update with a changed table: */
    uint16_t migrated_count;     /* stored values replaced because they no longer fit limits or rules */
    uint16_t updated_count;      /* values never changed by hand that follow a new start value */
    uint16_t replaced[PMU_PARAM_REPLACED_MAX];   /* ids of the replaced values, migrated_count of them */
    bool copy_damaged;           /* one of the stored copies is damaged */
    pmu_param_storage_t storage;
    pmu_param_log_fn log;
    void *log_ctx;
} pmu_params_t;

/* Loads the stored set; falls back to start values if it is missing or corrupt (FW-04). If the table has changed
 * since the set was saved: a value equal to its old start value takes the new one, a value outside the new limits or
 * part of a broken rule is replaced by its start value and listed in replaced[], everything else is kept. */
void pmu_params_init(pmu_params_t *p, pmu_param_storage_t storage, pmu_param_log_fn log, void *log_ctx);

/* True if the active set may be used for motion: a valid set was loaded or saved (FW-04). */
bool pmu_params_set_valid(const pmu_params_t *p);
bool pmu_params_unsaved(const pmu_params_t *p);

int pmu_param_index(uint16_t id);                     /* -1 if unknown */
int64_t pmu_param_get(const pmu_params_t *p, int index); /* active value, for use inside the firmware */

/* Firmware-internal update of read-only information parameters (version, uptime, ...). Not logged. */
void pmu_params_set_info(pmu_params_t *p, int index, int64_t value);

/* Write an active value. motion_locked: motion state is LOCKED (protection_change_motion_off rule). */
pmu_param_status_t pmu_param_write(pmu_params_t *p, uint16_t id, int64_t value, bool motion_locked, uint8_t source);

pmu_param_status_t pmu_params_save(pmu_params_t *p);
uint16_t pmu_params_revert(pmu_params_t *p);        /* active <- stored; returns number of changed values */
/* active <- start values, except the calibration and protection_change_motion_off. Changes nothing and returns
 * PMU_PS_RULE_VIOLATION if the start values do not fit the calibration kept. */
pmu_param_status_t pmu_params_restore_start(pmu_params_t *p, uint16_t *changed);

/* Converts the 32-bit field of a frame into a value of the parameter's type. */
int64_t pmu_param_from_wire(const pmu_param_def_t *d, uint32_t raw);

uint32_t pmu_crc32(const uint8_t *data, size_t len);
uint32_t pmu_crc32_more(uint32_t crc, const uint8_t *data, size_t len);   /* continues a CRC-32 over more data */
