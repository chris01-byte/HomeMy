#include "pmu/recorder.h"

#include <string.h>

#include "pmu/params.h"
#include "pmu/proto.h"

static void put16(uint8_t *b, uint16_t v) { b[0] = (uint8_t)v; b[1] = (uint8_t)(v >> 8); }
static void put32(uint8_t *b, uint32_t v) { put16(b, (uint16_t)v); put16(b + 2, (uint16_t)(v >> 16)); }
static uint32_t get32(const uint8_t *b)
{
    return (uint32_t)b[0] | ((uint32_t)b[1] << 8) | ((uint32_t)b[2] << 16) | ((uint32_t)b[3] << 24);
}

void pmu_rec_encode_sample(const pmu_rec_sample_t *s, uint8_t o[PMU_REC_SAMPLE_SIZE])
{
    put16(o, s->batt_mv);
    put16(o + 2, (uint16_t)s->batt_10ma);
    put16(o + 4, s->sys_mv);
    put16(o + 6, s->motion_mv);
    put16(o + 8, (uint16_t)s->motion_10ma);
    put16(o + 10, (uint16_t)s->charge_10ma);
    put16(o + 12, (uint16_t)s->th20_dc);
    put16(o + 14, (uint16_t)s->th21_dc);
    put16(o + 16, (uint16_t)s->j15_dc);
    put16(o + 18, s->inputs);
    o[20] = (uint8_t)((s->pmu_state & 0x0Fu) | ((s->led_state & 0x0Fu) << 4));
    o[21] = (uint8_t)((s->motion_state & 0x0Fu) | ((s->uv_stage & 3u) << 4) | ((s->t_stage & 3u) << 6));
    o[22] = s->requests;
    o[23] = (uint8_t)((s->i_stage & 3u) | ((s->outputs & 0x0Fu) << 2));
}

void pmu_rec_init(pmu_recorder_t *r, pmu_log_storage_t trend, uint32_t firmware_version, uint32_t table_crc,
                  uint32_t now_ms)
{
    memset(r, 0, sizeof *r);
    r->firmware_version = firmware_version;
    r->table_crc = table_crc;
    r->last_slow_ms = now_ms - PMU_REC_SLOW_PERIOD_MS;
    r->trend = trend;
    r->trend_start_ms = now_ms;
    r->min_batt_mv = INT32_MAX;
    r->max_batt_10ma = r->max_motion_10ma = r->max_t_dc = r->max_j15_dc = INT32_MIN;
    uint32_t newest = 0;
    uint8_t b[PMU_TREND_ENTRY_SIZE];
    for (uint32_t slot = 0; trend.read && slot < trend.capacity; slot++) {
        if (!trend.read(trend.ctx, slot, b)) continue;
        uint32_t seq = get32(b);
        if (seq != PMU_LOG_EMPTY_SEQ && seq % trend.capacity == slot && seq > newest) newest = seq;
    }
    r->trend_next_seq = newest + 1;
}

static void push(uint8_t (*ring)[PMU_REC_SAMPLE_SIZE], uint32_t n, uint32_t *head, uint32_t *count, const uint8_t *s)
{
    memcpy(ring[*head], s, PMU_REC_SAMPLE_SIZE);
    *head = (*head + 1) % n;
    if (*count < n) (*count)++;
}

bool pmu_rec_sample(pmu_recorder_t *r, const pmu_rec_sample_t *s, uint32_t now_ms, uint32_t post_ms)
{
    if (r->frozen) return false;
    uint8_t b[PMU_REC_SAMPLE_SIZE];
    pmu_rec_encode_sample(s, b);
    push(r->fast, PMU_REC_FAST_N, &r->fast_head, &r->fast_count, b);
    if ((uint32_t)(now_ms - r->last_slow_ms) >= PMU_REC_SLOW_PERIOD_MS) {
        push(r->slow, PMU_REC_SLOW_N, &r->slow_head, &r->slow_count, b);
        r->last_slow_ms = now_ms;
    }
    if (r->triggered && (uint32_t)(now_ms - r->trigger_ms) >= post_ms) {
        r->frozen = true;
        /* Position of the trigger in each block: samples taken after it are counted back from the end. */
        uint32_t after_fast = (now_ms - r->trigger_ms) / PMU_REC_FAST_PERIOD_MS;
        uint32_t after_slow = (now_ms - r->trigger_ms) / PMU_REC_SLOW_PERIOD_MS;
        r->fast_trigger_index = r->fast_count > after_fast ? r->fast_count - 1 - after_fast : 0;
        r->slow_trigger_index = r->slow_count > after_slow ? r->slow_count - 1 - after_slow : 0;
        return true;
    }
    return false;
}

