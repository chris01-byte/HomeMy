#pragma once
/*
 * The PMU application: ties parameters, events, monitor, lifecycle, motion and the CAN interface together in one
 * cycle. Platform independent: the platform layer supplies raw readings, CAN frames and the time, and drives the
 * pins and the LED from pmu_pins_t. The same code runs on the ESP32 and in the simulated PMU on Linux.
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/battery.h"
#include "pmu/events.h"
#include "pmu/ina228.h"
#include "pmu/isotp.h"
#include "pmu/lifecycle.h"
#include "pmu/measure.h"
#include "pmu/monitor.h"
#include "pmu/motion.h"
#include "pmu/param_service.h"
#include "pmu/params.h"
#include "pmu/proto.h"
#include "pmu/recorder.h"
#include "pmu/update.h"

/* Raw input bits = MEAS_IO byte 0-1 (raw pin levels, 1 = high). */
enum { PMU_IN_MAIN_FAULT_N = 1u << 0, PMU_IN_MOTION_FLT_N = 1u << 1, PMU_IN_MOTION_TEMP_FLT_N = 1u << 2,
       PMU_IN_CHOP_FAULT_N = 1u << 3, PMU_IN_CHOP_ACTIVE_N = 1u << 4, PMU_IN_INA_ALERT_N = 1u << 5,
       PMU_IN_MOTION_ARMED = 1u << 6, PMU_IN_PERMIT = 1u << 7, PMU_IN_CHOP_READY_N = 1u << 8,
       PMU_IN_PC_EFUSE_FAULT_N = 1u << 9, PMU_IN_BUTTON_INT_N = 1u << 10 };
/* All fault lines inactive (high), permit loop closed, button released: the quiet state of the inputs. */
#define PMU_IN_IDLE (PMU_IN_MAIN_FAULT_N | PMU_IN_MOTION_FLT_N | PMU_IN_MOTION_TEMP_FLT_N | PMU_IN_CHOP_FAULT_N | \
                     PMU_IN_CHOP_ACTIVE_N | PMU_IN_INA_ALERT_N | PMU_IN_PERMIT | PMU_IN_CHOP_READY_N |           \
                     PMU_IN_PC_EFUSE_FAULT_N | PMU_IN_BUTTON_INT_N)

typedef struct {
    int32_t ina_mv, ina_ma, ina_dc;   /* INA228 (current for PMU_SHUNT_NOMINAL_UOHM); PMU_MEAS_INVALID if missing */
    /* Voltages at the ESP32 pins; PMU_MEAS_INVALID if missing, PMU_ADC_OVERRANGE at the upper end of the range. */
    int32_t adc_sys_mv, adc_motion_mv, adc_imon_mv, adc_hall_mv, adc_th20_mv, adc_th21_mv, adc_j15_mv;
    uint16_t inputs;                  /* PMU_IN_* raw levels */
    uint16_t ina_error_permille;      /* failed INA228 cycles in the last 10 s */
    bool ina_memory_fault;            /* INA228 reports a damaged calibration memory */
} pmu_raw_t;

typedef struct {
    bool main_hold;          /* ESP_MAIN_HOLD */
    bool motion_request;     /* ESP_MOTION_REQUEST */
    bool motion_reset;       /* ESP_MOTION_RESET */
    bool wdi_enable;         /* toggle ESP_WDI from the main loop only while true (FW-20) */
    uint8_t led_state;       /* PMU_LC_* to show */
    bool restart_requested;  /* PMU_RESTART accepted: hold ESP_MAIN_HOLD and restart */
    bool rec_pending;        /* a recording waits for pmu_app_rec_flush (outside the 10 ms cycle) */
    bool update_work;        /* an update job waits for pmu_app_update_work (worker task, outside the cycle) */
    bool rollback;           /* new image not confirmed: hold ESP_MAIN_HOLD and restart into the previous image */
} pmu_pins_t;

typedef void (*pmu_can_send_fn)(void *ctx, uint16_t id, const uint8_t data[8]);

