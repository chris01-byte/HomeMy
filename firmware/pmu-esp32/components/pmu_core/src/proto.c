#include "pmu/proto.h"

#include <string.h>

static void put16(uint8_t *b, uint16_t v) { b[0] = (uint8_t)v; b[1] = (uint8_t)(v >> 8); }
static void put32(uint8_t *b, uint32_t v) { put16(b, (uint16_t)v); put16(b + 2, (uint16_t)(v >> 16)); }

uint16_t pmu_sat_u16(int64_t v) { return (v < 0 || v >= PMU_INVALID_U16) ? PMU_INVALID_U16 : (uint16_t)v; }
int16_t pmu_sat_s16(int64_t v) { return (v <= -32768 || v >= PMU_INVALID_S16) ? PMU_INVALID_S16 : (int16_t)v; }

void pmu_encode_status(const pmu_status_frame_t *s, uint8_t out[8])
{
    out[0] = s->counter;
    out[1] = (uint8_t)((s->pmu_state & 0x0Fu) | ((s->led_state & 0x0Fu) << 4));
    out[2] = s->motion_state;
    out[3] = s->requests;
    put16(out + 4, s->inhibit);
    out[6] = (uint8_t)((s->uv_stage & 3u) | ((s->temp_stage & 3u) << 2) | ((s->current_stage & 3u) << 4) |
                       (s->ov_warning ? 0x40u : 0u) | (s->unsaved ? 0x80u : 0u));
    out[7] = s->active_events;
}

void pmu_encode_hold_status(uint8_t hold, const pmu_heartbeat_frame_t *last, uint16_t left_s, uint8_t out[8])
{
    memset(out, 0, 8);
    out[0] = hold;
    out[1] = last->flags;
    out[2] = (uint8_t)last->number;
    out[3] = (uint8_t)(last->number >> 8);
    out[4] = (uint8_t)left_s;
    out[5] = (uint8_t)(left_s >> 8);
}

void pmu_encode_event(uint16_t code, uint8_t severity, uint32_t log_seq, int32_t value, uint8_t out[8])
{
    put16(out, code);
    out[2] = severity;
    out[3] = (uint8_t)log_seq;
    put32(out + 4, (uint32_t)value);
}

void pmu_encode_command_reply(const pmu_command_reply_t *r, uint8_t out[8])
{
    out[0] = r->command;
    out[1] = r->sequence;
    out[2] = r->result;
    out[3] = r->reason;
    put32(out + 4, r->detail);
}

void pmu_encode_meas_battery(uint16_t batt_mv, int16_t batt_10ma, int16_t charge_10ma, uint16_t soc_permille,
                             uint8_t out[8])
{
    put16(out, batt_mv);
    put16(out + 2, (uint16_t)batt_10ma);
    put16(out + 4, (uint16_t)charge_10ma);
    put16(out + 6, soc_permille);
}

void pmu_encode_meas_buses(uint16_t sys_mv, uint16_t motion_mv, int16_t motion_10ma, uint16_t rest_mv, uint8_t out[8])
{
    put16(out, sys_mv);
    put16(out + 2, motion_mv);
    put16(out + 4, (uint16_t)motion_10ma);
    put16(out + 6, rest_mv);
}

void pmu_encode_meas_temperatures(int16_t th20_dc, int16_t th21_dc, int16_t j15_dc, int16_t ina_dc, uint8_t out[8])
{
    put16(out, (uint16_t)th20_dc);
    put16(out + 2, (uint16_t)th21_dc);
    put16(out + 4, (uint16_t)j15_dc);
    put16(out + 6, (uint16_t)ina_dc);
}

void pmu_encode_meas_energy(int32_t charge_mah, int32_t energy_cwh, uint8_t out[8])
{
    put32(out, (uint32_t)charge_mah);
    put32(out + 4, (uint32_t)energy_cwh);
}

void pmu_encode_meas_io(uint16_t inputs, uint8_t outputs, uint16_t chop_on_ms, uint16_t chop_switch_ons, uint8_t out[8])
{
    put16(out, inputs);
    out[2] = outputs;
    out[3] = 0;
    put16(out + 4, chop_on_ms);
    put16(out + 6, chop_switch_ons);
}

void pmu_decode_heartbeat(const uint8_t in[8], pmu_heartbeat_frame_t *h)
{
    h->counter = in[0];
    h->linux_state = in[1];
    h->flags = in[2];
    h->mode = in[3];
    h->number = (uint16_t)(in[4] | in[5] << 8);
}

void pmu_decode_command(const uint8_t in[8], pmu_command_frame_t *c)
{
    c->command = in[0];
    c->sequence = in[1];
    memcpy(c->args, in + 2, sizeof c->args);
}

uint64_t pmu_decode_time_sync(const uint8_t in[8])
{
    uint64_t v = 0;
    for (int i = 7; i >= 0; i--) v = (v << 8) | in[i];
    return v;
}

void pmu_hb_init(pmu_heartbeat_t *hb) { memset(hb, 0, sizeof *hb); }

bool pmu_hb_on_frame(pmu_heartbeat_t *hb, const uint8_t in[8], uint32_t now_ms)
{
    pmu_heartbeat_frame_t f;
    pmu_decode_heartbeat(in, &f);
    if (hb->seen && f.counter == hb->last_counter) return false;     /* frozen sender: not a fresh heartbeat */
    if (f.linux_state > PMU_LC_SHUTTING_DOWN) return false;          /* no such state: not from the PMU service */
    hb->seen = true;
    hb->ever_valid = true;
    hb->last_counter = f.counter;
    hb->last_ms = now_ms;
    hb->last = f;
    return true;
}

bool pmu_hb_valid(const pmu_heartbeat_t *hb, uint32_t now_ms, uint32_t stale_ms)
{
    return hb->seen && (uint32_t)(now_ms - hb->last_ms) <= stale_ms;
}

bool pmu_hb_linux_ready(const pmu_heartbeat_t *hb)
{
    return hb->last.linux_state == PMU_LC_READY || hb->last.linux_state == PMU_LC_READY_LIMITED ||
           hb->last.linux_state == PMU_LC_OPERATING;
}

bool pmu_hb_knows_base(const pmu_heartbeat_t *hb)
{
    return pmu_hb_linux_ready(hb) || hb->last.linux_state == PMU_LC_SHUTTING_DOWN;
}