void pmu_rec_trigger(pmu_recorder_t *r, uint16_t code, uint8_t severity, uint32_t seq, uint32_t unix_s,
                     uint8_t min_severity, uint32_t now_ms)
{
    if (severity < min_severity) return;
    if (r->triggered || r->frozen) { r->skipped++; return; }
    r->triggered = true;
    r->trigger_ms = now_ms;
    r->trigger_seq = seq;
    r->trigger_code = code;
    r->trigger_severity = severity;
    r->trigger_unix_s = unix_s;
}

bool pmu_rec_pending(const pmu_recorder_t *r) { return r->frozen; }
bool pmu_rec_busy(const pmu_recorder_t *r) { return r->frozen || r->triggered; }

uint32_t pmu_rec_image_size(const pmu_recorder_t *r)
{
    return PMU_REC_HEADER_SIZE + (r->fast_count + r->slow_count) * PMU_REC_SAMPLE_SIZE;
}

static void header(const pmu_recorder_t *r, uint8_t h[PMU_REC_HEADER_SIZE])
{
    memset(h, 0, PMU_REC_HEADER_SIZE);
    put32(h, PMU_REC_MAGIC);
    put16(h + 4, 1);                                   /* format */
    put16(h + 6, PMU_REC_SAMPLE_SIZE);
    put32(h + 8, r->trigger_seq);
    put16(h + 12, r->trigger_code);
    h[14] = r->trigger_severity;
    put32(h + 16, r->trigger_unix_s);
    put32(h + 20, r->trigger_ms);
    put16(h + 24, (uint16_t)r->fast_count);
    put16(h + 26, PMU_REC_FAST_PERIOD_MS);
    put16(h + 28, (uint16_t)r->slow_count);
    put16(h + 30, PMU_REC_SLOW_PERIOD_MS);
    put16(h + 32, (uint16_t)r->fast_trigger_index);
    put16(h + 34, (uint16_t)r->slow_trigger_index);
    put32(h + 36, r->firmware_version);
    put32(h + 40, r->table_crc);
    put32(h + 44, pmu_rec_image_size(r));
    put32(h + 48, r->image_crc);
    put32(h + 60, pmu_crc32(h, 60));
}

static const uint8_t *sample_at(const pmu_recorder_t *r, uint32_t index)
{
    if (index < r->fast_count) {
        uint32_t oldest = (r->fast_head + PMU_REC_FAST_N - r->fast_count) % PMU_REC_FAST_N;
        return r->fast[(oldest + index) % PMU_REC_FAST_N];
    }
    index -= r->fast_count;
    uint32_t oldest = (r->slow_head + PMU_REC_SLOW_N - r->slow_count) % PMU_REC_SLOW_N;
    return r->slow[(oldest + index) % PMU_REC_SLOW_N];
}

void pmu_rec_image_read(const pmu_recorder_t *r, uint32_t offset, uint8_t *buf, uint32_t len)
{
    uint8_t h[PMU_REC_HEADER_SIZE];
    if (offset < PMU_REC_HEADER_SIZE) header(r, h);
    for (uint32_t i = 0; i < len; i++) {
        uint32_t o = offset + i;
        if (o < PMU_REC_HEADER_SIZE) {
            buf[i] = h[o];
        } else {
            uint32_t d = o - PMU_REC_HEADER_SIZE;
            buf[i] = sample_at(r, d / PMU_REC_SAMPLE_SIZE)[d % PMU_REC_SAMPLE_SIZE];
        }
    }
}

static void resume(pmu_recorder_t *r)
{
    r->frozen = false;
    r->triggered = false;
    r->fast_count = r->slow_count = 0;
    r->fast_head = r->slow_head = 0;
}

