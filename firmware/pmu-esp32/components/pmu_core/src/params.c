#include "pmu/params.h"

#include <string.h>

/* Stored blob, little endian:
 *   u32 magic "PMP2", u32 table CRC-32, u32 revision, u16 count, u16 reserved,
 *   count x (u16 id, s32/u32 value, s32/u32 start value at that time), u32 CRC-32 of everything before.
 * Read-only parameters are not stored. */
#define BLOB_MAGIC 0x32504D50u
#define ENTRY 10u
static uint8_t blob[PMU_PARAM_BLOB_MAX];             /* static: too big for the stack of a small task */

uint32_t pmu_crc32(const uint8_t *data, size_t len) { return pmu_crc32_more(0, data, len); }

uint32_t pmu_crc32_more(uint32_t crc, const uint8_t *data, size_t len)
{
    crc = ~crc;
    for (size_t i = 0; i < len; i++) {
        crc ^= data[i];
        for (int b = 0; b < 8; b++)
            crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    }
    return ~crc;
}

static void put16(uint8_t *b, uint16_t v) { b[0] = (uint8_t)v; b[1] = (uint8_t)(v >> 8); }
static void put32(uint8_t *b, uint32_t v) { put16(b, (uint16_t)v); put16(b + 2, (uint16_t)(v >> 16)); }
static uint16_t get16(const uint8_t *b) { return (uint16_t)(b[0] | (b[1] << 8)); }
static uint32_t get32(const uint8_t *b) { return (uint32_t)get16(b) | ((uint32_t)get16(b + 2) << 16); }

int pmu_param_index(uint16_t id)
{
    int lo = 0, hi = PMU_PARAM_COUNT - 1;            /* table is sorted by id */
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        if (pmu_param_defs[mid].id == id) return mid;
        if (pmu_param_defs[mid].id < id) lo = mid + 1; else hi = mid - 1;
    }
    return -1;
}

int64_t pmu_param_get(const pmu_params_t *p, int index) { return p->active[index]; }

int64_t pmu_param_from_wire(const pmu_param_def_t *d, uint32_t raw)
{
    return d->type == PMU_T_U32 ? (int64_t)raw : (int64_t)(int32_t)raw;
}

static void set_starts(int64_t *v)
{
    for (int i = 0; i < PMU_PARAM_COUNT; i++) v[i] = pmu_param_defs[i].start;
}

static bool in_limits(int i, int64_t v) { return v >= pmu_param_defs[i].min && v <= pmu_param_defs[i].max; }

static void replace(pmu_params_t *p, int i, bool *calibration)
{
    p->scratch[i] = pmu_param_defs[i].start;
    for (uint16_t k = 0; k < p->migrated_count && k < PMU_PARAM_REPLACED_MAX; k++)
        if (p->replaced[k] == pmu_param_defs[i].id) return;
    if (p->migrated_count < PMU_PARAM_REPLACED_MAX) p->replaced[p->migrated_count] = pmu_param_defs[i].id;
    p->migrated_count++;
    if (pmu_param_defs[i].cls == PMU_CLASS_KALIBRIERUNG) *calibration = true;
}

static pmu_set_state_t load_blob(pmu_params_t *p)
{
    size_t len = 0;
    if (!p->storage.load || !p->storage.load(p->storage.ctx, blob, sizeof blob, &len)) return PMU_SET_MISSING;
    if (len < 20 || len > sizeof blob || get32(blob) != BLOB_MAGIC) return PMU_SET_CORRUPT;
    if (pmu_crc32(blob, len - 4) != get32(blob + len - 4)) return PMU_SET_CORRUPT;
    uint16_t count = get16(blob + 12);
    if (len != 20u + ENTRY * count) return PMU_SET_CORRUPT;
    bool same_table = get32(blob + 4) == PMU_PARAM_TABLE_CRC32, calibration = false;
    set_starts(p->scratch);
    static bool seen[PMU_PARAM_COUNT];
    memset(seen, 0, sizeof seen);
    for (uint16_t k = 0; k < count; k++) {
        const uint8_t *e = blob + 16 + ENTRY * k;
        int i = pmu_param_index(get16(e));
        if (i < 0 || pmu_param_defs[i].access == PMU_A_RO) {
            if (same_table) return PMU_SET_CORRUPT;
            continue;                                   /* parameter removed by a newer table */
        }
        const pmu_param_def_t *d = &pmu_param_defs[i];
        int64_t v = pmu_param_from_wire(d, get32(e + 2)), old_start = pmu_param_from_wire(d, get32(e + 6));
        seen[i] = true;
        if (v == old_start) {                           /* never changed by hand: follows the table */
            if (v != d->start) p->updated_count++;
            continue;
        }
        if (in_limits(i, v)) p->scratch[i] = v;
        else if (same_table) return PMU_SET_CORRUPT;
        else replace(p, i, &calibration);
    }
    for (int i = 0; same_table && i < PMU_PARAM_COUNT; i++)
        if (pmu_param_defs[i].access == PMU_A_RW && !seen[i]) return PMU_SET_CORRUPT;
    /* A new rule may reject the old combination: only the parameters of that rule take their start values. */
    for (int rule, n = 0; (rule = pmu_params_check_rules(p->scratch)) >= 0; n++) {
        if (same_table || n > PMU_PARAM_RULE_COUNT) return PMU_SET_TABLE_MISMATCH;
        for (int k = 0; k < PMU_PARAM_RULE_MEMBERS && pmu_param_rule_members[rule][k] >= 0; k++)
            replace(p, pmu_param_rule_members[rule][k], &calibration);
    }
    p->revision = get32(blob + 8);
    memcpy(p->active, p->scratch, sizeof p->active);
    return calibration ? PMU_SET_CALIBRATION_LOST : PMU_SET_OK;
}

