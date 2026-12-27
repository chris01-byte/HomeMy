#pragma once
/*
 * Data recorder (contracts/hardware/pmu-can-interface.md "Data Recorder").
 *
 * 1. Fault recordings. Two RAM rings run all the time: every cycle (10 ms) for the last 10 s, and every 100 ms for
 *    the last 120 s. An event with severity >= rec_trigger_severity starts a recording: sampling goes on for
 *    rec_post_ms, then both rings are frozen and written to one of the flash slots (oldest overwritten).
 *    While the image is written, sampling pauses.
 * 2. Trend. Every rec_trend_period_s one 32-byte entry with minimum, mean and maximum values goes to a flash ring.
 *
 * Flash access goes through storage interfaces; writing a recording is done by pmu_rec_flush(), which the
 * platform calls outside the 10 ms cycle (separate task on the ESP32).
 */
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "pmu/events.h"

#define PMU_REC_SAMPLE_SIZE 26u
#define PMU_REC_FAST_N 1000u        /* 10 s at 10 ms */
#define PMU_REC_FAST_PERIOD_MS 10u
#define PMU_REC_SLOW_N 1200u        /* 120 s at 100 ms */
#define PMU_REC_SLOW_PERIOD_MS 100u
#define PMU_REC_HEADER_SIZE 64u
#define PMU_REC_IMAGE_MAX (PMU_REC_HEADER_SIZE + (PMU_REC_FAST_N + PMU_REC_SLOW_N) * PMU_REC_SAMPLE_SIZE)
#define PMU_REC_MAGIC 0x52554D50u   /* "PMUR" */
#define PMU_TREND_ENTRY_SIZE 32u

/* One sample, 26 bytes on the wire and in flash (layout in the contract). */
typedef struct {
    uint16_t batt_mv, sys_mv, motion_mv, drive_mv, inputs;
    int16_t batt_10ma, motion_10ma, charge_10ma, th20_dc, th21_dc, j15_dc;
    uint8_t pmu_state, led_state, motion_state, uv_stage, t_stage, i_stage, requests, outputs;
} pmu_rec_sample_t;

typedef struct {
    uint16_t slots;
    uint32_t slot_size;
    bool (*erase)(void *ctx, uint16_t slot);
    bool (*write)(void *ctx, uint16_t slot, uint32_t offset, const uint8_t *data, uint32_t len);
    bool (*read)(void *ctx, uint16_t slot, uint32_t offset, uint8_t *data, uint32_t len);
    void *ctx;
} pmu_rec_storage_t;

typedef struct {
    uint8_t fast[PMU_REC_FAST_N][PMU_REC_SAMPLE_SIZE];
    uint8_t slow[PMU_REC_SLOW_N][PMU_REC_SAMPLE_SIZE];
    uint32_t fast_head, fast_count, slow_head, slow_count;
    uint32_t last_slow_ms;
    /* trigger and freeze */
    bool triggered, frozen;
    uint32_t trigger_ms, trigger_seq, trigger_unix_s;
    uint16_t trigger_code;
    uint8_t trigger_severity;
    uint32_t fast_trigger_index, slow_trigger_index;  /* position of the trigger sample in the image blocks */
    uint32_t image_crc;
    uint32_t firmware_version, table_crc;
    uint32_t skipped;                                 /* triggers ignored while a recording was pending */
    /* trend */
    pmu_log_storage_t trend;
    uint32_t trend_next_seq, trend_start_ms, trend_n;
    int64_t sum_batt_mv, sum_batt_10ma, sum_motion_mv, sum_charge_10ma;
    int32_t min_batt_mv, max_batt_10ma, max_motion_10ma, max_t_dc, max_j15_dc;
    uint32_t trend_write_errors;
} pmu_recorder_t;

void pmu_rec_init(pmu_recorder_t *r, pmu_log_storage_t trend, uint32_t firmware_version, uint32_t table_crc,
                  uint32_t now_ms);
void pmu_rec_encode_sample(const pmu_rec_sample_t *s, uint8_t out[PMU_REC_SAMPLE_SIZE]);

/* Called every cycle. post_ms: rec_post_ms. Returns true when a recording has just been frozen. */
bool pmu_rec_sample(pmu_recorder_t *r, const pmu_rec_sample_t *s, uint32_t now_ms, uint32_t post_ms);
/* Called for every event; starts a recording if severity >= min_severity and none is pending. */
void pmu_rec_trigger(pmu_recorder_t *r, uint16_t code, uint8_t severity, uint32_t seq, uint32_t unix_s,
                     uint8_t min_severity, uint32_t now_ms);
bool pmu_rec_pending(const pmu_recorder_t *r);   /* frozen, waiting for pmu_rec_flush */
bool pmu_rec_busy(const pmu_recorder_t *r);      /* from the trigger until sampling has resumed */

/* Image of the frozen recording: header followed by the fast and the slow block, oldest sample first. */
uint32_t pmu_rec_image_size(const pmu_recorder_t *r);
void pmu_rec_image_read(const pmu_recorder_t *r, uint32_t offset, uint8_t *buf, uint32_t len);

/* Writes the frozen recording into the slot holding the oldest (or no) recording and resumes sampling.
 * Returns the slot, or -1 on a storage error (the recording is dropped). */
int pmu_rec_flush(pmu_recorder_t *r, const pmu_rec_storage_t *st);
/* The same in two parts for a separate flash task: pmu_rec_write only reads the frozen rings (worker task),
 * pmu_rec_resume restarts sampling (cycle). The recording stays pending until pmu_rec_resume. */
int pmu_rec_write(pmu_recorder_t *r, const pmu_rec_storage_t *st);
/* Header of a stored recording; false if the slot is empty, damaged or being rewritten. Only reads. */
bool pmu_rec_read_header(const pmu_rec_storage_t *st, uint16_t slot, uint8_t h[PMU_REC_HEADER_SIZE]);
void pmu_rec_resume(pmu_recorder_t *r);

/* Trend: called every cycle with the sample; writes an entry every period_s. */
void pmu_trend_update(pmu_recorder_t *r, const pmu_rec_sample_t *s, uint32_t unix_s, uint32_t now_ms, uint32_t period_s);
uint32_t pmu_trend_newest(const pmu_recorder_t *r);   /* 0 if empty */
uint32_t pmu_trend_oldest(const pmu_recorder_t *r);
bool pmu_trend_read(const pmu_recorder_t *r, uint32_t seq, uint8_t entry[PMU_TREND_ENTRY_SIZE]);
