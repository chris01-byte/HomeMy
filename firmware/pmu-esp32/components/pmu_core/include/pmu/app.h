#pragma once
/*
 * The PMU application: ties parameters, events, monitor, lifecycle, motion and the CAN interface together in one
 * cycle. Platform independent: the platform layer supplies raw readings, CAN frames and the time, and drives the
 * pins and the LED from pmu_pins_t. The same code runs on the ESP32 and in the simulated PMU on Linux.
 */
#include <stdbool.h>
#include <stdint.h>

#include "pmu/battery.h"
#include "pmu/currents.h"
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
       PMU_IN_PC_EFUSE_FAULT_N = 1u << 9, PMU_IN_BUTTON_INT_N = 1u << 10, PMU_IN_DRIVE_FLT_N = 1u << 11 };
/* All fault lines inactive (high), permit loop closed, button released: the quiet state of the inputs. */
#define PMU_IN_IDLE (PMU_IN_MAIN_FAULT_N | PMU_IN_MOTION_FLT_N | PMU_IN_MOTION_TEMP_FLT_N | PMU_IN_CHOP_FAULT_N | \
                     PMU_IN_CHOP_ACTIVE_N | PMU_IN_INA_ALERT_N | PMU_IN_PERMIT | PMU_IN_CHOP_READY_N |           \
                     PMU_IN_PC_EFUSE_FAULT_N | PMU_IN_BUTTON_INT_N | PMU_IN_DRIVE_FLT_N)

typedef struct {
    int32_t ina_mv, ina_ma, ina_dc;   /* INA228 (current for PMU_SHUNT_NOMINAL_UOHM); PMU_MEAS_INVALID if missing */
    /* Voltages at the ESP32 pins; PMU_MEAS_INVALID if missing, PMU_ADC_OVERRANGE at the upper end of the range. */
    int32_t adc_sys_mv, adc_motion_mv, adc_drive_mv, adc_imon_mv, adc_hall_mv, adc_th20_mv, adc_th21_mv, adc_j15_mv;
    uint16_t inputs;                  /* PMU_IN_* raw levels */
    uint16_t fell;                    /* PMU_IN_* lines that went low since the last cycle, however shortly */
    uint16_t ina_error_permille;      /* failed INA228 cycles in the last 10 s */
    bool ina_memory_fault;            /* INA228 reports a damaged calibration memory */
    uint8_t fast_trip;                /* PMU_FW_* whose limit was exceeded: the gate is already closed */
    int32_t fast_trip_mv;             /* ... at this voltage of the watched input */
} pmu_raw_t;

enum { PMU_FW_NONE = 0,
       PMU_FW_RAMP_CURRENT,  /* motion current during the switch-on ramp: short circuit (FW-67) */
       PMU_FW_BUS_VOLTAGE }; /* motion bus while the chopper is not ready: braking energy has no brake (E13) */
typedef struct {
    bool main_hold;          /* ESP_MAIN_HOLD */
    bool motion_request;     /* ESP_MOTION_REQUEST */
    bool motion_reset;       /* ESP_MOTION_RESET */
    bool drive_request;      /* ESP_DRIVE_REQUEST: power for wheels and lift, behind the motion gate */
    /* The platform samples the named input every 0.2 ms and takes ESP_MOTION_REQUEST low by itself as soon as it
     * exceeds fast_limit_mv. */
    uint8_t fast_watch;      /* PMU_FW_* */
    int32_t fast_limit_mv;
    bool wdi_enable;         /* toggle ESP_WDI from the main loop only while true (FW-20) */
    uint8_t led_state;       /* PMU_LC_* or PMU_LED_* to show */
    bool led_live;           /* motion gate open: both ends of the strip blink amber on top of any state (FW-69) */
    bool restart_requested;  /* PMU_RESTART accepted: hold ESP_MAIN_HOLD and restart */
    bool restart_off;        /* switched off but still supplied: restart with pmu_app_config_t.off, hold released */
    bool restart_on;         /* off, and the main switch was closed with the button: restart normally */
    bool rec_pending;        /* a recording waits for pmu_app_rec_flush (outside the 10 ms cycle); motion is locked */
    bool motion_locked;      /* gate closed and nothing in progress: longer flash work is allowed */
    bool flash_quiet;        /* motion is being enabled: no flash access outside this cycle */
    bool update_work;        /* an update job waits for pmu_app_update_work (worker task, outside the cycle) */
    bool rollback;           /* new image not confirmed: hold ESP_MAIN_HOLD and restart into the previous image */
} pmu_pins_t;

typedef void (*pmu_can_send_fn)(void *ctx, uint16_t id, const uint8_t data[8]);

/* Defects that outlast a restart (events of class "service"), kept apart from the event log. */
enum { PMU_DEFECT_MOTION_SWITCH = 1u << 0, PMU_DEFECT_MAIN_SWITCH = 1u << 1 };
typedef struct {
    uint32_t (*load)(void *ctx);             /* PMU_DEFECT_* */
    void (*save)(void *ctx, uint32_t flags);
    void *ctx;
} pmu_defect_storage_t;

/* Everything the platform layer supplies at start. */
typedef struct {
    pmu_param_storage_t params;
    pmu_log_storage_t log, trend, battery;   /* flash rings (see firmware README) */
    pmu_defect_storage_t defects;
    pmu_can_send_fn send;
    void *send_ctx;
    uint32_t firmware_version;
    bool off;                                /* restart after pins.restart_off: stay off until the button is used */
    bool cold_start;                         /* the robot has just been switched on; not after a restart of the ESP32 */
    uint8_t reset_reason;                    /* esp_reset_reason(), logged as value of POWER_ON */
    uint8_t crash_count;                     /* crashes and watchdog resets without PMU_STABLE_MS of running between */
} pmu_app_config_t;

