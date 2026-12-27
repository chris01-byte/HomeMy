/* Host tests of the data recorder: fault recordings and trend. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "pmu/params.h"
#include "pmu/proto.h"
#include "pmu/recorder.h"

static int failures, checks;
#define CHECK(c)                                                                    \
    do {                                                                            \
        checks++;                                                                   \
        if (!(c)) { failures++; printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } \
    } while (0)

#define SLOTS 3
#define SLOT_SIZE 65536u
static uint8_t flash[SLOTS][SLOT_SIZE];
static int erases;
static bool f_erase(void *c, uint16_t s) { (void)c; memset(flash[s], 0xFF, SLOT_SIZE); erases++; return true; }
static bool f_write(void *c, uint16_t s, uint32_t o, const uint8_t *d, uint32_t n) { (void)c; memcpy(flash[s] + o, d, n); return true; }
static bool f_read(void *c, uint16_t s, uint32_t o, uint8_t *d, uint32_t n) { (void)c; memcpy(d, flash[s] + o, n); return true; }
static const pmu_rec_storage_t ST = {SLOTS, SLOT_SIZE, f_erase, f_write, f_read, NULL};

#define TCAP 16
static uint8_t trend[TCAP][PMU_TREND_ENTRY_SIZE];
static bool t_w(void *c, uint32_t s, const uint8_t e[32]) { (void)c; memcpy(trend[s], e, 32); return true; }
static bool t_r(void *c, uint32_t s, uint8_t e[32]) { (void)c; memcpy(e, trend[s], 32); return true; }

static uint16_t g16(const uint8_t *b) { return (uint16_t)(b[0] | b[1] << 8); }
static uint32_t g32(const uint8_t *b) { return (uint32_t)g16(b) | (uint32_t)g16(b + 2) << 16; }

static pmu_rec_sample_t sample(uint32_t t)
{
    pmu_rec_sample_t s = {.batt_mv = (uint16_t)(40000 - t / 10), .sys_mv = 39900, .motion_mv = 39800, .drive_mv = 39700, .inputs = 0x0FFF,
                          .batt_10ma = (int16_t)(t % 1000), .motion_10ma = 100, .charge_10ma = 0, .th20_dc = 350,
                          .th21_dc = 360, .j15_dc = PMU_INVALID_S16, .pmu_state = PMU_ST_RUN, .led_state = PMU_LC_OPERATING,
                          .motion_state = PMU_MS_ENABLED, .uv_stage = 1, .t_stage = 0, .i_stage = 2, .requests = 0x10,
                          .outputs = 0x1B};
    return s;
}

static pmu_recorder_t R;                                /* 57 KB: static like on the ESP32 */