int pmu_rec_flush(pmu_recorder_t *r, const pmu_rec_storage_t *st)
{
    int slot = pmu_rec_write(r, st);
    pmu_rec_resume(r);
    return slot;
}

/* CRC-32 over the data blocks (everything after the header). About 10 ms, so not in the control cycle. */
static uint32_t data_crc(const pmu_recorder_t *r)
{
    uint8_t buf[256];
    uint32_t size = pmu_rec_image_size(r), crc = 0xFFFFFFFFu;
    for (uint32_t off = PMU_REC_HEADER_SIZE; off < size; off += sizeof buf) {
        uint32_t n = size - off < sizeof buf ? size - off : (uint32_t)sizeof buf;
        pmu_rec_image_read(r, off, buf, n);
        for (uint32_t i = 0; i < n; i++) {
            crc ^= buf[i];
            for (int k = 0; k < 8; k++) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
        }
    }
    return ~crc;
}

int pmu_rec_write(pmu_recorder_t *r, const pmu_rec_storage_t *st)
{
    if (!r->frozen) return -1;
    r->image_crc = data_crc(r);
    uint32_t size = pmu_rec_image_size(r);
    int slot = -1;
    uint32_t oldest_seq = UINT32_MAX;
    uint8_t h[PMU_REC_HEADER_SIZE];
    for (uint16_t s = 0; s < st->slots && size <= st->slot_size; s++) {
        bool valid = st->read(st->ctx, s, 0, h, sizeof h) && get32(h) == PMU_REC_MAGIC &&
                     get32(h + 60) == pmu_crc32(h, 60);
        uint32_t seq = valid ? get32(h + 8) : 0;      /* empty or damaged slots are used first */
        if (slot < 0 || seq < oldest_seq) { slot = s; oldest_seq = seq; }
    }
    bool ok = slot >= 0 && st->erase(st->ctx, (uint16_t)slot);
    uint8_t buf[256];
    /* Data first, header last: a recording interrupted by a power loss has no valid header. */
    for (uint32_t off = PMU_REC_HEADER_SIZE; ok && off < size; off += sizeof buf) {
        uint32_t n = size - off < sizeof buf ? size - off : (uint32_t)sizeof buf;
        pmu_rec_image_read(r, off, buf, n);
        ok = st->write(st->ctx, (uint16_t)slot, off, buf, n);
    }
    if (ok) {
        header(r, h);
        ok = st->write(st->ctx, (uint16_t)slot, 0, h, sizeof h);
    }
    return ok ? slot : -1;
}

void pmu_rec_resume(pmu_recorder_t *r) { resume(r); }

bool pmu_rec_read_header(const pmu_rec_storage_t *st, uint16_t slot, uint8_t h[PMU_REC_HEADER_SIZE])
{
    return st && st->read && slot < st->slots && st->read(st->ctx, slot, 0, h, PMU_REC_HEADER_SIZE) &&
           get32(h) == PMU_REC_MAGIC && get32(h + 60) == pmu_crc32(h, 60) && get32(h + 44) <= st->slot_size;
}

/* ---- trend ------------------------------------------------------------------------------------------------ */
static int16_t s16(int64_t v) { return pmu_sat_s16(v); }

