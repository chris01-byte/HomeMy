#pragma once
/*
 * Events and event log (contracts/hardware/pmu-can-interface.md "Events", "Event Log Entry"; pmu-events.yaml).
 *
 * pmu_ev_set() is called with the current state of a cause. A rising cause activates the event, writes a log
 * entry and sends a notification. Clearing depends on the event table: "auto" ends with the cause, "quittung"
 * additionally needs pmu_ev_acknowledge(), "neustart" stays active until the next start.
 * Info events are only logged (pmu_ev_log), they are never active.
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu_params_gen.h"

#define PMU_LOG_ENTRY_SIZE 32u
#define PMU_LOG_EMPTY_SEQ 0xFFFFFFFFu

/* Values written into the detail part of a log entry. Unavailable values as PMU_INVALID_U16/S16. */
typedef struct {
    uint16_t batt_mv, sys_mv, motion_mv;
    int16_t batt_10ma, motion_10ma, th20_dc, th21_dc, j15_dc;
    uint8_t pmu_state, led_state;
} pmu_snapshot_t;

typedef struct {
    uint32_t capacity;                                              /* number of entries */
    bool (*write)(void *ctx, uint32_t slot, const uint8_t entry[PMU_LOG_ENTRY_SIZE]);
    bool (*read)(void *ctx, uint32_t slot, uint8_t entry[PMU_LOG_ENTRY_SIZE]);
    void *ctx;
    uint32_t sector;                /* entries erased together: only the first of them may be written again; 0: any entry */
} pmu_log_storage_t;
uint32_t pmu_ring_next_seq(const pmu_log_storage_t *log);            /* event log and trend: entries begin with their number */

typedef void (*pmu_ev_notify_fn)(void *ctx, uint16_t code, uint8_t severity, uint32_t seq, int32_t value);

typedef struct {
    bool active[PMU_EVENT_COUNT];
    bool cause[PMU_EVENT_COUNT];
    pmu_log_storage_t log;
    uint32_t next_seq;
    uint32_t log_write_errors;
    pmu_snapshot_t snap;
    bool time_valid;
    uint64_t unix_base_ms;
    uint32_t uptime_base_ms;
    pmu_ev_notify_fn notify;
    void *notify_ctx;
} pmu_events_t;

void pmu_ev_init(pmu_events_t *e, pmu_log_storage_t log, pmu_ev_notify_fn notify, void *notify_ctx);
int pmu_ev_index(uint16_t code);                         /* -1 if unknown */

void pmu_ev_set_snapshot(pmu_events_t *e, const pmu_snapshot_t *s);
void pmu_ev_set_time(pmu_events_t *e, uint64_t unix_ms, uint32_t now_ms);  /* from TIME_SYNC */
uint32_t pmu_ev_unix_s(const pmu_events_t *e, uint32_t now_ms);           /* 0 until the first TIME_SYNC */

/* Reports the current state of a cause; returns true if the event became active now. */
bool pmu_ev_set(pmu_events_t *e, uint16_t code, bool cause, int32_t value, uint32_t now_ms);
/* Logs and notifies an info event (or any event without changing its state). */
void pmu_ev_log(pmu_events_t *e, uint16_t code, int32_t value, uint32_t now_ms);
/* Logs a parameter change (events PARAM_CHANGED; value = parameter id). */
void pmu_ev_log_param(pmu_events_t *e, uint16_t id, int64_t old_value, int64_t new_value, uint8_t source, bool notify,
                      uint32_t now_ms);
/* Clears events of class "quittung" whose cause is gone; code 0 = all of them. Returns the number cleared. */
int pmu_ev_acknowledge(pmu_events_t *e, uint16_t code);

/* Defects of class "service" are kept in flash by the caller: restore at start, clear by SERVICE_CLEAR. */
void pmu_ev_restore(pmu_events_t *e, uint16_t code, int32_t value, uint32_t now_ms);
bool pmu_ev_service_clear(pmu_events_t *e, uint16_t code);   /* false: not active, other class, or cause still there */

bool pmu_ev_active(const pmu_events_t *e, uint16_t code);
/* Number of active events with severity >= min_severity. */
uint8_t pmu_ev_count(const pmu_events_t *e, uint8_t min_severity);
/* The strictest stop an active event asks for: PMU_STOP_NOW, PMU_STOP_PLANNED or PMU_STOP_NONE. */
uint8_t pmu_ev_stop(const pmu_events_t *e);
/* True if an active event of class "quittung" waits for acknowledgement. */
bool pmu_ev_waiting_for_ack(const pmu_events_t *e);

/* Log access for LOG_INFO / LOG_READ. Sequence numbers start at 1 and continue across restarts. */
uint32_t pmu_log_newest(const pmu_events_t *e);          /* 0 if empty */
uint32_t pmu_log_oldest(const pmu_events_t *e);          /* 0 if empty */
bool pmu_log_read(const pmu_events_t *e, uint32_t seq, uint8_t entry[PMU_LOG_ENTRY_SIZE]);