static void test_recording(void)
{
    memset(flash, 0xFF, sizeof flash);
    memset(trend, 0xFF, sizeof trend);
    pmu_rec_init(&R, (pmu_log_storage_t){TCAP, t_w, t_r, NULL, 0}, 0x010203, 0xAABBCCDD, 0);
    uint32_t t = 0;
    for (; t < 200000; t += 10) pmu_rec_sample(&R, &(pmu_rec_sample_t){0}, t, 5000);   /* 200 s of history */
    pmu_rec_sample_t s;
    for (; t < 300000; t += 10) { s = sample(t); pmu_rec_sample(&R, &s, t, 5000); }
    CHECK(R.fast_count == PMU_REC_FAST_N && R.slow_count == PMU_REC_SLOW_N && !pmu_rec_pending(&R));

    pmu_rec_trigger(&R, 0x0101, PMU_SEV_WARNING, 41, 0, PMU_SEV_STOP, t);    /* below the trigger level */
    CHECK(!R.triggered);
    pmu_rec_trigger(&R, 0x0202, PMU_SEV_STOP, 42, 1766000000u, PMU_SEV_STOP, t);
    uint32_t trig = t;
    bool frozen = false;
    for (; !frozen && t < trig + 6000; t += 10) { s = sample(t); frozen = pmu_rec_sample(&R, &s, t, 5000); }
    CHECK(frozen && pmu_rec_pending(&R) && t - 10 - trig == 5000);
    pmu_rec_trigger(&R, 0x0203, PMU_SEV_FAULT, 43, 0, PMU_SEV_STOP, t);     /* while pending: skipped */
    CHECK(R.skipped == 1);
    s = sample(t);
    CHECK(!pmu_rec_sample(&R, &s, t, 5000) && R.fast_count == PMU_REC_FAST_N);  /* frozen: no sampling */

    uint32_t size = pmu_rec_image_size(&R);
    CHECK(size == PMU_REC_IMAGE_MAX && size <= SLOT_SIZE);
    int slot = pmu_rec_flush(&R, &ST);
    CHECK(slot == 0 && !pmu_rec_pending(&R) && R.fast_count == 0);
    const uint8_t *h = flash[0];
    CHECK(g32(h) == PMU_REC_MAGIC && g16(h + 4) == 2 && g16(h + 6) == 26 && g32(h + 8) == 42 && g16(h + 12) == 0x0202);
    CHECK(g32(h + 16) == 1766000000u && g16(h + 24) == PMU_REC_FAST_N && g16(h + 28) == PMU_REC_SLOW_N);
    CHECK(g32(h + 36) == 0x010203 && g32(h + 40) == 0xAABBCCDD && g32(h + 44) == size && g32(h + 60) == pmu_crc32(h, 60));
    CHECK(g32(h + 48) == pmu_crc32(h + PMU_REC_HEADER_SIZE, size - PMU_REC_HEADER_SIZE));
    /* The trigger sample sits 5 s before the end of the fast block (500 samples at 10 ms). */
    uint16_t fi = g16(h + 32);
    CHECK(fi == PMU_REC_FAST_N - 1 - 500);
    const uint8_t *ts = h + PMU_REC_HEADER_SIZE + fi * PMU_REC_SAMPLE_SIZE;
    CHECK(g16(ts) == (uint16_t)(40000 - trig / 10));            /* battery voltage of the trigger sample */
    const uint8_t *last = h + PMU_REC_HEADER_SIZE + (PMU_REC_FAST_N - 1) * PMU_REC_SAMPLE_SIZE;
    CHECK(last[20] == (PMU_ST_RUN | PMU_LC_OPERATING << 4) && last[21] == (PMU_MS_ENABLED | 1 << 4));
    CHECK(last[22] == 0x10 && last[23] == (2 | 0x1B << 2) && g16(last + 16) == PMU_INVALID_S16);
    CHECK(g16(last + 24) == 39700 && g16(last + 18) == 0x0FFF);
    /* Slow block: 120 s at 100 ms; the oldest sample (about 185 s) lies in the zero history, the newest is the
     * freeze time. */
    const uint8_t *slow0 = h + PMU_REC_HEADER_SIZE + PMU_REC_FAST_N * PMU_REC_SAMPLE_SIZE;
    const uint8_t *slown = slow0 + (PMU_REC_SLOW_N - 1) * PMU_REC_SAMPLE_SIZE;
    CHECK(g16(slow0) == 0 && g16(slown) == (uint16_t)(40000 - (trig + 5000) / 10));
    CHECK(g16(h + 34) == PMU_REC_SLOW_N - 1 - 50);

    /* Further recordings go to empty slots first, then replace the oldest. */
    for (int k = 0; k < 3; k++) {
        pmu_rec_trigger(&R, 0x0501, PMU_SEV_STOP, 50u + (uint32_t)k, 0, PMU_SEV_STOP, t);
        for (bool f = false; !f; t += 10) { s = sample(t); f = pmu_rec_sample(&R, &s, t, 1000); }
        int sl = pmu_rec_flush(&R, &ST);
        CHECK(sl == (k == 0 ? 1 : k == 1 ? 2 : 0));
    }
    CHECK(g32(flash[0] + 8) == 52 && g32(flash[1] + 8) == 50 && g32(flash[2] + 8) == 51);
    /* A short recording right after the flush: the rings start empty, the image is smaller. */
    CHECK(R.fast_count == 0);

    /* A damaged header (power lost while writing) marks the slot as free. */
    flash[1][3] ^= 0xFF;
    pmu_rec_trigger(&R, 0x0501, PMU_SEV_STOP, 60, 0, PMU_SEV_STOP, t);
    for (bool f = false; !f; t += 10) { s = sample(t); f = pmu_rec_sample(&R, &s, t, 100); }
    CHECK(pmu_rec_flush(&R, &ST) == 1);
}

static void test_trend(void)
{
    memset(trend, 0xFF, sizeof trend);
    pmu_rec_init(&R, (pmu_log_storage_t){TCAP, t_w, t_r, NULL, 0}, 1, 2, 0);
    uint32_t t = 0;
    for (; t <= 10000; t += 10) {
        pmu_rec_sample_t s = sample(t);
        s.batt_10ma = (int16_t)(t == 5000 ? 5200 : 300);        /* one short current peak */
        s.th21_dc = (int16_t)(t == 7000 ? 650 : 360);
        pmu_trend_update(&R, &s, 1766000000u + t / 1000, t, 10);
    }
    CHECK(pmu_trend_newest(&R) == 1 && pmu_trend_oldest(&R) == 1);
    uint8_t e[32];
    CHECK(pmu_trend_read(&R, 1, e));
    CHECK(g32(e) == 1 && g32(e + 4) == 1766000010u && g32(e + 8) == 10);
    CHECK(g16(e + 12) == 40000 - 1000 && (int16_t)g16(e + 16) == 5200 && (int16_t)g16(e + 18) >= 300);
    CHECK((int16_t)g16(e + 24) == 650 && g16(e + 26) == PMU_INVALID_S16);
    for (; t <= 300000; t += 10) { pmu_rec_sample_t s = sample(t); pmu_trend_update(&R, &s, 0, t, 10); }
    uint32_t newest = pmu_trend_newest(&R);
    CHECK(newest == 30 && pmu_trend_oldest(&R) == newest - TCAP + 1 && !pmu_trend_read(&R, 1, e));
    pmu_rec_init(&R, (pmu_log_storage_t){TCAP, t_w, t_r, NULL, 0}, 1, 2, t);       /* restart */
    CHECK(pmu_trend_newest(&R) == newest);
    memset(trend[(newest + 1) % TCAP], 0xFF, PMU_TREND_ENTRY_SIZE);             /* the supply failed while writing the next one: */
    trend[(newest + 1) % TCAP][0] = (uint8_t)((newest + 1) % 256);              /* only the lowest byte of its number arrived */
    pmu_rec_init(&R, (pmu_log_storage_t){TCAP, t_w, t_r, NULL, 0}, 1, 2, t);
    CHECK(pmu_trend_newest(&R) == newest);
}

int main(void)
{
    test_recording();
    test_trend();
    printf("%d checks, %d failures\n", checks, failures);
    return failures ? EXIT_FAILURE : EXIT_SUCCESS;
}