void pmu_trend_update(pmu_recorder_t *r, const pmu_rec_sample_t *s, uint32_t unix_s, uint32_t now_ms, uint32_t period_s)
{
    if (s->batt_mv != PMU_INVALID_U16) {
        r->sum_batt_mv += s->batt_mv;
        if (s->batt_mv < r->min_batt_mv) r->min_batt_mv = s->batt_mv;
    }
    if (s->batt_10ma != PMU_INVALID_S16) {
        r->sum_batt_10ma += s->batt_10ma;
        if (s->batt_10ma > r->max_batt_10ma) r->max_batt_10ma = s->batt_10ma;
    }
    if (s->motion_mv != PMU_INVALID_U16) r->sum_motion_mv += s->motion_mv;
    if (s->motion_10ma != PMU_INVALID_S16 && s->motion_10ma > r->max_motion_10ma) r->max_motion_10ma = s->motion_10ma;
    if (s->charge_10ma != PMU_INVALID_S16) r->sum_charge_10ma += s->charge_10ma;
    int32_t t = s->th20_dc != PMU_INVALID_S16 ? s->th20_dc : INT32_MIN;
    if (s->th21_dc != PMU_INVALID_S16 && s->th21_dc > t) t = s->th21_dc;
    if (t > r->max_t_dc) r->max_t_dc = t;
    if (s->j15_dc != PMU_INVALID_S16 && s->j15_dc > r->max_j15_dc) r->max_j15_dc = s->j15_dc;
    r->trend_n++;
    if ((uint32_t)(now_ms - r->trend_start_ms) < period_s * 1000u) return;

    uint8_t e[PMU_TREND_ENTRY_SIZE];
    uint32_t n = r->trend_n;
    uint32_t seq = r->trend_next_seq++;
    put32(e, seq);
    put32(e + 4, unix_s);
    put32(e + 8, now_ms / 1000u);
    put16(e + 12, r->min_batt_mv == INT32_MAX ? PMU_INVALID_U16 : (uint16_t)r->min_batt_mv);
    put16(e + 14, (uint16_t)(r->sum_batt_mv / n));
    put16(e + 16, (uint16_t)(r->max_batt_10ma == INT32_MIN ? PMU_INVALID_S16 : s16(r->max_batt_10ma)));
    put16(e + 18, (uint16_t)s16(r->sum_batt_10ma / n));
    put16(e + 20, (uint16_t)(r->sum_motion_mv / n));
    put16(e + 22, (uint16_t)(r->max_motion_10ma == INT32_MIN ? PMU_INVALID_S16 : s16(r->max_motion_10ma)));
    put16(e + 24, (uint16_t)(r->max_t_dc == INT32_MIN ? PMU_INVALID_S16 : s16(r->max_t_dc)));
    put16(e + 26, (uint16_t)(r->max_j15_dc == INT32_MIN ? PMU_INVALID_S16 : s16(r->max_j15_dc)));
    put16(e + 28, (uint16_t)s16(r->sum_charge_10ma / n));
    e[30] = (uint8_t)((s->pmu_state & 0x0Fu) | ((s->led_state & 0x0Fu) << 4));
    e[31] = (uint8_t)((s->motion_state & 0x0Fu) | ((s->uv_stage & 3u) << 4) | ((s->t_stage & 3u) << 6));
    if (!r->trend.write || r->trend.capacity == 0 || !r->trend.write(r->trend.ctx, seq % r->trend.capacity, e))
        r->trend_write_errors++;
    r->trend_start_ms = now_ms;
    r->trend_n = 0;
    r->sum_batt_mv = r->sum_batt_10ma = r->sum_motion_mv = r->sum_charge_10ma = 0;
    r->min_batt_mv = INT32_MAX;
    r->max_batt_10ma = r->max_motion_10ma = r->max_t_dc = r->max_j15_dc = INT32_MIN;
}

uint32_t pmu_trend_newest(const pmu_recorder_t *r) { return r->trend_next_seq - 1; }

static uint32_t trend_first_possible(const pmu_recorder_t *r, uint32_t newest)
{
    return newest > r->trend.capacity ? newest - r->trend.capacity + 1 : 1;
}

/* As for the event log: entries erased with their flash sector are skipped. */
uint32_t pmu_trend_oldest(const pmu_recorder_t *r)
{
    uint32_t newest = pmu_trend_newest(r);
    if (newest == 0) return 0;
    uint8_t entry[PMU_TREND_ENTRY_SIZE];
    uint32_t seq = trend_first_possible(r, newest);
    while (seq < newest && !pmu_trend_read(r, seq, entry)) seq++;
    return seq;
}

bool pmu_trend_read(const pmu_recorder_t *r, uint32_t seq, uint8_t entry[PMU_TREND_ENTRY_SIZE])
{
    uint32_t newest = pmu_trend_newest(r);
    if (seq == 0 || seq > newest || seq < trend_first_possible(r, newest) || !r->trend.read) return false;
    if (!r->trend.read(r->trend.ctx, seq % r->trend.capacity, entry)) return false;
    return get32(entry) == seq;
}