#define PMU_CRASH_LIMIT 3u                   /* so many crashes in a row: shut the robot down */
#define PMU_FREE_FRAMES 3u                   /* so many heartbeats in a row have to say that the arms are free */
#define PMU_STABLE_MS 600000u                /* after this time the platform layer clears its crash counter */
#define PMU_SYS_VALID_MV 25000               /* system bus present: the supplies of the motion gate build up from here */
#define PMU_WDI_SETTLE_MS 250u               /* the watchdog output releases the latch this long after the first edge */
#define PMU_FLT_UNDER_MV 30500               /* MOTION_FLT_N below this system bus voltage: undervoltage, not a short */
#define PMU_WATCHDOG_GAP_MS 1300u            /* control step missing longer: the hardware watchdog has cleared the latch */
#define PMU_CHOP_DROPS 5u                    /* so many losses of the ready signal ... */
#define PMU_CHOP_DROPS_MS 10000u             /* ... within this time count as "not ready" */
#define PMU_CHOP_ON_MS 1000u                 /* chopper switched on this long while the battery delivers current */
#define PMU_CHOP_EMPTY_MV 2000               /* motion bus discharged: the chopper control has no supply */
#define PMU_CHOP_FAULT_MV 10000              /* below this its supply runs out and the fault line may glitch */
#define PMU_CHOP_FAULT_MS 3000u
#define PMU_LATCH_FALL_MS 2000u              /* without watchdog service the latch falls after 1.36-1.84 s */

/* Values of SELF_TEST_FAILED (pmu-events.yaml). */
enum { PMU_ST_LATCH_STAYS_SET = 1, PMU_ST_LATCH_IGNORES_PERMIT = 2, PMU_ST_LATCH_SET_EARLY = 3 };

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
    int32_t past_motion_ma[3], past_sys_mv[3];   /* the cycles before, for the cause of a hardware stop */
    uint8_t past_next;
    bool flt_under;                     /* MOTION_FLT_N came from the undervoltage detector */
    uint16_t inhibit;
    /* start and watchdog conditions for enabling motion (inhibit bit 10) */
    bool stepped, sys_seen, wdi_pause, wdi_on, was_locked;
    uint32_t button_ms;                 /* time the button was pressed */
    uint8_t led_shown;                  /* displayed LED state as in PMU_STATUS */
    bool motion_used;                   /* the drives have had power since the start (FW-82) */
    uint32_t delay_from_ms;             /* later of the first cycle and the first valid system bus */
    uint32_t wdi_pause_ms, wdi_on_ms;
    uint32_t hb_last_ms;
    uint8_t hb_cycles;                  /* fresh heartbeats in different cycles since the first control step */
    /* FW-22: the arms are free of everything, so they may hold without the computer */
    bool covered;
    uint8_t free_frames;                /* heartbeats in a row with ARMS_FREE, counted to PMU_FREE_FRAMES */
    uint8_t known_flags;                /* flags of the last heartbeat that knows the robot (pmu_hb_knows_robot) */
    uint32_t t_hold;
    uint8_t last_hold[8];
    uint8_t permit_latch_cycles;        /* cycles with the permit loop open and the latch still set */
    uint32_t bus_offs;
    pmu_defect_storage_t defect_store;
    uint32_t defects;                   /* as stored */
    bool restoring;
    bool cmd_shutdown, cmd_poweroff_ready, button_prev;
    bool have_cmd;
    uint8_t last_cmd[8], last_cmd_reply[8];
    bool drives_off_wait, drives_off_seen;
    uint32_t drives_off_ms;
    uint16_t force_off;
    uint8_t led_test_state;
    uint32_t led_test_ms, led_test_len;   /* start and length, 0 = no test */
    bool restart_requested;
    uint32_t can_errors;
    int64_t charge_mams, energy_mwms;   /* integrated since start */
    uint32_t chop_on_ms, chop_on_window_start, chop_on_last_s;
    uint16_t chop_switch_ons;
    bool chop_prev_active;
    /* chopper supervision (FW-74, FW-88) */
    uint32_t chop_missing;                  /* missing time of the ready signal, 0.1 ms, decays ten times slower */
    uint32_t chop_drop_ms[PMU_CHOP_DROPS];  /* times of the last losses */
    uint8_t chop_drops, chop_drop_next;
    bool chop_ready_prev;
    pmu_delay_t f_chop_on, f_chop_stuck_ready, f_chop_fault;
    pmu_currents_t cur;
    pmu_battery_t bat;       /* charging and state of charge */
    pmu_isotp_t tp;          /* bulk transfer 0x330 / 0x331 */
    pmu_update_t up;         /* firmware update over CAN */
    uint8_t bulk_resp[PMU_ISOTP_MAX];
    const pmu_rec_storage_t *recs;   /* flash slots of the recordings, for REC_LIST / REC_READ */
    pmu_recorder_t rec;      /* about 57 KB: allocate pmu_app_t statically */
} pmu_app_t;

void pmu_app_init(pmu_app_t *a, const pmu_app_config_t *cfg, uint32_t now_ms);
/* The CAN controller went bus-off n times since the last call (0: nothing happened). Called about every 100 ms. */
void pmu_app_bus_off(pmu_app_t *a, uint32_t n, uint32_t now_ms);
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