void pmu_params_init(pmu_params_t *p, pmu_param_storage_t storage, pmu_param_log_fn log, void *log_ctx)
{
    memset(p, 0, sizeof *p);
    p->storage = storage;
    p->log = log;
    p->log_ctx = log_ctx;
    set_starts(p->active);
    p->set_state = load_blob(p);
    p->copy_damaged = storage.damaged && storage.damaged(storage.ctx);
    if (p->set_state != PMU_SET_OK && p->set_state != PMU_SET_CALIBRATION_LOST) {
        set_starts(p->active);
        p->migrated_count = p->updated_count = 0;
        p->revision = 0;
    }
    memcpy(p->stored, p->active, sizeof p->stored);
    p->active[PMU_P_PARAM_TABLE_CRC32] = PMU_PARAM_TABLE_CRC32;
    p->active[PMU_P_PARAM_SET_REVISION] = p->revision;
}

bool pmu_params_set_valid(const pmu_params_t *p) { return p->set_state == PMU_SET_OK; }

bool pmu_params_unsaved(const pmu_params_t *p)
{
    for (int i = 0; i < PMU_PARAM_COUNT; i++)
        if (pmu_param_defs[i].access == PMU_A_RW && p->active[i] != p->stored[i]) return true;
    return false;
}

void pmu_params_set_info(pmu_params_t *p, int index, int64_t value)
{
    if (index >= 0 && index < PMU_PARAM_COUNT && pmu_param_defs[index].access == PMU_A_RO) p->active[index] = value;
}

pmu_param_status_t pmu_param_write(pmu_params_t *p, uint16_t id, int64_t value, bool motion_locked, uint8_t source)
{
    int i = pmu_param_index(id);
    if (i < 0) return PMU_PS_UNKNOWN_ID;
    const pmu_param_def_t *d = &pmu_param_defs[i];
    if (d->access == PMU_A_RO) return PMU_PS_READ_ONLY;
    if (value < d->min) return PMU_PS_BELOW_MIN;
    if (value > d->max) return PMU_PS_ABOVE_MAX;
    if (d->cls == PMU_CLASS_SCHUTZ && !motion_locked && p->active[PMU_P_PROTECTION_CHANGE_MOTION_OFF] != 0)
        return PMU_PS_MOTION_ACTIVE;
    if (i == PMU_P_CHARGE_SENSOR_PRESENT && !motion_locked) return PMU_PS_MOTION_ACTIVE;
    memcpy(p->scratch, p->active, sizeof p->scratch);
    p->scratch[i] = value;
    if (pmu_params_check_rules(p->scratch) >= 0) return PMU_PS_RULE_VIOLATION;
    int64_t old = p->active[i];
    p->active[i] = value;
    if (p->log && old != value) p->log(p->log_ctx, id, old, value, source);
    return PMU_PS_OK;
}

pmu_param_status_t pmu_params_save(pmu_params_t *p)
{
    if (pmu_params_check_rules(p->active) >= 0) return PMU_PS_RULE_VIOLATION;   /* would be rejected at the next start */
    uint16_t count = 0;
    put32(blob, BLOB_MAGIC);
    put32(blob + 4, PMU_PARAM_TABLE_CRC32);
    put32(blob + 8, p->revision + 1u);
    for (int i = 0; i < PMU_PARAM_COUNT; i++) {
        if (pmu_param_defs[i].access == PMU_A_RO) continue;
        uint8_t *e = blob + 16 + ENTRY * count++;
        put16(e, pmu_param_defs[i].id);
        put32(e + 2, (uint32_t)p->active[i]);
        put32(e + 6, (uint32_t)pmu_param_defs[i].start);
    }
    put16(blob + 12, count);
    put16(blob + 14, 0);
    size_t len = 16u + ENTRY * count;
    put32(blob + len, pmu_crc32(blob, len));
    len += 4;
    if (!p->storage.save || !p->storage.save(p->storage.ctx, blob, len)) return PMU_PS_STORAGE_ERROR;
    p->revision++;
    p->active[PMU_P_PARAM_SET_REVISION] = p->revision;
    memcpy(p->stored, p->active, sizeof p->stored);
    p->set_state = PMU_SET_OK;
    return PMU_PS_OK;
}
_Static_assert(20u + ENTRY * PMU_PARAM_COUNT <= PMU_PARAM_BLOB_MAX, "parameter set does not fit its flash area");

static uint16_t copy_from(pmu_params_t *p, const int64_t *src)
{
    uint16_t changed = 0;
    for (int i = 0; i < PMU_PARAM_COUNT; i++) {
        if (pmu_param_defs[i].access == PMU_A_RO || p->active[i] == src[i]) continue;
        int64_t old = p->active[i];
        p->active[i] = src[i];
        changed++;
        if (p->log) p->log(p->log_ctx, pmu_param_defs[i].id, old, src[i], PMU_SRC_RESTORE);
    }
    return changed;
}

uint16_t pmu_params_revert(pmu_params_t *p)
{
    memcpy(p->scratch, p->stored, sizeof p->scratch);
    return copy_from(p, p->scratch);
}

pmu_param_status_t pmu_params_restore_start(pmu_params_t *p, uint16_t *changed)
{
    *changed = 0;
    set_starts(p->scratch);
    for (int i = 0; i < PMU_PARAM_COUNT; i++)
        if (pmu_param_defs[i].cls == PMU_CLASS_KALIBRIERUNG || i == PMU_P_PROTECTION_CHANGE_MOTION_OFF)
            p->scratch[i] = p->active[i];
    if (pmu_params_check_rules(p->scratch) >= 0) return PMU_PS_RULE_VIOLATION;
    *changed = copy_from(p, p->scratch);
    return PMU_PS_OK;
}
