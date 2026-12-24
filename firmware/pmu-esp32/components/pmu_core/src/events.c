#include "pmu/events.h"

#include <string.h>

#include "pmu/proto.h"

static void put16(uint8_t *b, uint16_t v) { b[0] = (uint8_t)v; b[1] = (uint8_t)(v >> 8); }
static void put32(uint8_t *b, uint32_t v) { put16(b, (uint16_t)v); put16(b + 2, (uint16_t)(v >> 16)); }
static uint32_t get32(const uint8_t *b)
{
    return (uint32_t)b[0] | ((uint32_t)b[1] << 8) | ((uint32_t)b[2] << 16) | ((uint32_t)b[3] << 24);
}

int pmu_ev_index(uint16_t code)
{
    int lo = 0, hi = PMU_EVENT_COUNT - 1;                /* table is sorted by code */
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        if (pmu_event_defs[mid].code == code) return mid;
        if (pmu_event_defs[mid].code < code) lo = mid + 1; else hi = mid - 1;
    }
    return -1;
}

/* The number after the newest entry. The numbers of a ring belong to two rounds: the running one from the first place on,
 * behind it the one before. When the supply fails while an entry is being written, bits that were not written yet stay 1, and
 * its number reads far too high; taking the highest number would then make the whole log unreadable. So the lowest round
 * decides, and the round above it only counts in front of it. Such a place cannot be written again before its sector is
 * erased: the next free one follows, and the numbers never run backwards. */
uint32_t pmu_ring_next_seq(const pmu_log_storage_t *log)
{
    uint8_t b[PMU_LOG_ENTRY_SIZE];
    uint32_t cap = log->capacity, low = UINT32_MAX, last = 0, above = 0, n = 0;
    if (!log->read || cap == 0) return 1;
    for (uint32_t slot = 0; slot < cap; slot++) {
        uint32_t seq = log->read(log->ctx, slot, b) ? get32(b) : PMU_LOG_EMPTY_SEQ, round = seq / cap;
        if (seq == PMU_LOG_EMPTY_SEQ || seq == 0 || seq % cap != slot) continue;
        n++;
        if (round < low) {
            above = round + 1 == low ? last + 1 : 0;
            low = round;
        }
        if (round == low) last = slot;
    }
    /* After a full round nearly every place is written: a few entries of a later round alone are none. */
    if (n == 0 || (low > 0 && n < cap / 2)) low = last = above = 0;
    uint32_t next = (above ? (low + 1) * cap + above - 1 : low * cap + last) + 1;
    for (; log->sector > 1 && next % log->sector != 0; next++) {
        bool blank = log->read(log->ctx, next % cap, b);
        for (uint32_t i = 0; i < sizeof b; i++) blank = blank && b[i] == 0xFF;
        if (blank) break;
    }
    return next;
}

void pmu_ev_init(pmu_events_t *e, pmu_log_storage_t log, pmu_ev_notify_fn notify, void *notify_ctx)
{
    memset(e, 0, sizeof *e);
    e->snap = (pmu_snapshot_t){PMU_INVALID_U16, PMU_INVALID_U16, PMU_INVALID_U16, PMU_INVALID_S16, PMU_INVALID_S16,
                               PMU_INVALID_S16, PMU_INVALID_S16, PMU_INVALID_S16, 0, 0};   /* nothing measured yet */
    e->log = log;
    e->notify = notify;
    e->notify_ctx = notify_ctx;
    e->next_seq = pmu_ring_next_seq(&log);
}

void pmu_ev_set_snapshot(pmu_events_t *e, const pmu_snapshot_t *s) { e->snap = *s; }

void pmu_ev_set_time(pmu_events_t *e, uint64_t unix_ms, uint32_t now_ms)
{
    e->time_valid = true;
    e->unix_base_ms = unix_ms;
    e->uptime_base_ms = now_ms;
}

uint32_t pmu_ev_unix_s(const pmu_events_t *e, uint32_t now_ms)
{
    return e->time_valid ? (uint32_t)((e->unix_base_ms + (uint32_t)(now_ms - e->uptime_base_ms)) / 1000u) : 0u;
}

static uint32_t write_entry(pmu_events_t *e, uint16_t code, uint8_t severity, const uint8_t detail[16], uint32_t now)
{
    uint8_t b[PMU_LOG_ENTRY_SIZE];
    uint32_t seq = e->next_seq++;
    put32(b, seq);
    put32(b + 4, pmu_ev_unix_s(e, now));
    put32(b + 8, now);
    put16(b + 12, code);
    b[14] = severity;
    b[15] = (uint8_t)((e->snap.pmu_state & 0x0Fu) | ((e->snap.led_state & 0x0Fu) << 4));
    memcpy(b + 16, detail, 16);
    if (!e->log.write || e->log.capacity == 0 || !e->log.write(e->log.ctx, seq % e->log.capacity, b))
        e->log_write_errors++;
    return seq;
}

static void snapshot_detail(const pmu_snapshot_t *s, uint8_t d[16])
{
    put16(d, s->batt_mv);
    put16(d + 2, (uint16_t)s->batt_10ma);
    put16(d + 4, s->sys_mv);
    put16(d + 6, s->motion_mv);
    put16(d + 8, (uint16_t)s->motion_10ma);
    put16(d + 10, (uint16_t)s->th20_dc);
    put16(d + 12, (uint16_t)s->th21_dc);
    put16(d + 14, (uint16_t)s->j15_dc);
}