typedef struct {
    pmu_params_t params;
    pmu_param_service_t psvc;
    pmu_events_t ev;
    pmu_monitor_t mon;
    pmu_lifecycle_t lc;
    pmu_motion_t mo;
    pmu_heartbeat_t hb;
    pmu_meas_t meas;
    pmu_raw_t raw;
    pmu_can_send_fn send;
    void *send_ctx;
    uint32_t now, start_ms, last_step_ms;
    uint32_t t_status, t_meas, t_temp, t_energy, t_io;
    uint8_t status_counter;
    uint8_t last_status[8];
    uint16_t last_inputs;
    uint16_t in_prev_raw, in_settled;   /* raw levels of the last cycle; levels the logic uses */
    uint16_t inhibit;
    bool cmd_shutdown, cmd_poweroff_ready, button_prev;
    bool have_cmd;
    uint8_t last_cmd[8], last_cmd_reply[8];
    bool drives_off_wait;
    uint32_t drives_off_ms;
    bool force_off;
    uint8_t led_test_state;
    uint32_t led_test_until;
    bool restart_requested;
    uint32_t can_errors;
    int64_t charge_mams, energy_mwms;   /* integrated since start */
    uint32_t chop_on_ms, chop_on_window_start, chop_on_last_s;
    uint16_t chop_switch_ons;
    bool chop_prev_active;
    pmu_delay_t chop_loss;
    pmu_battery_t bat;       /* charging and state of charge */
    pmu_isotp_t tp;          /* bulk transfer 0x330 / 0x331 */
    pmu_update_t up;         /* firmware update over CAN */
    uint8_t bulk_resp[PMU_ISOTP_MAX];
    const pmu_rec_storage_t *recs;   /* flash slots of the recordings, for REC_LIST / REC_READ */
    pmu_recorder_t rec;      /* about 53 KB: allocate pmu_app_t statically */
} pmu_app_t;

/* Storage: parameter set, event log, trend and battery record (flash areas, see firmware README). */
void pmu_app_init(pmu_app_t *a, pmu_param_storage_t storage, pmu_log_storage_t log, pmu_log_storage_t trend,
                  pmu_log_storage_t battery, pmu_can_send_fn send, void *send_ctx, uint32_t firmware_version,
                  uint32_t now_ms);
/* Program area access for the update over CAN and what the boot loader started; other_version is the rejected
 * version after a rollback. Without this call the update services answer "flash error". */
void pmu_app_set_update(pmu_app_t *a, const pmu_update_port_t *port, uint8_t boot_state, uint32_t other_version);
/* Flash slots of the recordings, read by the services REC_LIST and REC_READ (contracts/hardware/pmu-recorder.md). */
void pmu_app_set_recordings(pmu_app_t *a, const pmu_rec_storage_t *st);
/* Runs a pending update job (erase, write, check, select, confirm). Worker task, not the 10 ms cycle. */
void pmu_app_update_work(pmu_app_t *a);
/* Sends due ISO-TP frames; pmu_app_step does this too. Call it every millisecond for the full transfer rate. */
void pmu_app_poll_bulk(pmu_app_t *a, uint32_t now_ms);
/* Writes a pending recording to flash (data recorder); returns the slot or -1. Not from the 10 ms cycle. */
int pmu_app_rec_flush(pmu_app_t *a, const pmu_rec_storage_t *st, uint32_t now_ms);
/* The same in two parts for the ESP32: write in the flash task (reads only the frozen recording), then
 * pmu_app_rec_done in the cycle (resumes sampling, logs RECORDING_SAVED or RECORDING_FAILED). */
int pmu_app_rec_write(pmu_app_t *a, const pmu_rec_storage_t *st);
void pmu_app_rec_done(pmu_app_t *a, int slot, uint32_t now_ms);
/* Handles one received CAN frame. Frames outside the PMU range are ignored. */
void pmu_app_can_rx(pmu_app_t *a, uint16_t id, uint8_t dlc, const uint8_t data[8], uint32_t now_ms);
/* One cycle (nominally every 10 ms). */
void pmu_app_step(pmu_app_t *a, const pmu_raw_t *raw, uint32_t now_ms, pmu_pins_t *out);
