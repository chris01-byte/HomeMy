#pragma once
/*
 * ISO-TP (ISO 15765-2) on 0x330 (Linux -> PMU) and 0x331 (PMU -> Linux), normal addressing, frames padded with 0xCC,
 * messages up to 4095 bytes (contracts/hardware/pmu-can-interface.md, "Bulk Transfer").
 * One request at a time: a received request stays in rx until pmu_isotp_request_done(); one response at a time.
 */
#include <stdbool.h>
#include <stdint.h>

#define PMU_ISOTP_MAX 4095u
#define PMU_ISOTP_TIMEOUT_MS 1000u          /* N_Cr and N_Bs */
#define PMU_ISOTP_MAX_FRAMES_PER_POLL 16u   /* consecutive frames sent per poll at most */

typedef void (*pmu_isotp_send_fn)(void *ctx, const uint8_t frame[8]);   /* sends one frame on 0x331 */

typedef struct {
    pmu_isotp_send_fn send;
    void *ctx;
    uint8_t rx[PMU_ISOTP_MAX];
    uint16_t rx_len, rx_got;
    uint8_t rx_sn;
    bool rx_active, rx_done;
    uint32_t rx_time;
    uint8_t tx[PMU_ISOTP_MAX];
    uint16_t tx_len, tx_sent;
    uint8_t tx_sn, tx_state, tx_bs, tx_bs_left, tx_stmin;
    uint32_t tx_time;
    uint32_t errors;
} pmu_isotp_t;

void pmu_isotp_init(pmu_isotp_t *t, pmu_isotp_send_fn send, void *ctx);
/* A frame received on 0x330. stmin_ms goes into the flow control the PMU sends. Returns true if a complete
 * request is now in t->rx (t->rx_len bytes). */
bool pmu_isotp_on_frame(pmu_isotp_t *t, const uint8_t f[8], uint8_t stmin_ms, uint32_t now_ms);
void pmu_isotp_request_done(pmu_isotp_t *t);
/* Starts sending a response. False if a response is still being sent or len is 0 or too long. */
bool pmu_isotp_send(pmu_isotp_t *t, const uint8_t *data, uint16_t len, uint32_t now_ms);
/* Sends due consecutive frames and handles timeouts. Call every cycle, or more often for a faster transfer. */
void pmu_isotp_poll(pmu_isotp_t *t, uint32_t now_ms);
static inline bool pmu_isotp_sending(const pmu_isotp_t *t) { return t->tx_state != 0; }