static void emit(pmu_events_t *e, int i, int32_t value, uint32_t now)
{
    uint8_t d[16];
    snapshot_detail(&e->snap, d);
    uint32_t seq = write_entry(e, pmu_event_defs[i].code, pmu_event_defs[i].severity, d, now);
    if (e->notify) e->notify(e->notify_ctx, pmu_event_defs[i].code, pmu_event_defs[i].severity, seq, value);
}

bool pmu_ev_set(pmu_events_t *e, uint16_t code, bool cause, int32_t value, uint32_t now_ms)
{
    int i = pmu_ev_index(code);
    if (i < 0) return false;
    bool rising = cause && !e->cause[i];
    e->cause[i] = cause;
    if (pmu_event_defs[i].severity == PMU_SEV_INFO) {
        if (rising) emit(e, i, value, now_ms);
        return rising;
    }
    if (rising && !e->active[i]) {
        e->active[i] = true;
        emit(e, i, value, now_ms);
        return true;
    }
    if (!cause && e->active[i] && pmu_event_defs[i].clearing == PMU_CLEAR_AUTO) e->active[i] = false;
    return false;
}

void pmu_ev_log(pmu_events_t *e, uint16_t code, int32_t value, uint32_t now_ms)
{
    int i = pmu_ev_index(code);
    if (i >= 0) emit(e, i, value, now_ms);
}

void pmu_ev_log_param(pmu_events_t *e, uint16_t id, int64_t old_value, int64_t new_value, uint8_t source, bool notify,
                      uint32_t now_ms)
{
    uint8_t d[16] = {0};
    put16(d, id);
    put32(d + 2, (uint32_t)old_value);
    put32(d + 6, (uint32_t)new_value);
    d[10] = source;
    uint32_t seq = write_entry(e, PMU_EV_PARAM_CHANGED, PMU_SEV_INFO, d, now_ms);
    if (notify && e->notify) e->notify(e->notify_ctx, PMU_EV_PARAM_CHANGED, PMU_SEV_INFO, seq, id);
}

int pmu_ev_acknowledge(pmu_events_t *e, uint16_t code)
{
    int n = 0;
    for (int i = 0; i < PMU_EVENT_COUNT; i++) {
        if (code != 0 && pmu_event_defs[i].code != code) continue;
        if (e->active[i] && pmu_event_defs[i].clearing == PMU_CLEAR_ACK && !e->cause[i]) {
            e->active[i] = false;
            n++;
        }
    }
    return n;
}

void pmu_ev_restore(pmu_events_t *e, uint16_t code, int32_t value, uint32_t now_ms)
{
    int i = pmu_ev_index(code);
    if (i < 0 || e->active[i]) return;
    e->active[i] = true;
    emit(e, i, value, now_ms);
}

bool pmu_ev_service_clear(pmu_events_t *e, uint16_t code)
{
    int i = pmu_ev_index(code);
    if (i < 0 || !e->active[i] || e->cause[i] || pmu_event_defs[i].clearing != PMU_CLEAR_SERVICE) return false;
    e->active[i] = false;
    return true;
}

bool pmu_ev_active(const pmu_events_t *e, uint16_t code)
{
    int i = pmu_ev_index(code);
    return i >= 0 && e->active[i];
}

uint8_t pmu_ev_count(const pmu_events_t *e, uint8_t min_severity)
{
    uint8_t n = 0;
    for (int i = 0; i < PMU_EVENT_COUNT; i++)
        if (e->active[i] && pmu_event_defs[i].severity >= min_severity && n < 255) n++;
    return n;
}

uint8_t pmu_ev_stop(const pmu_events_t *e)
{
    uint8_t s = PMU_STOP_NONE;
    for (int i = 0; i < PMU_EVENT_COUNT; i++)
        if (e->active[i] && pmu_event_defs[i].stop > s) s = pmu_event_defs[i].stop;
    return s;
}

bool pmu_ev_waiting_for_ack(const pmu_events_t *e)
{
    for (int i = 0; i < PMU_EVENT_COUNT; i++)
        if (e->active[i] && pmu_event_defs[i].clearing == PMU_CLEAR_ACK) return true;
    return false;
}

uint32_t pmu_log_newest(const pmu_events_t *e) { return e->next_seq - 1; }

static uint32_t log_first_possible(const pmu_events_t *e, uint32_t newest)
{
    return newest > e->log.capacity ? newest - e->log.capacity + 1 : 1;
}

bool pmu_log_read(const pmu_events_t *e, uint32_t seq, uint8_t entry[PMU_LOG_ENTRY_SIZE])
{
    uint32_t newest = pmu_log_newest(e);
    if (seq == 0 || seq > newest || seq < log_first_possible(e, newest) || !e->log.read) return false;
    if (!e->log.read(e->log.ctx, seq % e->log.capacity, entry)) return false;
    return get32(entry) == seq;
}

/* Flash erases whole sectors: when the ring wraps, the oldest entries of a sector are gone before the sector is
 * written again. The oldest entry is the first one that can still be read. */
uint32_t pmu_log_oldest(const pmu_events_t *e)
{
    uint32_t newest = pmu_log_newest(e);
    if (newest == 0) return 0;
    uint8_t entry[PMU_LOG_ENTRY_SIZE];
    uint32_t seq = log_first_possible(e, newest);
    while (seq < newest && !pmu_log_read(e, seq, entry)) seq++;
    return seq;
}
