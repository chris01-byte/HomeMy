#include "pmu/isotp.h"

#include <string.h>

enum { TX_IDLE = 0, TX_WAIT_FC, TX_SENDING };
#define PAD 0xCC

void pmu_isotp_init(pmu_isotp_t *t, pmu_isotp_send_fn send, void *ctx)
{
    memset(t, 0, sizeof *t);
    t->send = send;
    t->ctx = ctx;
}

static void out(pmu_isotp_t *t, const uint8_t f[8])
{
    if (t->send) t->send(t->ctx, f);
}

static void flow_control(pmu_isotp_t *t, uint8_t status, uint8_t stmin)
{
    uint8_t f[8] = {(uint8_t)(0x30 | status), 0, stmin, PAD, PAD, PAD, PAD, PAD};
    out(t, f);
}

static void on_flow_control(pmu_isotp_t *t, const uint8_t f[8], uint32_t now)
{
    if (t->tx_state != TX_WAIT_FC) return;
    uint8_t fs = f[0] & 0x0F;
    if (fs == 1) { t->tx_time = now; return; }                 /* wait */
    if (fs != 0) { t->tx_state = TX_IDLE; t->errors++; return; } /* overflow or invalid: give up */
    t->tx_bs = f[1];
    t->tx_bs_left = f[1];
    uint8_t st = f[2];
    t->tx_stmin = st <= 0x7F ? st : (st >= 0xF1 && st <= 0xF9) ? 0 : 0x7F;
    t->tx_state = TX_SENDING;
    t->tx_time = now - t->tx_stmin;                           /* first consecutive frame may go at once */
}

bool pmu_isotp_on_frame(pmu_isotp_t *t, const uint8_t f[8], uint8_t stmin_ms, uint32_t now)
{
    uint8_t type = f[0] >> 4;
    if (type == 3) { on_flow_control(t, f, now); return false; }
    if (t->rx_done) { t->errors++; return false; }            /* previous request not handled yet */
    if (type == 0) {
        uint8_t n = f[0] & 0x0F;
        if (n == 0 || n > 7) { t->errors++; return false; }
        memcpy(t->rx, f + 1, n);
        t->rx_len = n;
        t->rx_active = false;
        t->rx_done = true;
        return true;
    }
    if (type == 1) {
        uint16_t n = (uint16_t)((f[0] & 0x0F) << 8 | f[1]);
        if (n < 8) { t->errors++; return false; }
        if (n > PMU_ISOTP_MAX) { flow_control(t, 2, 0); t->errors++; return false; }
        memcpy(t->rx, f + 2, 6);
        t->rx_len = n;
        t->rx_got = 6;
        t->rx_sn = 1;
        t->rx_active = true;
        t->rx_time = now;
        flow_control(t, 0, stmin_ms);
        return false;
    }
    if (type == 2 && t->rx_active) {
        if ((f[0] & 0x0F) != t->rx_sn) { t->rx_active = false; t->errors++; return false; }
        t->rx_sn = (uint8_t)((t->rx_sn + 1) & 0x0F);
        uint16_t n = (uint16_t)(t->rx_len - t->rx_got < 7 ? t->rx_len - t->rx_got : 7);
        memcpy(t->rx + t->rx_got, f + 1, n);
        t->rx_got = (uint16_t)(t->rx_got + n);
        t->rx_time = now;
        if (t->rx_got == t->rx_len) {
            t->rx_active = false;
            t->rx_done = true;
            return true;
        }
    }
    return false;
}

void pmu_isotp_request_done(pmu_isotp_t *t) { t->rx_done = false; }

bool pmu_isotp_send(pmu_isotp_t *t, const uint8_t *data, uint16_t len, uint32_t now)
{
    if (t->tx_state != TX_IDLE || len == 0 || len > PMU_ISOTP_MAX) { t->errors++; return false; }
    uint8_t f[8];
    memset(f, PAD, 8);
    if (len <= 7) {
        f[0] = (uint8_t)len;
        memcpy(f + 1, data, len);
        out(t, f);
        return true;
    }
    memcpy(t->tx, data, len);
    t->tx_len = len;
    f[0] = (uint8_t)(0x10 | (len >> 8));
    f[1] = (uint8_t)len;
    memcpy(f + 2, data, 6);
    t->tx_sent = 6;
    t->tx_sn = 1;
    t->tx_state = TX_WAIT_FC;
    t->tx_time = now;
    out(t, f);
    return true;
}

void pmu_isotp_poll(pmu_isotp_t *t, uint32_t now)
{
    if (t->rx_active && (uint32_t)(now - t->rx_time) > PMU_ISOTP_TIMEOUT_MS) { t->rx_active = false; t->errors++; }
    if (t->tx_state == TX_WAIT_FC && (uint32_t)(now - t->tx_time) > PMU_ISOTP_TIMEOUT_MS) {
        t->tx_state = TX_IDLE;
        t->errors++;
    }
    if (t->tx_state != TX_SENDING) return;
    /* With STmin > 0 the frames due since the last one are sent; called every millisecond this keeps STmin exactly,
     * called every 10 ms it sends short bursts with the same average rate. */
    uint32_t due = t->tx_stmin ? (uint32_t)(now - t->tx_time) / t->tx_stmin : PMU_ISOTP_MAX_FRAMES_PER_POLL;
    if (due > PMU_ISOTP_MAX_FRAMES_PER_POLL) due = PMU_ISOTP_MAX_FRAMES_PER_POLL;
    while (due-- && t->tx_state == TX_SENDING) {
        uint8_t f[8];
        memset(f, PAD, 8);
        f[0] = (uint8_t)(0x20 | t->tx_sn);
        uint16_t n = (uint16_t)(t->tx_len - t->tx_sent < 7 ? t->tx_len - t->tx_sent : 7);
        memcpy(f + 1, t->tx + t->tx_sent, n);
        out(t, f);
        t->tx_sent = (uint16_t)(t->tx_sent + n);
        t->tx_sn = (uint8_t)((t->tx_sn + 1) & 0x0F);
        t->tx_time = t->tx_stmin ? t->tx_time + t->tx_stmin : now;
        if (t->tx_sent >= t->tx_len) { t->tx_state = TX_IDLE; break; }
        if (t->tx_bs && --t->tx_bs_left == 0) { t->tx_state = TX_WAIT_FC; t->tx_time = now; }
    }
}
